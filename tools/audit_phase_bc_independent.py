"""Deterministic independent oracle checks for Phase B/C.

Uses synthetic inputs only. Oracles for polynomial calculus, linear systems,
statistics, binomial probabilities, graph shortest paths, quadratic extrema,
and triangular-matrix eigenvalues are implemented with Fraction/Python logic
rather than the production SymPy operation path.
"""
from __future__ import annotations

import ast
import json
import random
from fractions import Fraction
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fahmyar_core.math_workbench import solve_math_request

SEED = 20261209
RNG = random.Random(SEED)


def poly_from_trusted_output(source: str) -> dict[int, Fraction]:
    """Parse generated polynomial output via a tiny AST reader; never evaluate code."""
    tree = ast.parse(source, mode="eval")

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return {0: Fraction(node.value)}
        if isinstance(node, ast.Name) and node.id == "x":
            return {1: Fraction(1)}
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return scale(walk(node.operand), Fraction(-1))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
            return walk(node.operand)
        if isinstance(node, ast.BinOp):
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Add):
                return add(left, right)
            if isinstance(node.op, ast.Sub):
                return add(left, scale(right, Fraction(-1)))
            if isinstance(node.op, ast.Mult):
                return multiply(left, right)
            if isinstance(node.op, ast.Div):
                if set(right) - {0} or right.get(0, 0) == 0:
                    raise ValueError("non-constant denominator in emitted polynomial")
                return scale(left, 1 / right[0])
            if isinstance(node.op, ast.Pow):
                if set(right) - {0} or right.get(0, Fraction(0)).denominator != 1:
                    raise ValueError("non-integer power in emitted polynomial")
                exponent = right.get(0, Fraction(0)).numerator
                if not 0 <= exponent <= 12:
                    raise ValueError("power out of audit range")
                result = {0: Fraction(1)}
                for _ in range(exponent):
                    result = multiply(result, left)
                return result
        raise ValueError(f"unsupported generated output AST: {type(node).__name__}")

    return clean(walk(tree))


def clean(poly):
    return {degree: value for degree, value in poly.items() if value}


def add(a, b):
    out = dict(a)
    for degree, value in b.items():
        out[degree] = out.get(degree, Fraction(0)) + value
    return clean(out)


def scale(poly, factor):
    return clean({degree: value * factor for degree, value in poly.items()})


def multiply(a, b):
    out = {}
    for da, ca in a.items():
        for db, cb in b.items():
            out[da + db] = out.get(da + db, Fraction(0)) + ca * cb
    return clean(out)


def poly_source(coefficients):
    terms = []
    for degree in sorted(coefficients, reverse=True):
        value = coefficients[degree]
        if not value:
            continue
        coeff = f"({value.numerator}/{value.denominator})" if value.denominator != 1 else str(value.numerator)
        monomial = "" if degree == 0 else "*x" if degree == 1 else f"*x^{degree}"
        terms.append(f"{coeff}{monomial}")
    return "+".join(terms) or "0"


def derivative_poly(poly):
    return clean({degree - 1: coefficient * degree for degree, coefficient in poly.items() if degree > 0})


def integrate_poly(poly, lower=None, upper=None):
    anti = {degree + 1: coefficient / (degree + 1) for degree, coefficient in poly.items()}
    if lower is None:
        return anti
    def evaluate(at):
        return sum((coefficient * at**degree for degree, coefficient in anti.items()), Fraction(0))
    return evaluate(upper) - evaluate(lower)


def gaussian_solve(matrix, vector):
    n = len(matrix)
    a = [[Fraction(value) for value in row] + [Fraction(vector[i])] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = next((row for row in range(col, n) if a[row][col]), None)
        if pivot is None:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        divisor = a[col][col]
        a[col] = [value / divisor for value in a[col]]
        for row in range(n):
            if row == col:
                continue
            factor = a[row][col]
            a[row] = [a[row][j] - factor * a[col][j] for j in range(n + 1)]
    return [a[i][-1] for i in range(n)]


def fmt_fraction(value):
    value = Fraction(value)
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def sample_regression(xs, ys):
    n = len(xs)
    xbar = sum(xs, Fraction(0)) / n
    ybar = sum(ys, Fraction(0)) / n
    variance_x = sum((x - xbar) ** 2 for x in xs)
    slope = sum((xs[i] - xbar) * (ys[i] - ybar) for i in range(n)) / variance_x
    intercept = ybar - slope * xbar
    residuals = [ys[i] - (slope * xs[i] + intercept) for i in range(n)]
    sse = sum((residual * residual for residual in residuals), Fraction(0))
    sst = sum(((y - ybar) ** 2 for y in ys), Fraction(0))
    r2 = Fraction(1) if sst == 0 else Fraction(1) - sse / sst
    return slope, intercept, sse, r2


def main():
    counts = {
        "polynomial_derivative_fraction_oracle": 0,
        "polynomial_integral_fraction_oracle": 0,
        "definite_integral_fraction_oracle": 0,
        "linear_system_fraction_gaussian_oracle": 0,
        "regression_fraction_oracle": 0,
        "binomial_probability_fraction_oracle": 0,
        "shortest_path_floyd_warshall_oracle": 0,
        "quadratic_interval_optimization_oracle": 0,
        "upper_triangular_eigenvalue_oracle": 0,
    }
    mismatches = []

    # Polynomial calculus: exact Fraction coefficient oracle.
    for _ in range(400):
        coefficients = {degree: Fraction(RNG.randint(-8, 8), RNG.randint(1, 5)) for degree in range(RNG.randint(0, 7) + 1)}
        coefficients = clean(coefficients)
        source = poly_source(coefficients)
        expected_derivative = derivative_poly(coefficients)
        actual = solve_math_request({"operation": "calculus.derivative", "data": {"expression": source, "variable": "x"}})
        try:
            observed = poly_from_trusted_output(actual["result"]["exact"])
        except Exception as exc:
            mismatches.append({"family": "derivative_parse", "error": type(exc).__name__})
        else:
            if observed != expected_derivative:
                mismatches.append({"family": "derivative", "case": _})
        counts["polynomial_derivative_fraction_oracle"] += 1

        actual = solve_math_request({"operation": "calculus.integral", "data": {"expression": source, "variable": "x"}})
        try:
            observed_anti = poly_from_trusted_output(actual["result"]["exact"])
            differentiated = derivative_poly(observed_anti)
        except Exception as exc:
            mismatches.append({"family": "integral_parse", "error": type(exc).__name__})
        else:
            if differentiated != coefficients:
                mismatches.append({"family": "integral_derivative_identity", "case": _})
            if actual["result"].get("constant_of_integration") != "C (arbitrary real constant)":
                mismatches.append({"family": "integral_constant", "case": _})
        counts["polynomial_integral_fraction_oracle"] += 1

        lower = Fraction(RNG.randint(-4, 1), RNG.randint(1, 4))
        upper = lower + Fraction(RNG.randint(1, 8), RNG.randint(1, 4))
        actual = solve_math_request({"operation": "calculus.integral", "data": {
            "expression": source, "variable": "x", "lower": fmt_fraction(lower), "upper": fmt_fraction(upper)}})
        expected = integrate_poly(coefficients, lower, upper)
        try:
            observed = Fraction(actual["result"]["exact"])
        except Exception:
            mismatches.append({"family": "definite_integral_parse", "case": _})
        else:
            if observed != expected:
                mismatches.append({"family": "definite_integral", "case": _})
        counts["definite_integral_fraction_oracle"] += 1

    # Exact random linear systems: independent Gaussian elimination.
    for case in range(180):
        dimension = RNG.choice([2, 3])
        while True:
            matrix = [[RNG.randint(-5, 5) for _ in range(dimension)] for _ in range(dimension)]
            vector = [RNG.randint(-8, 8) for _ in range(dimension)]
            expected = gaussian_solve(matrix, vector)
            if expected is not None:
                break
        names = ["x", "y", "z"][:dimension]
        equations = []
        for row, rhs in zip(matrix, vector):
            left = "+".join(f"({coef})*{name}" for coef, name in zip(row, names))
            equations.append(f"{left}={rhs}")
        output = solve_math_request({"operation": "school.solve_system", "data": {"equations": equations, "variables": names}})
        if output["status"] != "solved" or len(output["result"]["solutions"]) != 1:
            mismatches.append({"family": "linear_system_status", "case": case})
        else:
            solution = output["result"]["solutions"][0]
            observed = [Fraction(solution[name]) for name in names]
            if observed != expected:
                mismatches.append({"family": "linear_system_solution", "case": case})
        counts["linear_system_fraction_gaussian_oracle"] += 1

    # Numeric regression summary, exact rational formulas.
    for case in range(160):
        xs = [Fraction(RNG.randint(-9, 9), RNG.randint(1, 5)) for _ in range(5)]
        if len(set(xs)) == 1:
            xs[0] += 1
        ys = [Fraction(RNG.randint(-9, 9), RNG.randint(1, 5)) for _ in xs]
        expected = sample_regression(xs, ys)
        output = solve_math_request({"operation": "statistics.linear_regression", "data": {
            "x": [fmt_fraction(x) for x in xs], "y": [fmt_fraction(y) for y in ys]}})
        observed = output.get("result", {})
        try:
            actual = tuple(Fraction(observed[key]) for key in ("slope", "intercept", "residual_sum_squares", "r_squared"))
        except Exception:
            mismatches.append({"family": "regression_parse", "case": case})
        else:
            if actual != expected:
                mismatches.append({"family": "regression", "case": case})
        counts["regression_fraction_oracle"] += 1

    # Binomial PMF against an independent Fraction/combinatorics formula.
    import math as _math
    for case in range(180):
        n = RNG.randint(0, 30)
        denominator = RNG.randint(2, 9)
        p = Fraction(RNG.randint(0, denominator), denominator)
        k = RNG.randint(0, n)
        output = solve_math_request({"operation": "probability.distribution_summary", "data": {
            "distribution": "binomial", "parameters": {"n": n, "p": fmt_fraction(p)}, "at": str(k)}})
        expected = Fraction(_math.comb(n, k)) * p**k * (1-p)**(n-k)
        observed = Fraction(output["result"]["pmf"])
        if observed != expected:
            mismatches.append({"family": "binomial_pmf", "case": case})
        counts["binomial_probability_fraction_oracle"] += 1

    # Independent Floyd-Warshall oracle vs Dijkstra output.
    for case in range(120):
        n = RNG.randint(3, 7)
        nodes = [f"N{i}" for i in range(n)]
        inf = Fraction(10**12)
        dist = [[Fraction(0) if i == j else inf for j in range(n)] for i in range(n)]
        edges = []
        for i in range(n):
            for j in range(i+1, n):
                if RNG.random() < 0.48:
                    weight = RNG.randint(0, 20)
                    edges.append([nodes[i], nodes[j], weight])
                    dist[i][j] = dist[j][i] = min(dist[i][j], Fraction(weight))
        for k in range(n):
            for i in range(n):
                for j in range(n):
                    dist[i][j] = min(dist[i][j], dist[i][k] + dist[k][j])
        output = solve_math_request({"operation": "discrete.shortest_path", "data": {
            "nodes": nodes, "edges": edges, "start": nodes[0], "goal": nodes[-1]}})
        expected = dist[0][-1]
        actual_distance = output["result"].get("distance")
        if expected == inf:
            if actual_distance is not None:
                mismatches.append({"family": "shortest_path_unreachable", "case": case})
        else:
            if actual_distance is None or Fraction(actual_distance) != expected:
                mismatches.append({"family": "shortest_path_distance", "case": case})
            else:
                path = output["result"]["path"]
                total = Fraction(0)
                edge_map = {(min(a,b), max(a,b)): Fraction(w) for a,b,w in edges}
                for a,b in zip(path, path[1:]):
                    total += edge_map[(min(a,b), max(a,b))]
                if total != expected:
                    mismatches.append({"family": "shortest_path_path_weight", "case": case})
        counts["shortest_path_floyd_warshall_oracle"] += 1

    # Quadratic optimization on a closed interval with a manual vertex/endpoints oracle.
    for case in range(120):
        a = RNG.randint(1, 8)
        b = RNG.randint(-12, 12)
        c = RNG.randint(-10, 10)
        low = RNG.randint(-8, 0)
        high = RNG.randint(1, 9)
        vertex = Fraction(-b, 2*a)
        candidates = [Fraction(low), Fraction(high)]
        if low <= vertex <= high:
            candidates.append(vertex)
        expected_x = min(candidates, key=lambda x: a*x*x+b*x+c)
        expected_value = a*expected_x**2+b*expected_x+c
        expr = f"{a}*x^2+({b})*x+({c})"
        output = solve_math_request({"operation": "optimization.minimize_interval", "data": {
            "expression": expr, "variable": "x", "lower": str(low), "upper": str(high)}})
        if output["status"] != "solved" or Fraction(output["result"]["x"]) != expected_x or Fraction(output["result"]["value"]) != expected_value:
            mismatches.append({"family": "quadratic_minimum", "case": case, "expression": expr, "lower": low, "upper": high, "expected_x": fmt_fraction(expected_x), "expected_value": fmt_fraction(expected_value), "observed": output.get("result")})
        counts["quadratic_interval_optimization_oracle"] += 1

    # For upper triangular matrices, eigenvalues are exactly the diagonal entries.
    for case in range(120):
        n = RNG.randint(2, 5)
        matrix = [[0 for _ in range(n)] for _ in range(n)]
        diagonal = [RNG.randint(-9, 9) for _ in range(n)]
        for i in range(n):
            matrix[i][i] = diagonal[i]
            for j in range(i+1, n):
                matrix[i][j] = RNG.randint(-5, 5)
        output = solve_math_request({"operation": "linear_algebra.eigenvalues", "data": {"matrix": matrix}})
        actual = []
        for item in output["result"]["eigenvalues"]:
            actual.extend([Fraction(item["value"])] * int(item["multiplicity"]))
        if sorted(actual) != sorted(Fraction(value) for value in diagonal):
            mismatches.append({"family": "triangular_eigenvalues", "case": case})
        counts["upper_triangular_eigenvalue_oracle"] += 1

    total = sum(counts.values())
    report = {
        "audit_id": "FAHMYAR-PHASE-BC-INDEPENDENT-ORACLES-001",
        "engine_version": "0.5.0-alpha",
        "seed": SEED,
        "method": "Independent deterministic Fraction/Python AST/Floyd-Warshall/Gaussian-elimination formulas; synthetic-only inputs",
        "counts": counts,
        "total_checks": total,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches[:100],
        "status": "PASS" if not mismatches else "FAIL",
        "limitations": [
            "This audit covers the listed operation families only, not all mathematical disciplines.",
            "The test set is synthetic and fixed-seed, not blind classroom/generalization evidence.",
            "ODE, multivariable symbolic identities and several transcendental limits use separate curated tests, not randomized independent oracles."
        ],
    }
    out = ROOT / "reports" / "PHASE_BC_INDEPENDENT_ORACLE_AUDIT_0.5.0-alpha.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"total_checks": total, "mismatch_count": len(mismatches), "status": report["status"], "output": str(out)}, ensure_ascii=False))
    if mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
