"""Optional DEV-ONLY cross-check of selected math kernels against SymPy.

SymPy is not a Fahmyar runtime dependency and is never imported by the product.
This tool uses deterministic synthetic inputs only.
"""
from __future__ import annotations

import json
import random
from fractions import Fraction
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import sympy as sp

from fahmyar_core.math_workbench import _poly_derivative, _poly_eval, parse_polynomial, solve_math_request

SEED = 20261209
X = sp.symbols("x")
RNG = random.Random(SEED)


def fraction_sympy(value: Fraction):
    return sp.Rational(value.numerator, value.denominator)


def parse_exact_root(text: str):
    return sp.sympify(text.replace("√", "sqrt"), locals={"sqrt": sp.sqrt})


def interval_contains(interval: dict, point: int) -> bool:
    x = sp.Integer(point)
    if interval["lower"] is not None:
        lower = parse_exact_root(interval["lower"])
        cmp = sp.simplify(x - lower)
        if cmp < 0 or (cmp == 0 and not interval["lower_inclusive"]):
            return False
    if interval["upper"] is not None:
        upper = parse_exact_root(interval["upper"])
        cmp = sp.simplify(x - upper)
        if cmp > 0 or (cmp == 0 and not interval["upper_inclusive"]):
            return False
    return True


def main() -> None:
    counts = {
        "random_polynomial_evaluation": 0,
        "random_polynomial_derivative": 0,
        "random_arithmetic": 0,
        "random_linear_systems": 0,
        "random_quadratic_inequality_membership": 0,
        "random_complex_arithmetic": 0,
        "random_matrix_inverses": 0,
    }
    mismatches: list[dict] = []

    for _ in range(1000):
        coefficients = [RNG.randint(-9, 9) for _ in range(RNG.randint(1, 6))]
        if not any(coefficients):
            coefficients[0] = 1
        source = "+".join(
            f"({coefficient})" + ("" if degree == 0 else "x" if degree == 1 else f"x^{degree}")
            for degree, coefficient in enumerate(coefficients) if coefficient
        ) or "0"
        parsed, _variable = parse_polynomial(source)
        at = Fraction(RNG.randint(-5, 5), RNG.randint(1, 7))
        ours = _poly_eval(parsed, at)
        symbolic = sum(sp.Integer(coefficient) * X**degree for degree, coefficient in enumerate(coefficients))
        expected = sp.simplify(symbolic.subs(X, fraction_sympy(at)))
        if fraction_sympy(ours) != expected:
            mismatches.append({"family": "polynomial_evaluation", "source": source})
        counts["random_polynomial_evaluation"] += 1

        ours_derivative = _poly_derivative(parsed)
        symbolic_derivative = sp.Poly(sp.diff(symbolic, X), X)
        for degree in range(0, 7):
            ours_coefficient = ours_derivative.get(degree, Fraction(0))
            expected_coefficient = symbolic_derivative.coeff_monomial(X**degree)
            if fraction_sympy(ours_coefficient) != expected_coefficient:
                mismatches.append({"family": "polynomial_derivative", "source": source, "degree": degree})
                break
        counts["random_polynomial_derivative"] += 1

    for _ in range(500):
        a = Fraction(RNG.randint(-20, 20), RNG.randint(1, 10))
        b = Fraction(RNG.randint(-20, 20), RNG.randint(1, 10))
        c = Fraction(RNG.randint(-20, 20), RNG.randint(1, 10))
        operator = RNG.choice(["+", "-", "*"])
        source = f"({a.numerator}/{a.denominator}){operator}({b.numerator}/{b.denominator})+({c.numerator}/{c.denominator})"
        output = solve_math_request({"operation": "arithmetic.evaluate", "data": {"expression": source}})
        expected = a + b + c if operator == "+" else a - b + c if operator == "-" else a * b + c
        if output["status"] != "solved" or Fraction(output["result"]["exact"]) != expected:
            mismatches.append({"family": "rational_arithmetic", "source": source})
        counts["random_arithmetic"] += 1

    for dimension in range(1, 5):
        for _ in range(50):
            matrix = [[RNG.randint(-5, 5) for _ in range(dimension)] for _ in range(dimension)]
            vector = [RNG.randint(-7, 7) for _ in range(dimension)]
            output = solve_math_request({"operation": "linear_algebra.solve_system", "data": {"matrix": matrix, "vector": vector}})
            A, b = sp.Matrix(matrix), sp.Matrix(vector)
            rank, augmented_rank = A.rank(), A.row_join(b).rank()
            expected_type = "no_solution" if augmented_rank > rank else "infinitely_many" if rank < dimension else "unique"
            if output["status"] != "solved" or output["result"]["solution_type"] != expected_type:
                mismatches.append({"family": "linear_system", "matrix": matrix, "vector": vector})
            elif expected_type == "unique":
                expected_solution = list(A.inv() * b)
                actual_solution = [sp.Rational(item) for item in output["result"]["solution"]]
                if expected_solution != actual_solution:
                    mismatches.append({"family": "linear_system_solution", "matrix": matrix, "vector": vector})
            counts["random_linear_systems"] += 1

    relation_symbols = [">", ">=", "<", "<=", "=", "!="]
    for _ in range(300):
        a = RNG.choice([i for i in range(-5, 6) if i])
        b = RNG.randint(-10, 10)
        c = RNG.randint(-10, 10)
        relation = RNG.choice(relation_symbols)
        source = f"{a}x^2+({b})x+({c}){relation}0"
        output = solve_math_request({"operation": "algebra.inequality.solve", "data": {"inequality": source}})
        if output["status"] != "solved":
            mismatches.append({"family": "quadratic_inequality_status", "source": source, "output": output})
            counts["random_quadratic_inequality_membership"] += 17
            continue
        result = output["result"]
        for point in range(-8, 9):
            actual_value = a * point * point + b * point + c
            expected_member = {
                ">": actual_value > 0,
                ">=": actual_value >= 0,
                "<": actual_value < 0,
                "<=": actual_value <= 0,
                "=": actual_value == 0,
                "!=": actual_value != 0,
            }[relation]
            output_member = any(interval_contains(interval, point) for interval in result["intervals"]) or any(
                sp.simplify(sp.Integer(point) - parse_exact_root(value)) == 0 for value in result["points"]
            )
            if output_member != expected_member:
                mismatches.append({"family": "quadratic_inequality_membership", "source": source, "point": point,
                                   "expected": expected_member, "observed": output_member})
                break
            counts["random_quadratic_inequality_membership"] += 1


    # Exact complex arithmetic: compare each operation to SymPy over rational components.
    for _ in range(250):
        ar = Fraction(RNG.randint(-9, 9), RNG.randint(1, 7))
        ai = Fraction(RNG.randint(-9, 9), RNG.randint(1, 7))
        br = Fraction(RNG.randint(-9, 9), RNG.randint(1, 7))
        bi = Fraction(RNG.randint(-9, 9), RNG.randint(1, 7))
        if br == 0 and bi == 0:
            br = Fraction(1)
        a = {"real": str(ar.numerator) if ar.denominator == 1 else f"{ar.numerator}/{ar.denominator}",
             "imaginary": str(ai.numerator) if ai.denominator == 1 else f"{ai.numerator}/{ai.denominator}"}
        b = {"real": str(br.numerator) if br.denominator == 1 else f"{br.numerator}/{br.denominator}",
             "imaginary": str(bi.numerator) if bi.denominator == 1 else f"{bi.numerator}/{bi.denominator}"}
        za = fraction_sympy(ar) + fraction_sympy(ai) * sp.I
        zb = fraction_sympy(br) + fraction_sympy(bi) * sp.I
        for operation, expected in (
            ("complex.add", sp.expand(za + zb)),
            ("complex.subtract", sp.expand(za - zb)),
            ("complex.multiply", sp.expand(za * zb)),
            ("complex.divide", sp.cancel(za / zb)),
        ):
            output = solve_math_request({"operation": operation, "data": {"a": a, "b": b}})
            if output["status"] != "solved":
                mismatches.append({"family": "complex_arithmetic_status", "operation": operation})
            else:
                actual_real = sp.Rational(output["result"]["real"])
                actual_imag = sp.Rational(output["result"]["imaginary"])
                if sp.simplify(actual_real + actual_imag * sp.I - expected) != 0:
                    mismatches.append({"family": "complex_arithmetic", "operation": operation})
            counts["random_complex_arithmetic"] += 1

        exponent = RNG.randint(-5, 5)
        if exponent < 0 and ar == 0 and ai == 0:
            ar = Fraction(1)
            a["real"] = "1"
        base = fraction_sympy(ar) + fraction_sympy(ai) * sp.I
        output = solve_math_request({"operation": "complex.power_integer", "data": {"value": a, "exponent": exponent}})
        expected_power = sp.simplify(base ** exponent)
        if output["status"] != "solved":
            mismatches.append({"family": "complex_power_status", "exponent": exponent})
        else:
            actual = sp.Rational(output["result"]["real"]) + sp.Rational(output["result"]["imaginary"]) * sp.I
            if sp.simplify(actual - expected_power) != 0:
                mismatches.append({"family": "complex_power", "exponent": exponent})
        counts["random_complex_arithmetic"] += 1

        modulus = solve_math_request({"operation": "complex.modulus", "data": {"value": a}})
        expected_radicand = sp.simplify(fraction_sympy(ar) ** 2 + fraction_sympy(ai) ** 2)
        if modulus["status"] != "solved" or sp.Rational(modulus["result"]["radicand"]) != expected_radicand:
            mismatches.append({"family": "complex_modulus"})
        counts["random_complex_arithmetic"] += 1

    # Random nonsingular matrices: verify exact inverse against independent symbolic algebra.
    for _ in range(100):
        dimension = RNG.randint(1, 4)
        matrix = None
        sym_matrix = None
        for _attempt in range(30):
            candidate = [[RNG.randint(-4, 4) for _ in range(dimension)] for _ in range(dimension)]
            candidate_sym = sp.Matrix(candidate)
            if candidate_sym.det() != 0:
                matrix, sym_matrix = candidate, candidate_sym
                break
        if matrix is None:
            mismatches.append({"family": "matrix_inverse_fixture_generation"})
            counts["random_matrix_inverses"] += 1
            continue
        output = solve_math_request({"operation": "linear_algebra.inverse", "data": {"matrix": matrix}})
        expected_inverse = sym_matrix.inv()
        if output["status"] != "solved" or not output["result"]["invertible"]:
            mismatches.append({"family": "matrix_inverse_status", "dimension": dimension})
        else:
            actual_inverse = sp.Matrix([[sp.Rational(value) for value in row] for row in output["result"]["exact"]])
            if actual_inverse != expected_inverse:
                mismatches.append({"family": "matrix_inverse", "dimension": dimension})
        counts["random_matrix_inverses"] += 1

    report = {
        "audit_id": "MATH-WORKBENCH-SYMPY-CROSSCHECK-2026-12-09-02",
        "method": "DEV-only deterministic random cross-check against SymPy; product runtime does not import SymPy",
        "seed": SEED,
        "sympy_version": sp.__version__,
        "counts": counts,
        "checks_total": sum(counts.values()),
        "mismatches": mismatches,
        "mismatch_count": len(mismatches),
        "status": "PASS" if not mismatches else "FAIL",
        "limitations": [
            "Synthetic random checks only; not a proof of correctness.",
            "Does not establish all mathematical domains or blind educational performance.",
            "SymPy is a development oracle only, not a product dependency or runtime engine.",
        ],
    }
    target = ROOT / "reports" / "MATH_WORKBENCH_SYMPY_CROSSCHECK_v1.0.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("seed", "sympy_version", "counts", "checks_total", "mismatch_count", "status")}, ensure_ascii=False, indent=2))
    if mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
