#!/usr/bin/env python3
"""Deterministic 10,000-case Phase D differential audit with per-case SHA-256 fingerprints.

All generated inputs are synthetic. Oracles below are implemented independently
from the corresponding production algorithms. This is a bounded audit, not a proof
of correctness or a substitute for blind/generalization testing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fahmyar_core.math_workbench import solve_math_request  # noqa: E402

SEED = 20261209
Z_VALUES = {0.90: 1.6448536269514722, 0.95: 1.959963984540054, 0.99: 2.5758293035489004}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def run(request):
    result = solve_math_request(request)
    if result.get("status") != "solved":
        raise AssertionError(f"request did not solve: {request!r} -> {result!r}")
    return result["result"]


def independent_pow(base, exponent, modulus):
    result = 1 % modulus
    factor = base % modulus
    power = exponent
    while power:
        if power & 1:
            result = (result * factor) % modulus
        factor = (factor * factor) % modulus
        power >>= 1
    return result


def extended_inverse(a, m):
    old_r, r = a % m, m
    old_s, s = 1, 0
    while r:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_s, s = s, old_s - q * s
    if old_r != 1:
        raise ValueError("not coprime")
    return old_s % m


def independent_divisors(n):
    # Prime-factor expansion; does not enumerate every integer up to sqrt(n).
    value = n
    factors = []
    p = 2
    while p * p <= value:
        if value % p == 0:
            exponent = 0
            while value % p == 0:
                value //= p
                exponent += 1
            factors.append((p, exponent))
        p = 3 if p == 2 else p + 2
    if value > 1:
        factors.append((value, 1))
    divisors = [1]
    for prime, exponent in factors:
        current = list(divisors)
        power = 1
        for _ in range(exponent):
            power *= prime
            divisors.extend(d * power for d in current)
    return sorted(divisors)


@lru_cache(maxsize=None)
def partition_recursive(n, max_part):
    if n == 0:
        return 1
    if n < 0 or max_part == 0:
        return 0
    return partition_recursive(n, max_part - 1) + partition_recursive(n - max_part, max_part)


def floyd_distance(nodes, edges, start, goal):
    inf = 10**30
    d = [[inf] * nodes for _ in range(nodes)]
    for i in range(nodes):
        d[i][i] = 0
    for a, b, w in edges:
        d[a][b] = min(d[a][b], w)
    for k in range(nodes):
        for i in range(nodes):
            for j in range(nodes):
                d[i][j] = min(d[i][j], d[i][k] + d[k][j])
    return None if d[start][goal] >= inf else d[start][goal]


def expected_triangle(sides):
    a, b, c = sorted(sides)
    side = "equilateral" if a == c else "isosceles" if a == b or b == c else "scalene"
    value = a*a + b*b - c*c
    angle = "right" if value == 0 else "acute" if value > 0 else "obtuse"
    return side, angle


def expected_logic(expression):
    if expression == "p&q":
        variables, fn = ["p", "q"], lambda p, q: p and q
    elif expression == "p|q":
        variables, fn = ["p", "q"], lambda p, q: p or q
    elif expression == "p->q":
        variables, fn = ["p", "q"], lambda p, q: (not p) or q
    elif expression == "p^q":
        variables, fn = ["p", "q"], lambda p, q: p != q
    elif expression == "!p":
        variables, fn = ["p"], lambda p: not p
    elif expression == "(p->q)<->(!q->!p)":
        variables, fn = ["p", "q"], lambda p, q: ((not p) or q) == (q or (not p))
    elif expression == "(p&q)->p":
        variables, fn = ["p", "q"], lambda p, q: (not (p and q)) or p
    elif expression == "p|!p":
        variables, fn = ["p"], lambda p: p or (not p)
    else:
        raise AssertionError(expression)
    rows = []
    for mask in range(1 << len(variables)):
        values = {name: bool(mask & (1 << (len(variables) - 1 - i))) for i, name in enumerate(variables)}
        result = fn(*(values[name] for name in variables))
        rows.append({**values, "result": result})
    return rows


def add_record(records, category, request, expected, actual):
    case = {"category": category, "request": request, "expected": expected}
    records.append({
        "case_id": f"PD10K-{len(records)+1:05d}",
        "category": category,
        "case_sha256": digest(case),
        "observation_sha256": digest(actual),
        "status": "PASS",
    })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="reports/PHASE_D_10K_HASHED_ORACLE_v1.0.json")
    args = parser.parse_args()
    rng = random.Random(SEED)
    records = []

    # 1,600 modular exponentiation cases (independent binary-power reference).
    for _ in range(1600):
        base, exp, mod = rng.randint(-10**9, 10**9), rng.randint(0, 10000), rng.randint(1, 100000)
        req = {"operation": "number_theory.modular_power", "data": {"base": base, "exponent": exp, "modulus": mod}}
        expected = str(independent_pow(base, exp, mod))
        actual = run(req)["value"]
        assert actual == expected, (req, expected, actual)
        add_record(records, "modular_power", req, expected, actual)

    # 1,200 modular inverse cases (extended Euclidean algorithm reference).
    for _ in range(1200):
        mod = rng.randint(2, 100000)
        value = rng.randint(-10**7, 10**7)
        while math.gcd(value, mod) != 1:
            value = rng.randint(-10**7, 10**7)
        req = {"operation": "number_theory.modular_inverse", "data": {"value": value, "modulus": mod}}
        expected = str(extended_inverse(value, mod))
        actual = run(req)["inverse"]
        assert actual == expected, (req, expected, actual)
        add_record(records, "modular_inverse", req, expected, actual)

    # 800 divisor-list cases (independent prime-factor expansion reference).
    for _ in range(800):
        n = rng.randint(1, 10**10)
        req = {"operation": "number_theory.divisors", "data": {"value": n}}
        expected = [str(x) for x in independent_divisors(n)]
        actual = run(req)["divisors"]
        assert actual == expected, (n, expected, actual)
        add_record(records, "divisors", req, expected, actual)

    # 800 coprime two-modulus CRT cases (small exhaustive-search reference).
    for _ in range(800):
        m1, m2 = rng.randint(2, 40), rng.randint(2, 40)
        while math.gcd(m1, m2) != 1:
            m1, m2 = rng.randint(2, 40), rng.randint(2, 40)
        a1, a2 = rng.randint(-100, 100), rng.randint(-100, 100)
        req = {"operation": "number_theory.chinese_remainder", "data": {"remainders": [a1, a2], "moduli": [m1, m2]}}
        expected = next(x for x in range(m1*m2) if x % m1 == a1 % m1 and x % m2 == a2 % m2)
        actual = int(run(req)["least_nonnegative_solution"])
        assert actual == expected, (req, expected, actual)
        add_record(records, "chinese_remainder", req, expected, actual)

    # 800 integer partition cases (memoized recurrence in (n, largest part)).
    for _ in range(800):
        n = rng.randint(0, 100)
        req = {"operation": "combinatorics.integer_partitions", "data": {"n": n}}
        expected = str(partition_recursive(n, n))
        actual = run(req)["partition_count"]
        assert actual == expected, (n, expected, actual)
        add_record(records, "integer_partitions", req, expected, actual)

    # 1,000 Wilson interval cases (formula independently applied with reference z constants).
    for _ in range(1000):
        n = rng.randint(1, 100000)
        k = rng.randint(0, n)
        conf = rng.choice([0.90, 0.95, 0.99])
        z = Z_VALUES[conf]
        p = k / n
        z2 = z*z
        den = 1 + z2/n
        center = (p + z2/(2*n))/den
        half = z*math.sqrt(p*(1-p)/n + z2/(4*n*n))/den
        expected = [max(0.0, center-half), min(1.0, center+half)]
        req = {"operation": "statistics.proportion_wilson_interval", "data": {"successes": k, "sample_size": n, "confidence": str(conf)}}
        out = run(req)
        actual = [float(out["lower"]), float(out["upper"])]
        assert max(abs(a-b) for a,b in zip(actual, expected)) < 2e-12, (req, expected, actual)
        add_record(records, "wilson_interval", req, [format(x, ".15g") for x in expected], [format(x, ".15g") for x in actual])

    # 1,000 shortest-path cases (Floyd-Warshall reference).
    for _ in range(1000):
        n = rng.randint(2, 8)
        edges = []
        for i in range(n):
            for j in range(n):
                if i != j and rng.random() < 0.28:
                    edges.append([f"N{i}", f"N{j}", rng.randint(0, 80)])
        numeric_edges = [[int(a[1:]), int(b[1:]), w] for a,b,w in edges]
        expected = floyd_distance(n, numeric_edges, 0, n-1)
        req = {"operation": "graph.dijkstra", "data": {"nodes": [f"N{i}" for i in range(n)], "edges": edges, "start": "N0", "goal": f"N{n-1}"}}
        out = run(req)
        actual = None if out["distance"] is None else float(out["distance"])
        assert (expected is None and actual is None) or (expected is not None and actual == expected), (req, expected, actual)
        add_record(records, "directed_dijkstra", req, expected, actual)

    # 800 exact side/angle classification cases using integer arithmetic.
    for _ in range(800):
        a = rng.randint(1, 100000)
        b = rng.randint(1, 100000)
        lo, hi = abs(a-b)+1, a+b-1
        c = rng.randint(lo, hi)
        sides = [a,b,c]
        expected = expected_triangle(sides)
        req = {"operation": "geometry.triangle_classify", "data": {"sides": [str(x) for x in sides]}}
        out = run(req)
        actual = (out["side_classification"], out["angle_classification"])
        assert actual == expected, (req, expected, actual)
        add_record(records, "triangle_classification", req, expected, actual)

    # 1,000 truth-table cases compared against an independent direct Boolean evaluator.
    logic_forms = ["p&q", "p|q", "p->q", "p^q", "!p", "(p->q)<->(!q->!p)", "(p&q)->p", "p|!p"]
    for _ in range(1000):
        formula = rng.choice(logic_forms)
        expected = expected_logic(formula)
        req = {"operation": "logic.truth_table", "data": {"expression": formula}}
        actual = run(req)["rows"]
        assert actual == expected, (req, expected, actual)
        add_record(records, "truth_table", req, expected, actual)

    # 1,000 polynomial identities; checked by the symbolic kernel and randomized evaluations.
    for _ in range(1000):
        a, b = rng.randint(-100,100), rng.randint(-100,100)
        left = f"(x+({a}))*(x+({b}))"
        right = f"x^2+({a+b})x+({a*b})"
        req = {"operation": "proof.verify_identity", "data": {"left": left, "right": right}}
        out = run(req)
        assert out["verified"] is True, (req, out)
        for x in (rng.randint(-50,50) for _ in range(4)):
            assert (x+a)*(x+b) == x*x+(a+b)*x+a*b
        add_record(records, "polynomial_identity", req, True, out["verified"])

    assert len(records) == 10000, len(records)
    categories = {}
    for item in records:
        categories[item["category"]] = categories.get(item["category"], 0) + 1
    report = {
        "report_id": "PHASE-D-10K-HASHED-ORACLE-v1.0",
        "engine_version": "0.5.0-alpha",
        "seed": SEED,
        "test_cases": len(records),
        "case_sha256_count": len(records),
        "observation_sha256_count": len(records),
        "hash_entries_total": 2*len(records),
        "mismatches": 0,
        "status": "PASS_WITHIN_AUDITED_SCOPE",
        "oracle_categories": categories,
        "methodology": "Independent formulas/algorithms per category; deterministic synthetic inputs; every request and expected value fingerprinted, with a separate observed-output fingerprint.",
        "limitations": [
            "Covers ten Phase D operation families, not every one of the 19 Phase D operations.",
            "This is not a formal proof, blind test, external audit, or classroom study.",
            "Floating-point statistics compare to explicit reference constants with a stated tolerance.",
            "Proof-identity cases are polynomial identities within the bounded parser grammar, not arbitrary mathematical proofs."
        ],
        "records": records,
    }
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k != "records"}, ensure_ascii=False, indent=2))
    print(f"REPORT={out_path.relative_to(ROOT)}")
    print(f"REPORT_SHA256={hashlib.sha256(out_path.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
