"""Independent, deliberately narrow verifiers for selected symbolic operations."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from typing import Any
import re

@dataclass(frozen=True)
class VerificationResult:
    status: str  # pass | fail | unknown | not_run
    verifier_id: str
    checks: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()
    evidence: dict[str, Any] | None = None
    def to_dict(self): return asdict(self)

def _has_domain_sensitive_syntax(source: str) -> bool:
    """Detect actual excluded-domain conditions, not harmless rational constants.

    A slash alone is not sufficient: ``x/3`` is a polynomial over Q and does
    not remove any points from the domain. The safe parser records the
    denominator operands before SymPy simplification, which preserves cases
    such as ``x/x`` and negative powers. For equations, inspect both sides.
    Any parse ambiguity stays fail-closed.
    """
    if not isinstance(source, str) or not source.strip():
        return True
    parts = source.split("=") if source.count("=") == 1 else [source]
    try:
        from .advanced_math import parse_expr_safe_with_domain
        for part in parts:
            _expression, constraints = parse_expr_safe_with_domain(part)
            if constraints:
                return True
        return False
    except Exception:
        return True


def _domain_constraint_factors(constraints: list[str], symbols: list[Any]):
    """Return normalized irreducible polynomial factors for excluded sets.

    The output expression may legitimately remove some singularities from
    the simplified formula, provided the original input-domain exclusions
    are still carried separately. Candidate exclusions must therefore be a
    subset of original exclusions, not textually identical to them.
    """
    import sympy as sp
    factors: set[str] = set()
    for constraint in constraints:
        if not isinstance(constraint, str) or not constraint.endswith(" != 0"):
            return None
        expression_text = constraint[:-5].strip()
        if not expression_text:
            return None
        expression = _parse(expression_text)
        try:
            # The simplified rational expression may no longer contain a
            # symbol that remains in its original-domain exclusion (x/x -> 1).
            # Include symbols found in the constraint itself.
            factor_symbols = sorted(expression.free_symbols | set(symbols), key=str)
            _coefficient, items = sp.factor_list(expression, *factor_symbols) if factor_symbols else sp.factor_list(expression)
            for factor, _power in items:
                if not factor.free_symbols:
                    continue
                normalized_symbols = sorted(factor.free_symbols | set(factor_symbols), key=str)
                normalized = sp.Poly(factor, *normalized_symbols, domain=sp.QQ).monic().as_expr()
                factors.add(sp.sstr(normalized))
        except Exception:
            return None
    return factors

def _parse(expr: str):
    from .advanced_math import parse_expr_safe
    if not isinstance(expr, str) or not expr or len(expr) > 500:
        raise ValueError("expression_out_of_bounds")
    return parse_expr_safe(expr)


def _b1_fraction(value):
    from decimal import Decimal
    from fractions import Fraction

    if isinstance(value, bool) or isinstance(value, float) or value is None:
        raise ValueError("invalid_number")
    if isinstance(value, int):
        return Fraction(value)
    if not isinstance(value, str) or not value or len(value) > 100:
        raise ValueError("invalid_number")
    table = str.maketrans(
        "?????????????????????",
        "01234567890123456789."
    )
    value = value.translate(table).strip()
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:/[+-]?\d+)?", value):
        raise ValueError("invalid_number_format")
    if "/" in value:
        n, d = value.split("/")
        if int(d) == 0:
            raise ValueError("zero_denominator")
        return Fraction(int(n), int(d))
    return Fraction(Decimal(value))


def _b1_integer(value):
    if isinstance(value, bool):
        raise ValueError("invalid_integer")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"[+-]?\d+", value.strip()):
        return int(value.strip())
    raise ValueError("invalid_integer")


def _b1_text(value):
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _b1_decimal_matches(actual, expected):
    from decimal import Decimal, localcontext, InvalidOperation
    if not isinstance(actual, str) or len(actual) > 100:
        return False
    try:
        candidate = Decimal(actual)
        if not candidate.is_finite():
            return False
        with localcontext() as ctx:
            ctx.prec = 80
            tolerance = max(Decimal(1), abs(expected)) * Decimal("5e-11")
            return abs(candidate - expected) <= tolerance
    except (InvalidOperation, ValueError):
        return False


def _b1_check(ok, checks, evidence, reason):
    return VerificationResult(
        "pass" if ok else "fail",
        "stdlib-exact-invariants/1.0",
        tuple(checks),
        () if ok else (reason,),
        evidence,
    )


def _verify_batch1(operation, data, result):
    supported = {
        "arithmetic.sqrt", "fraction.simplify",
        "percentage.of", "percentage.change",
        "ratio.simplify", "ratio.split",
        "number_theory.gcd", "number_theory.lcm",
    }
    if operation not in supported:
        return None

    try:
        from decimal import Decimal, localcontext
        from fractions import Fraction
        from math import gcd, lcm, isqrt

        if operation == "arithmetic.sqrt":
            value = _b1_fraction(data["value"])
            if value < 0:
                raise ValueError("negative_square_root_out_of_scope")
            nr, dr = isqrt(value.numerator), isqrt(value.denominator)
            rational = nr * nr == value.numerator and dr * dr == value.denominator
            with localcontext() as ctx:
                ctx.prec = 80
                radicand = Decimal(value.numerator) / Decimal(value.denominator)
                if rational:
                    root = Fraction(nr, dr)
                    exact = _b1_text(root)
                    decimal = Decimal(root.numerator) / Decimal(root.denominator)
                else:
                    exact = f"√({_b1_text(value)})"
                    decimal = radicand.sqrt()
            exact_ok = result.get("exact") == exact
            decimal_ok = _b1_decimal_matches(result.get("decimal_approximation"), decimal)
            return _b1_check(
                exact_ok and decimal_ok,
                ("independent_square_root", "exact_result_check", "decimal_result_check"),
                {"expected": exact, "exact_match": exact_ok, "decimal_match": decimal_ok},
                "square_root_result_mismatch",
            )

        if operation == "fraction.simplify":
            n, d = _b1_integer(data["numerator"]), _b1_integer(data["denominator"])
            if d == 0:
                raise ValueError("zero_denominator")
            value = Fraction(n, d)
            expected_gcd = gcd(abs(n), abs(d))
            exact_ok = result.get("exact") == _b1_text(value)
            fields_ok = (
                type(result.get("numerator")) is int
                and type(result.get("denominator")) is int
                and type(result.get("gcd")) is int
                and result.get("numerator") == value.numerator
                and result.get("denominator") == value.denominator
                and result.get("gcd") == expected_gcd
            )
            return _b1_check(
                exact_ok and fields_ok,
                ("independent_fraction_reduction", "numerator_denominator_check", "gcd_check"),
                {"expected": _b1_text(value), "gcd": expected_gcd,
                 "exact_match": exact_ok, "fields_match": fields_ok},
                "fraction_result_mismatch",
            )

        if operation == "percentage.of":
            expected = _b1_fraction(data["percent"]) * _b1_fraction(data["value"]) / 100
            with localcontext() as ctx:
                ctx.prec = 80
                decimal = Decimal(expected.numerator) / Decimal(expected.denominator)
            exact_ok = result.get("exact") == _b1_text(expected)
            decimal_ok = _b1_decimal_matches(result.get("decimal_approximation"), decimal)
            return _b1_check(
                exact_ok and decimal_ok,
                ("independent_percentage_calculation", "exact_check", "decimal_check"),
                {"expected": _b1_text(expected), "exact_match": exact_ok,
                 "decimal_match": decimal_ok},
                "percentage_result_mismatch",
            )

        if operation == "percentage.change":
            old, new = _b1_fraction(data["old"]), _b1_fraction(data["new"])
            if old == 0:
                raise ValueError("zero_baseline_out_of_scope")
            expected = (new - old) / abs(old) * 100
            direction = "increase" if new > old else "decrease" if new < old else "unchanged"
            with localcontext() as ctx:
                ctx.prec = 80
                decimal = Decimal(expected.numerator) / Decimal(expected.denominator)
            exact_ok = result.get("exact_percent") == _b1_text(expected)
            decimal_ok = _b1_decimal_matches(result.get("decimal_percent"), decimal)
            direction_ok = result.get("direction") == direction
            return _b1_check(
                exact_ok and decimal_ok and direction_ok,
                ("independent_change_calculation", "exact_check", "decimal_check", "direction_check"),
                {"expected": _b1_text(expected), "direction": direction,
                 "exact_match": exact_ok, "decimal_match": decimal_ok,
                 "direction_match": direction_ok},
                "percentage_change_mismatch",
            )

        if operation == "ratio.simplify":
            raw = data["values"]
            if not isinstance(raw, list) or not 2 <= len(raw) <= 20:
                raise ValueError("ratio_input_out_of_scope")
            values = [_b1_fraction(v) for v in raw]
            if any(v < 0 for v in values) or all(v == 0 for v in values):
                raise ValueError("ratio_domain_out_of_scope")
            denominator = 1
            for v in values:
                denominator = lcm(denominator, v.denominator)
            integers = [v.numerator * (denominator // v.denominator) for v in values]
            common = 0
            for v in integers:
                common = gcd(common, v)
            parts = [v // (common or 1) for v in integers]
            exact = ":".join(map(str, parts))
            parts_ok = result.get("parts") == parts and all(
                type(v) is int for v in result.get("parts", [])
            )
            exact_ok = result.get("exact") == exact
            return _b1_check(
                exact_ok and parts_ok,
                ("independent_ratio_reduction", "parts_check", "exact_check"),
                {"expected_parts": parts, "expected": exact,
                 "parts_match": parts_ok, "exact_match": exact_ok},
                "ratio_simplification_mismatch",
            )

        if operation == "ratio.split":
            raw = data["values"]
            if not isinstance(raw, list) or not 2 <= len(raw) <= 20:
                raise ValueError("ratio_input_out_of_scope")
            values = [_b1_fraction(v) for v in raw]
            total = _b1_fraction(data["total"])
            weight = sum(values, Fraction(0))
            if total < 0 or any(v < 0 for v in values) or weight == 0:
                raise ValueError("ratio_split_domain_out_of_scope")
            shares = [total * v / weight for v in values]
            texts = [_b1_text(v) for v in shares]
            total_text = _b1_text(sum(shares, Fraction(0)))
            decimals_ok = isinstance(result.get("decimal_shares"), list)
            if decimals_ok:
                actual = result["decimal_shares"]
                decimals_ok = len(actual) == len(shares)
                if decimals_ok:
                    for a, b in zip(actual, shares):
                        with localcontext() as ctx:
                            ctx.prec = 80
                            expected_decimal = Decimal(b.numerator) / Decimal(b.denominator)
                        if not _b1_decimal_matches(a, expected_decimal):
                            decimals_ok = False
                            break
            exact_ok = result.get("exact_shares") == texts
            sum_ok = result.get("sum_check") == total_text
            return _b1_check(
                exact_ok and sum_ok and decimals_ok,
                ("independent_share_calculation", "exact_share_check",
                 "sum_invariant", "decimal_share_check"),
                {"expected_shares": texts, "expected_sum": total_text,
                 "exact_match": exact_ok, "sum_match": sum_ok,
                 "decimal_match": decimals_ok},
                "ratio_split_mismatch",
            )

        if operation in {"number_theory.gcd", "number_theory.lcm"}:
            raw = data["values"]
            if not isinstance(raw, list) or not 2 <= len(raw) <= 100:
                raise ValueError("integer_list_out_of_scope")
            values = [_b1_integer(v) for v in raw]
            expected = values[0]
            for v in values[1:]:
                expected = gcd(expected, v) if operation.endswith(".gcd") else lcm(expected, v)
            expected = str(abs(expected))
            ok = result.get("exact") == expected
            return _b1_check(
                ok, ("independent_integer_calculation", "exact_result_check"),
                {"expected": expected, "match": ok},
                "gcd_lcm_result_mismatch",
            )

    except Exception as exc:
        return VerificationResult(
            "unknown", "stdlib-exact-invariants/1.0",
            reasons=(type(exc).__name__ + ":batch1_verification_out_of_scope",),
        )
    return None



def _verify_batch2(operation, data, result):
    supported = {
        "vectors.magnitude", "vectors.add", "vectors.subtract",
        "vectors.dot", "vectors.cross",
        "coordinate_geometry.midpoint", "coordinate_geometry.distance",
        "coordinate_geometry.slope",
        "combinatorics.factorial", "combinatorics.permutation",
        "combinatorics.combination",
    }
    if operation not in supported:
        return None

    try:
        from fractions import Fraction
        from decimal import Decimal, localcontext
        from math import factorial, comb, isqrt

        def decimal_of(value):
            with localcontext() as ctx:
                ctx.prec = 80
                return Decimal(value.numerator) / Decimal(value.denominator)

        def scalar_check(expected):
            exact_ok = result.get("exact") == _b1_text(expected)
            decimal_ok = _b1_decimal_matches(
                result.get("decimal_approximation"), decimal_of(expected)
            )
            return _b2_decision(
                exact_ok and decimal_ok,
                ("independent_fraction_calculation", "exact_result_check",
                 "decimal_result_check"),
                {"expected": _b1_text(expected),
                 "exact_match": exact_ok, "decimal_match": decimal_ok},
                "scalar_result_mismatch",
            )

        def root_check(squared):
            nr = isqrt(squared.numerator)
            dr = isqrt(squared.denominator)
            rational = (
                nr * nr == squared.numerator
                and dr * dr == squared.denominator
            )
            if rational:
                root = Fraction(nr, dr)
                exact = _b1_text(root)
                decimal = decimal_of(root)
            else:
                exact = f"?({_b1_text(squared)})"
                with localcontext() as ctx:
                    ctx.prec = 80
                    decimal = decimal_of(squared).sqrt()

            exact_ok = result.get("exact") == exact
            decimal_ok = _b1_decimal_matches(
                result.get("decimal_approximation"), decimal
            )
            return _b2_decision(
                exact_ok and decimal_ok,
                ("independent_square_root", "exact_result_check",
                 "decimal_result_check"),
                {"expected": exact, "exact_match": exact_ok,
                 "decimal_match": decimal_ok},
                "magnitude_or_distance_mismatch",
            )

        if operation.startswith("combinatorics."):
            n = _b1_integer(data.get("n"))
            if not 0 <= n <= 1000:
                raise ValueError("n_out_of_scope")

            if operation == "combinatorics.factorial":
                expected = factorial(n)
            else:
                r = _b1_integer(data.get("r"))
                if not 0 <= r <= n:
                    raise ValueError("r_out_of_scope")
                if operation == "combinatorics.permutation":
                    expected = factorial(n) // factorial(n - r)
                else:
                    expected = comb(n, r)

            exact = str(expected)
            ok = result.get("exact") == exact
            return _b2_decision(
                ok,
                ("independent_standard_library_combinatorics",
                 "exact_integer_result_check"),
                {"expected": exact, "match": ok},
                "combinatorics_result_mismatch",
            )

        if operation.startswith("vectors."):
            raw_a = data.get("a")
            if not isinstance(raw_a, list) or len(raw_a) not in (2, 3):
                raise ValueError("invalid_vector_a")
            a = [_b1_fraction(v) for v in raw_a]

            if operation == "vectors.magnitude":
                squared = sum((v * v for v in a), Fraction(0))
                return root_check(squared)

            raw_b = data.get("b")
            if not isinstance(raw_b, list) or len(raw_b) not in (2, 3):
                raise ValueError("invalid_vector_b")
            b = [_b1_fraction(v) for v in raw_b]
            if len(a) != len(b):
                raise ValueError("vector_dimension_mismatch")

            if operation == "vectors.add":
                expected = [x + y for x, y in zip(a, b)]
            elif operation == "vectors.subtract":
                expected = [x - y for x, y in zip(a, b)]
            elif operation == "vectors.dot":
                expected = sum((x * y for x, y in zip(a, b)), Fraction(0))
                return scalar_check(expected)
            elif operation == "vectors.cross":
                if len(a) == 2:
                    expected = a[0] * b[1] - a[1] * b[0]
                    return scalar_check(expected)
                expected = [
                    a[1] * b[2] - a[2] * b[1],
                    a[2] * b[0] - a[0] * b[2],
                    a[0] * b[1] - a[1] * b[0],
                ]
            else:
                return None

            expected_text = [_b1_text(v) for v in expected]
            ok = result.get("exact") == expected_text
            return _b2_decision(
                ok,
                ("independent_component_arithmetic", "exact_vector_check"),
                {"expected": expected_text, "match": ok},
                "vector_result_mismatch",
            )

        if operation.startswith("coordinate_geometry."):
            p1, p2 = data.get("point1"), data.get("point2")
            if (not isinstance(p1, list) or not isinstance(p2, list)
                    or len(p1) != 2 or len(p2) != 2):
                raise ValueError("invalid_coordinate_points")

            x1, y1 = (_b1_fraction(v) for v in p1)
            x2, y2 = (_b1_fraction(v) for v in p2)

            if operation == "coordinate_geometry.midpoint":
                expected = [_b1_text((x1 + x2) / 2), _b1_text((y1 + y2) / 2)]
                ok = result.get("exact") == expected
                return _b2_decision(
                    ok,
                    ("independent_midpoint_formula", "exact_coordinate_check"),
                    {"expected": expected, "match": ok},
                    "midpoint_result_mismatch",
                )

            if operation == "coordinate_geometry.distance":
                squared = (x2 - x1) ** 2 + (y2 - y1) ** 2
                return root_check(squared)

            if operation == "coordinate_geometry.slope":
                if x1 == x2:
                    exact = f"x={_b1_text(x1)}"
                    ok = (
                        result.get("line_type") == "vertical"
                        and result.get("slope") is None
                        and result.get("exact") == exact
                    )
                    return _b2_decision(
                        ok,
                        ("independent_vertical_line_test",
                         "undefined_slope_check", "line_equation_check"),
                        {"expected": exact, "match": ok},
                        "vertical_line_result_mismatch",
                    )

                slope = (y2 - y1) / (x2 - x1)
                intercept = y1 - slope * x1
                slope_text = _b1_text(slope)
                intercept_text = _b1_text(intercept)
                exact = "y=" + slope_text + "x" + (
                    f"+{intercept_text}" if intercept >= 0 else intercept_text
                )
                ok = (
                    result.get("line_type") == "non_vertical"
                    and result.get("slope") == slope_text
                    and result.get("y_intercept") == intercept_text
                    and result.get("exact") == exact
                )
                return _b2_decision(
                    ok,
                    ("independent_slope_calculation",
                     "independent_y_intercept_calculation",
                     "line_equation_check"),
                    {"expected_slope": slope_text,
                     "expected_intercept": intercept_text,
                     "expected_equation": exact, "match": ok},
                    "slope_result_mismatch",
                )

    except Exception as exc:
        return VerificationResult(
            "unknown",
            "stdlib-vector-geometry-combinatorics/1.0",
            reasons=(type(exc).__name__ + ":batch2_verification_out_of_scope",),
        )

    return None


def _b2_decision(ok, checks, evidence, reason):
    return VerificationResult(
        "pass" if ok else "fail",
        "stdlib-vector-geometry-combinatorics/1.0",
        tuple(checks),
        () if ok else (reason,),
        evidence,
    )



def _b5_decision(ok, checks, evidence, reason):
    return VerificationResult(
        "pass" if ok else "fail",
        "stdlib-probability-sequences/1.0",
        tuple(checks),
        () if ok else (reason,),
        evidence,
    )


def _verify_batch5(operation, data, result):
    supported = {
        "probability.classical",
        "probability.complement",
        "probability.union",
        "probability.independent_product",
        "probability.conditional",
        "sequences.arithmetic",
        "sequences.geometric",
    }
    if operation not in supported:
        return None

    try:
        from fractions import Fraction
        from decimal import Decimal, localcontext

        if operation.startswith("probability."):
            if operation == "probability.classical":
                favorable = _b1_integer(data.get("favorable"))
                total = _b1_integer(data.get("total"))

                if total < 1 or favorable < 0 or favorable > total:
                    raise ValueError("classical_probability_out_of_scope")

                expected = Fraction(favorable, total)
                expected_percent = expected * 100
                with localcontext() as ctx:
                    ctx.prec = 80
                    decimal_value = (
                        Decimal(expected.numerator) / Decimal(expected.denominator)
                    )

                exact_ok = result.get("exact") == _b1_text(expected)
                percent_ok = result.get("percent") == _b1_text(expected_percent)
                decimal_ok = _b1_decimal_matches(
                    result.get("decimal_approximation"), decimal_value
                )

                return _b5_decision(
                    exact_ok and percent_ok and decimal_ok,
                    ("independent_favorable_over_total",
                     "exact_probability_check",
                     "percentage_check",
                     "decimal_approximation_check"),
                    {
                        "expected": _b1_text(expected),
                        "expected_percent": _b1_text(expected_percent),
                        "exact_match": exact_ok,
                        "percent_match": percent_ok,
                        "decimal_match": decimal_ok,
                    },
                    "classical_probability_mismatch",
                )

            if operation == "probability.complement":
                p = _b1_fraction(data.get("p"))
                if not 0 <= p <= 1:
                    raise ValueError("probability_out_of_range")
                expected = 1 - p

            elif operation == "probability.union":
                a = _b1_fraction(data.get("p_a"))
                b = _b1_fraction(data.get("p_b"))
                intersection = _b1_fraction(data.get("p_intersection"))

                if not all(0 <= value <= 1 for value in (a, b, intersection)):
                    raise ValueError("probability_out_of_range")
                if intersection > min(a, b) or a + b - intersection > 1:
                    raise ValueError("inconsistent_probability_inputs")

                expected = a + b - intersection

            elif operation == "probability.independent_product":
                if data.get("independent") is not True:
                    raise ValueError("independence_not_asserted")
                a = _b1_fraction(data.get("p_a"))
                b = _b1_fraction(data.get("p_b"))
                if not 0 <= a <= 1 or not 0 <= b <= 1:
                    raise ValueError("probability_out_of_range")
                expected = a * b

            else:
                intersection = _b1_fraction(data.get("p_intersection"))
                denominator = _b1_fraction(data.get("p_b"))
                if not 0 <= intersection <= 1 or not 0 <= denominator <= 1:
                    raise ValueError("probability_out_of_range")
                if denominator == 0 or intersection > denominator:
                    raise ValueError("invalid_conditional_probability")
                expected = intersection / denominator

            exact = _b1_text(expected)
            matches = result.get("exact") == exact

            return _b5_decision(
                matches,
                ("independent_probability_formula",
                 "exact_fraction_result_check"),
                {"expected_exact": exact, "match": matches},
                "probability_result_mismatch",
            )

        if operation == "sequences.arithmetic":
            first = _b1_fraction(data.get("first"))
            difference = _b1_fraction(data.get("difference"))
            n = _b1_integer(data.get("n"))

            if not 1 <= n <= 1_000_000:
                raise ValueError("arithmetic_sequence_n_out_of_scope")

            expected_term = first + (n - 1) * difference
            expected_sum = Fraction(n, 2) * (
                2 * first + (n - 1) * difference
            )

        else:
            first = _b1_fraction(data.get("first"))
            ratio = _b1_fraction(data.get("ratio"))
            n = _b1_integer(data.get("n"))

            if not 1 <= n <= 500:
                raise ValueError("geometric_sequence_n_out_of_scope")

            expected_term = first * ratio ** (n - 1)
            expected_sum = (
                first * n if ratio == 1
                else first * (ratio ** n - 1) / (ratio - 1)
            )

            if max(
                expected_term.numerator.bit_length(),
                expected_term.denominator.bit_length(),
                expected_sum.numerator.bit_length(),
                expected_sum.denominator.bit_length(),
            ) > 100000:
                raise ValueError("geometric_sequence_result_too_large")

        term_text = _b1_text(expected_term)
        sum_text = _b1_text(expected_sum)

        term_ok = result.get("nth_term") == term_text
        sum_ok = result.get("sum_first_n") == sum_text

        return _b5_decision(
            term_ok and sum_ok,
            (
                "independent_sequence_term_formula",
                "independent_sequence_sum_formula",
                "exact_fraction_result_check",
            ),
            {
                "expected_nth_term": term_text,
                "expected_sum_first_n": sum_text,
                "term_match": term_ok,
                "sum_match": sum_ok,
            },
            "sequence_result_mismatch",
        )

    except Exception as exc:
        return VerificationResult(
            "unknown",
            "stdlib-probability-sequences/1.0",
            reasons=(type(exc).__name__ + ":batch5_verification_out_of_scope",),
        )

    return None



def _b6_decision(ok, checks, evidence, reason):
    return VerificationResult(
        "pass" if ok else "fail",
        "stdlib-math-family/1.0",
        tuple(checks),
        () if ok else (reason,),
        evidence,
    )


def _b6_poly(source):
    import sympy as sp
    if not isinstance(source, str):
        raise ValueError("polynomial_text_required")
    expr = _parse(source)
    symbols = sorted(expr.free_symbols, key=str)
    if len(symbols) > 1 or not expr.is_polynomial(*symbols):
        raise ValueError("polynomial_scope_required")
    variable = symbols[0] if symbols else sp.Symbol("x")
    return expr, variable


def _b6_sympy_fraction(value):
    import sympy as sp
    value = sp.cancel(value)
    if not value.is_Rational:
        raise ValueError("exact_rational_required")
    from fractions import Fraction
    return _b1_text(Fraction(int(value.p), int(value.q)))


def _b6_complex(value):
    if not isinstance(value, dict):
        raise ValueError("invalid_complex_value")
    return (
        _b1_fraction(value.get("real")),
        _b1_fraction(value.get("imaginary")),
    )


def _b6_cmul(a, b):
    return (
        a[0] * b[0] - a[1] * b[1],
        a[0] * b[1] + a[1] * b[0],
    )


def _b6_ctext(real, imaginary):
    if imaginary == 0:
        return _b1_text(real)
    if real == 0:
        if imaginary == 1:
            return "i"
        if imaginary == -1:
            return "-i"
        return _b1_text(imaginary) + "i"
    sign = "+" if imaginary > 0 else "-"
    mag = abs(imaginary)
    return (
        _b1_text(real) + " " + sign + " " +
        ("i" if mag == 1 else _b1_text(mag) + "i")
    )


def _b6_matrix(raw):
    if (
        not isinstance(raw, list) or not 1 <= len(raw) <= 8
        or any(not isinstance(row, list) or not 1 <= len(row) <= 8 for row in raw)
        or len({len(row) for row in raw}) != 1
    ):
        raise ValueError("matrix_shape_out_of_scope")
    return [[_b1_fraction(v) for v in row] for row in raw]


def _b6_rref(matrix):
    a = [row[:] for row in matrix]
    rows = len(a)
    cols = len(a[0])
    pivots = []
    pivot_row = 0

    for col in range(cols):
        found = next(
            (r for r in range(pivot_row, rows) if a[r][col] != 0),
            None,
        )
        if found is None:
            continue

        a[pivot_row], a[found] = a[found], a[pivot_row]
        pivot = a[pivot_row][col]
        a[pivot_row] = [v / pivot for v in a[pivot_row]]

        for r in range(rows):
            if r == pivot_row:
                continue
            factor = a[r][col]
            if factor:
                a[r] = [
                    a[r][c] - factor * a[pivot_row][c]
                    for c in range(cols)
                ]

        pivots.append(col)
        pivot_row += 1
        if pivot_row == rows:
            break

    return a, pivots


def _b6_det(matrix):
    a = [row[:] for row in matrix]
    n = len(a)
    determinant = 1
    sign = 1

    for col in range(n):
        pivot_row = next(
            (r for r in range(col, n) if a[r][col] != 0),
            None,
        )
        if pivot_row is None:
            return 0

        if pivot_row != col:
            a[col], a[pivot_row] = a[pivot_row], a[col]
            sign *= -1

        pivot = a[col][col]
        determinant *= pivot

        for r in range(col + 1, n):
            factor = a[r][col] / pivot
            for c in range(col + 1, n):
                a[r][c] -= factor * a[col][c]

    return determinant * sign


def _b6_matrix_text(matrix):
    return [[_b1_text(v) for v in row] for row in matrix]


def _verify_batch6(operation, data, result):
    supported = {
        "algebra.polynomial.simplify",
        "algebra.polynomial.evaluate",
        "algebra.polynomial.derivative",
        "calculus.polynomial.integral",
        "calculus.polynomial.definite_integral",
        "linear_algebra.determinant",
        "linear_algebra.inverse",
        "linear_algebra.solve_system",
        "complex.add", "complex.subtract", "complex.multiply",
        "complex.divide", "complex.conjugate", "complex.power_integer",
        "trigonometry.special_angle",
    }
    if operation not in supported:
        return None

    try:
        from fractions import Fraction
        from decimal import Decimal, localcontext

        # POLYNOMIALS AND CALCULUS
        if operation.startswith("algebra.polynomial.") or operation.startswith("calculus.polynomial."):
            import sympy as sp

            original, variable = _b6_poly(data.get("expression"))

            if operation == "algebra.polynomial.simplify":
                candidate = _parse(result.get("exact"))
                residual = sp.expand(original - candidate)
                ok = candidate.is_polynomial(variable) and residual == 0
                return _b6_decision(
                    ok,
                    ("independent_polynomial_parse", "polynomial_identity_check"),
                    {"residual": str(residual), "variable": str(variable)},
                    "polynomial_simplification_mismatch",
                )

            if operation == "algebra.polynomial.evaluate":
                at = _b1_fraction(data.get("at"))
                value = sp.cancel(
                    original.subs(
                        variable,
                        sp.Rational(at.numerator, at.denominator),
                    )
                )
                expected = _b6_sympy_fraction(value)
                exact_ok = result.get("exact") == expected
                decimal_value = Decimal(value.p) / Decimal(value.q)
                decimal_ok = _b1_decimal_matches(
                    result.get("decimal_approximation"), decimal_value
                )
                return _b6_decision(
                    exact_ok and decimal_ok,
                    ("independent_polynomial_substitution",
                     "exact_evaluation_check", "decimal_evaluation_check"),
                    {"expected": expected, "exact_match": exact_ok,
                     "decimal_match": decimal_ok},
                    "polynomial_evaluation_mismatch",
                )

            if operation == "algebra.polynomial.derivative":
                order = data.get("order", 1)
                if type(order) is not int or not 1 <= order <= 5:
                    raise ValueError("derivative_order_out_of_scope")
                candidate = _parse(result.get("exact"))
                expected = sp.diff(original, variable, order)
                residual = sp.expand(expected - candidate)
                degree_ok = result.get("degree") == sp.degree(expected, variable)
                order_ok = result.get("order") == order
                ok = residual == 0 and degree_ok and order_ok
                return _b6_decision(
                    ok,
                    ("independent_symbolic_differentiation",
                     "derivative_residual_check", "degree_and_order_check"),
                    {"residual": str(residual), "degree_match": degree_ok,
                     "order_match": order_ok},
                    "polynomial_derivative_mismatch",
                )

            if operation == "calculus.polynomial.integral":
                text = result.get("exact")
                if not isinstance(text, str):
                    raise ValueError("antiderivative_missing")
                text = re.sub(r"\s*\+\s*C\s*$", "", text).strip()
                candidate = _parse(text)
                residual = sp.expand(sp.diff(candidate, variable) - original)
                constant_ok = result.get("constant_of_integration") is True
                degree_ok = result.get("degree") == sp.degree(candidate, variable)
                ok = residual == 0 and constant_ok and degree_ok
                return _b6_decision(
                    ok,
                    ("independent_antiderivative_differentiation",
                     "integrand_identity_check", "integration_constant_check"),
                    {"residual": str(residual), "constant_match": constant_ok,
                     "degree_match": degree_ok},
                    "polynomial_integral_mismatch",
                )

            if operation == "calculus.polynomial.definite_integral":
                lower = _b1_fraction(data.get("lower"))
                upper = _b1_fraction(data.get("upper"))
                anti = sp.integrate(original, variable)
                expected_value = sp.simplify(
                    anti.subs(variable, sp.Rational(upper.numerator, upper.denominator))
                    - anti.subs(variable, sp.Rational(lower.numerator, lower.denominator))
                )
                expected = _b6_sympy_fraction(expected_value)
                exact_ok = result.get("exact") == expected
                with localcontext() as ctx:
                    ctx.prec = 80
                    decimal_value = Decimal(expected_value.p) / Decimal(expected_value.q)
                decimal_ok = _b1_decimal_matches(
                    result.get("decimal_approximation"), decimal_value
                )
                return _b6_decision(
                    exact_ok and decimal_ok,
                    ("independent_exact_integration",
                     "fundamental_theorem_check", "decimal_result_check"),
                    {"expected": expected, "exact_match": exact_ok,
                     "decimal_match": decimal_ok},
                    "definite_integral_mismatch",
                )

        # MATRICES
        if operation.startswith("linear_algebra."):
            matrix = _b6_matrix(data.get("matrix"))
            rows, cols = len(matrix), len(matrix[0])

            if operation == "linear_algebra.determinant":
                if rows != cols:
                    raise ValueError("square_matrix_required")
                expected = _b1_text(_b6_det(matrix))
                ok = result.get("exact") == expected
                return _b6_decision(
                    ok,
                    ("independent_fraction_elimination", "determinant_check"),
                    {"expected": expected, "match": ok},
                    "determinant_mismatch",
                )

            if operation == "linear_algebra.inverse":
                if rows != cols:
                    raise ValueError("square_matrix_required")
                candidate_raw = result.get("exact")
                if result.get("invertible") is not True:
                    if _b6_det(matrix) == 0 and result.get("invertible") is False:
                        return _b6_decision(
                            True, ("independent_singularity_check",),
                            {"invertible": False}, "inverse_status_mismatch"
                        )
                    raise ValueError("inverse_candidate_missing")

                inverse = _b6_matrix(candidate_raw)
                if len(inverse) != rows or len(inverse[0]) != rows:
                    raise ValueError("inverse_shape_mismatch")

                left_ok = all(
                    sum((matrix[i][k] * inverse[k][j] for k in range(rows)), Fraction(0))
                    == Fraction(int(i == j))
                    for i in range(rows) for j in range(rows)
                )
                right_ok = all(
                    sum((inverse[i][k] * matrix[k][j] for k in range(rows)), Fraction(0))
                    == Fraction(int(i == j))
                    for i in range(rows) for j in range(rows)
                )
                return _b6_decision(
                    left_ok and right_ok,
                    ("independent_left_inverse_identity",
                     "independent_right_inverse_identity"),
                    {"A_times_inverse_is_identity": left_ok,
                     "inverse_times_A_is_identity": right_ok},
                    "inverse_identity_mismatch",
                )

            if operation == "linear_algebra.solve_system":
                vector = data.get("vector")
                if not isinstance(vector, list) or len(vector) != rows or rows != cols:
                    raise ValueError("unique_square_system_required")
                b = [_b1_fraction(v) for v in vector]
                augmented = [matrix[i][:] + [b[i]] for i in range(rows)]
                reduced, pivots = _b6_rref(augmented)
                _, coefficient_pivots = _b6_rref(matrix)
                rank = len(coefficient_pivots)

                inconsistent = any(
                    all(reduced[r][c] == 0 for c in range(cols))
                    and reduced[r][cols] != 0
                    for r in range(rows)
                )
                if inconsistent or rank != cols:
                    raise ValueError("only_unique_consistent_systems_verified")

                solution = [Fraction(0) for _ in range(cols)]
                for r, pivot_col in enumerate(pivots):
                    if pivot_col < cols:
                        solution[pivot_col] = reduced[r][cols]

                expected_solution = [_b1_text(v) for v in solution]
                expected_reduced = _b6_matrix_text(reduced)
                solution_ok = result.get("solution") == expected_solution
                rank_ok = result.get("rank") == rank
                reduced_ok = result.get("reduced_matrix") == expected_reduced
                type_ok = result.get("solution_type") == "unique"
                return _b6_decision(
                    solution_ok and rank_ok and reduced_ok and type_ok,
                    ("independent_gauss_jordan_solution",
                     "rank_check", "reduced_matrix_check",
                     "unique_solution_check"),
                    {"expected_solution": expected_solution,
                     "expected_rank": rank,
                     "expected_reduced_matrix": expected_reduced,
                     "solution_match": solution_ok, "rank_match": rank_ok,
                     "reduced_matrix_match": reduced_ok,
                     "solution_type_match": type_ok},
                    "linear_system_mismatch",
                )

        # COMPLEX ARITHMETIC (modulus deferred)
        if operation.startswith("complex."):
            if operation in {"complex.add", "complex.subtract", "complex.multiply", "complex.divide"}:
                a = _b6_complex(data.get("a"))
                b = _b6_complex(data.get("b"))

                if operation == "complex.add":
                    expected = (a[0] + b[0], a[1] + b[1])
                elif operation == "complex.subtract":
                    expected = (a[0] - b[0], a[1] - b[1])
                elif operation == "complex.multiply":
                    expected = _b6_cmul(a, b)
                else:
                    denominator = b[0] ** 2 + b[1] ** 2
                    if denominator == 0:
                        raise ValueError("complex_division_by_zero")
                    expected = (
                        (a[0] * b[0] + a[1] * b[1]) / denominator,
                        (a[1] * b[0] - a[0] * b[1]) / denominator,
                    )

            elif operation == "complex.conjugate":
                real, imaginary = _b6_complex(data.get("value"))
                expected = (real, -imaginary)

            elif operation == "complex.power_integer":
                base = _b6_complex(data.get("value"))
                exponent = data.get("exponent")
                if type(exponent) is not int or abs(exponent) > 100:
                    raise ValueError("complex_exponent_out_of_scope")
                if exponent < 0:
                    norm = base[0] ** 2 + base[1] ** 2
                    if norm == 0:
                        raise ValueError("negative_power_of_zero")
                    base = (base[0] / norm, -base[1] / norm)
                power = abs(exponent)
                expected = (Fraction(1), Fraction(0))
                while power:
                    if power & 1:
                        expected = _b6_cmul(expected, base)
                    power >>= 1
                    if power:
                        base = _b6_cmul(base, base)
            else:
                return None

            real_text = _b1_text(expected[0])
            imaginary_text = _b1_text(expected[1])
            exact_text = _b6_ctext(*expected)
            real_ok = result.get("real") == real_text
            imaginary_ok = result.get("imaginary") == imaginary_text
            exact_ok = result.get("exact") == exact_text
            return _b6_decision(
                real_ok and imaginary_ok and exact_ok,
                ("independent_complex_arithmetic",
                 "real_component_check", "imaginary_component_check",
                 "canonical_complex_text_check"),
                {"expected_real": real_text,
                 "expected_imaginary": imaginary_text,
                 "expected_exact": exact_text,
                 "real_match": real_ok, "imaginary_match": imaginary_ok,
                 "exact_match": exact_ok},
                "complex_result_mismatch",
            )

        # SPECIAL ANGLES
        if operation == "trigonometry.special_angle":
            function = data.get("function")
            raw_angle = data.get("angle_degrees")
            if function not in {"sin", "cos", "tan"}:
                raise ValueError("unsupported_trigonometric_function")
            if type(raw_angle) is not int or not -360 <= raw_angle <= 360:
                raise ValueError("angle_out_of_scope")

            angle = raw_angle % 360
            if angle <= 90:
                reference = angle
            elif angle <= 180:
                reference = 180 - angle
            elif angle <= 270:
                reference = angle - 180
            else:
                reference = 360 - angle

            values = {
                0: {"sin": "0", "cos": "1", "tan": "0"},
                30: {"sin": "1/2", "cos": "?3/2", "tan": "?3/3"},
                45: {"sin": "?2/2", "cos": "?2/2", "tan": "1"},
                60: {"sin": "?3/2", "cos": "1/2", "tan": "?3"},
                90: {"sin": "1", "cos": "0", "tan": None},
            }
            if reference not in values or values[reference][function] is None:
                raise ValueError("unsupported_or_undefined_special_angle")

            exact = values[reference][function]
            if function == "sin":
                sign = 1 if angle <= 180 else -1
            elif function == "cos":
                sign = 1 if angle <= 90 or angle >= 270 else -1
            else:
                sign = 1 if angle < 90 or 180 < angle < 270 else -1
            if sign < 0 and exact != "0":
                exact = "-" + exact

            angle_ok = result.get("angle_degrees") == angle
            ref_ok = result.get("reference_angle_degrees") == reference
            function_ok = result.get("function") == function
            exact_ok = result.get("exact") == exact
            return _b6_decision(
                angle_ok and ref_ok and function_ok and exact_ok,
                ("independent_reference_angle",
                 "quadrant_sign_check", "special_angle_identity_check"),
                {"expected_angle": angle, "expected_reference": reference,
                 "expected_function": function, "expected_exact": exact,
                 "angle_match": angle_ok, "reference_match": ref_ok,
                 "function_match": function_ok, "exact_match": exact_ok},
                "trigonometric_result_mismatch",
            )

    except Exception as exc:
        return VerificationResult(
            "unknown", "stdlib-math-family/1.0",
            reasons=(type(exc).__name__ + ":batch6_verification_out_of_scope",),
        )

    return None



def _b7_decision(ok, checks, evidence, reason):
    return VerificationResult(
        "pass" if ok else "fail",
        "stdlib-statistics-geometry-inequality/1.1",
        tuple(checks),
        () if ok else (reason,),
        evidence,
    )


def _b7_root_text(value):
    from math import isqrt
    from fractions import Fraction

    nr = isqrt(value.numerator)
    dr = isqrt(value.denominator)
    if nr * nr == value.numerator and dr * dr == value.denominator:
        return _b1_text(Fraction(nr, dr))
    return chr(0x221A) + "(" + _b1_text(value) + ")"


def _b7_numeric_result(result, expected, kind="fraction"):
    from decimal import Decimal, localcontext

    if kind == "fraction":
        exact = _b1_text(expected)
        with localcontext() as ctx:
            ctx.prec = 80
            decimal_value = Decimal(expected.numerator) / Decimal(expected.denominator)
        constant_ok = True

    elif kind == "radical":
        exact = _b7_root_text(expected)
        with localcontext() as ctx:
            ctx.prec = 80
            radicand = Decimal(expected.numerator) / Decimal(expected.denominator)
            decimal_value = radicand.sqrt()
        constant_ok = True

    elif kind == "pi":
        pi = chr(0x03C0)
        exact = (
            "0" if expected == 0
            else pi if expected == 1
            else "-" + pi if expected == -1
            else _b1_text(expected) + pi
        )
        with localcontext() as ctx:
            ctx.prec = 80
            pi_value = Decimal(
                "3.14159265358979323846264338327950288419716939937510"
            )
            decimal_value = (
                Decimal(expected.numerator) / Decimal(expected.denominator)
            ) * pi_value
        constant_ok = result.get("constant") == "pi"

    else:
        raise ValueError("unsupported_geometry_result_type")

    exact_ok = result.get("exact") == exact
    decimal_ok = _b1_decimal_matches(
        result.get("decimal_approximation"), decimal_value
    )

    return exact_ok and decimal_ok and constant_ok, {
        "expected_exact": exact,
        "exact_match": exact_ok,
        "decimal_match": decimal_ok,
        "constant_match": constant_ok,
    }


def _verify_batch7(operation, data, result):
    supported = {
        "statistics.describe",
        "geometry.area",
        "geometry.perimeter",
        "geometry.volume",
        "geometry.surface_area",
        "algebra.inequality.solve",
    }
    if operation not in supported:
        return None

    try:
        from fractions import Fraction

        # ---------------------- STATISTICS ----------------------
        if operation == "statistics.describe":
            raw = data.get("values")
            if not isinstance(raw, list) or not 1 <= len(raw) <= 10000:
                raise ValueError("statistics_input_out_of_scope")

            values = [_b1_fraction(value) for value in raw]
            ordered = sorted(values)
            count = len(values)
            mean = sum(values, Fraction(0)) / count

            if count % 2:
                median = ordered[count // 2]
            else:
                median = (
                    ordered[count // 2 - 1] + ordered[count // 2]
                ) / 2

            frequencies = {}
            for value in values:
                frequencies[value] = frequencies.get(value, 0) + 1

            highest = max(frequencies.values())
            modes = (
                sorted(v for v, f in frequencies.items() if f == highest)
                if highest > 1 else []
            )

            squared_sum = sum(
                ((value - mean) ** 2 for value in values),
                Fraction(0),
            )
            population_variance = squared_sum / count
            sample_variance = (
                squared_sum / (count - 1) if count > 1 else None
            )

            expected = {
                "count": count,
                "sorted_values": [_b1_text(v) for v in ordered],
                "mean": _b1_text(mean),
                "median": _b1_text(median),
                "modes": [_b1_text(v) for v in modes],
                "mode_frequency": highest if modes else 0,
                "minimum": _b1_text(ordered[0]),
                "maximum": _b1_text(ordered[-1]),
                "range": _b1_text(ordered[-1] - ordered[0]),
                "population_variance": _b1_text(population_variance),
                "sample_variance": (
                    _b1_text(sample_variance)
                    if sample_variance is not None else None
                ),
                "population_standard_deviation": _b7_root_text(
                    population_variance
                ),
                "sample_standard_deviation": (
                    _b7_root_text(sample_variance)
                    if sample_variance is not None else None
                ),
            }

            mismatches = [
                key for key, value in expected.items()
                if result.get(key) != value
            ]

            return _b7_decision(
                not mismatches,
                ("independent_sorting_and_frequency",
                 "mean_median_mode_recalculation",
                 "population_variance_recalculation",
                 "sample_variance_recalculation",
                 "standard_deviation_check"),
                {"checked_fields": list(expected),
                 "mismatched_fields": mismatches},
                "statistics_result_mismatch",
            )

        # ---------------------- GEOMETRY ----------------------
        if operation.startswith("geometry."):
            shape = data.get("shape")
            dimensions = data.get("dimensions")

            if not isinstance(shape, str) or not isinstance(dimensions, dict):
                raise ValueError("invalid_geometry_input")

            def dim(name):
                value = _b1_fraction(dimensions[name])
                if value <= 0:
                    raise ValueError("dimension_must_be_positive")
                return value

            if operation in {"geometry.area", "geometry.perimeter"}:
                if shape == "square":
                    side = dim("side")
                    expected = side ** 2 if operation.endswith("area") else 4 * side
                    kind = "fraction"

                elif shape == "rectangle":
                    length, width = dim("length"), dim("width")
                    expected = (
                        length * width if operation.endswith("area")
                        else 2 * (length + width)
                    )
                    kind = "fraction"

                elif shape == "circle":
                    radius = dim("radius")
                    expected = (
                        radius ** 2 if operation.endswith("area")
                        else 2 * radius
                    )
                    kind = "pi"

                elif shape == "triangle":
                    if operation.endswith("area") and set(dimensions) == {"base", "height"}:
                        expected = dim("base") * dim("height") / 2
                        kind = "fraction"
                    else:
                        a, b, c = dim("a"), dim("b"), dim("c")
                        if a + b <= c or a + c <= b or b + c <= a:
                            raise ValueError("invalid_triangle")

                        if operation.endswith("perimeter"):
                            expected, kind = a + b + c, "fraction"
                        else:
                            semi = (a + b + c) / 2
                            expected = (
                                semi * (semi - a) * (semi - b) * (semi - c)
                            )
                            kind = "radical"

                elif shape == "trapezoid" and operation.endswith("area"):
                    expected = (
                        (dim("base1") + dim("base2")) * dim("height") / 2
                    )
                    kind = "fraction"

                elif shape == "parallelogram" and operation.endswith("area"):
                    expected = dim("base") * dim("height")
                    kind = "fraction"

                elif shape == "rhombus" and operation.endswith("area"):
                    expected = (
                        dim("diagonal1") * dim("diagonal2") / 2
                    )
                    kind = "fraction"

                else:
                    raise ValueError("unsupported_geometry_shape")

            elif operation == "geometry.volume":
                if shape == "cube":
                    expected, kind = dim("side") ** 3, "fraction"
                elif shape == "cuboid":
                    expected = dim("length") * dim("width") * dim("height")
                    kind = "fraction"
                elif shape == "cylinder":
                    expected = dim("radius") ** 2 * dim("height")
                    kind = "pi"
                elif shape == "sphere":
                    expected = Fraction(4, 3) * dim("radius") ** 3
                    kind = "pi"
                elif shape == "cone":
                    expected = (
                        Fraction(1, 3) * dim("radius") ** 2 * dim("height")
                    )
                    kind = "pi"
                else:
                    raise ValueError("unsupported_volume_shape")

            else:
                if shape == "cube":
                    expected, kind = 6 * dim("side") ** 2, "fraction"
                elif shape == "cuboid":
                    length, width, height = (
                        dim("length"), dim("width"), dim("height")
                    )
                    expected = 2 * (
                        length * width + length * height + width * height
                    )
                    kind = "fraction"
                elif shape == "sphere":
                    expected, kind = 4 * dim("radius") ** 2, "pi"
                elif shape == "cylinder":
                    radius, height = dim("radius"), dim("height")
                    expected = 2 * radius * (radius + height)
                    kind = "pi"
                else:
                    raise ValueError("unsupported_surface_area_shape")

            ok, evidence = _b7_numeric_result(result, expected, kind)
            return _b7_decision(
                ok,
                ("independent_geometric_formula",
                 "exact_symbolic_result_check",
                 "decimal_approximation_check"),
                evidence,
                "geometry_result_mismatch",
            )

        # ---------------------- QUADRATIC INEQUALITIES ----------------------
        if operation == "algebra.inequality.solve":
            import sympy as sp
            import re

            source = data.get("inequality")
            if (
                not isinstance(source, str)
                or len(source) > 500
                or "/" in source
                or "**" in source
            ):
                raise ValueError("inequality_input_out_of_scope")

            match = re.fullmatch(
                r"\s*(.*?)\s*(<=|>=|!=|=|<|>)\s*(.*?)\s*",
                source,
            )
            if not match:
                raise ValueError("inequality_relation_missing")

            left_text, symbol, right_text = match.groups()
            left, right = _parse(left_text), _parse(right_text)
            symbols = sorted(left.free_symbols | right.free_symbols, key=str)

            if len(symbols) > 1:
                raise ValueError("multiple_variables_out_of_scope")

            variable = symbols[0] if symbols else sp.Symbol("x")
            polynomial = sp.expand(left - right)

            if (
                not polynomial.is_polynomial(variable)
                or sp.degree(polynomial, variable) > 2
            ):
                raise ValueError("only_quadratic_inequalities_supported")

            relation_map = {
                "<": sp.Lt, "<=": sp.Le,
                ">": sp.Gt, ">=": sp.Ge,
                "=": sp.Eq, "!=": sp.Ne,
            }

            expected = sp.solve_univariate_inequality(
                relation_map[symbol](left, right),
                variable,
                relational=False,
            )

            raw_intervals = result.get("intervals")
            raw_points = result.get("points")

            if not isinstance(raw_intervals, list) or not isinstance(raw_points, list):
                raise ValueError("candidate_interval_structure_missing")

            candidate_sets = []
            for item in raw_intervals:
                if not isinstance(item, dict):
                    raise ValueError("invalid_interval_entry")

                lower = (
                    -sp.oo if item.get("lower") is None
                    else _parse(str(item["lower"]))
                )
                upper = (
                    sp.oo if item.get("upper") is None
                    else _parse(str(item["upper"]))
                )

                if lower == -sp.oo or upper == sp.oo:
                    left_open = True if lower == -sp.oo else item.get("lower_inclusive") is not True
                    right_open = True if upper == sp.oo else item.get("upper_inclusive") is not True
                else:
                    left_open = item.get("lower_inclusive") is not True
                    right_open = item.get("upper_inclusive") is not True

                candidate_sets.append(
                    sp.Interval(
                        lower, upper,
                        left_open=left_open,
                        right_open=right_open,
                    )
                )

            if raw_points:
                candidate_sets.append(
                    sp.FiniteSet(*[_parse(str(point)) for point in raw_points])
                )

            candidate = sp.Union(*candidate_sets) if candidate_sets else sp.EmptySet
            matches = expected == candidate

            return _b7_decision(
                matches,
                ("independent_univariate_inequality_solve",
                 "real_solution_set_comparison",
                 "interval_endpoint_inclusivity_check"),
                {"expected_set": str(expected), "candidate_set": str(candidate)},
                "inequality_solution_set_mismatch",
            )

    except Exception as exc:
        return VerificationResult(
            "unknown",
            "stdlib-statistics-geometry-inequality/1.1",
            reasons=(type(exc).__name__ + ":batch7_verification_out_of_scope",),
        )

    return None



def _b8_decision(ok, checks, evidence, reason):
    return VerificationResult(
        "pass" if ok else "fail",
        "stdlib-discrete-graph-geometry/1.0",
        tuple(checks),
        () if ok else (reason,),
        evidence,
    )


def _b8_int(value):
    if isinstance(value, bool):
        raise ValueError("boolean_is_not_integer")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"[+-]?\d+", value.strip()):
        return int(value.strip())
    raise ValueError("invalid_integer")


def _b8_factors(n):
    factors = []
    remaining = n
    divisor = 2
    while divisor * divisor <= remaining:
        exponent = 0
        while remaining % divisor == 0:
            remaining //= divisor
            exponent += 1
        if exponent:
            factors.append((divisor, exponent))
        divisor = 3 if divisor == 2 else divisor + 2
    if remaining > 1:
        factors.append((remaining, 1))
    return factors


def _b8_dsu(nodes):
    parent = {node: node for node in nodes}
    rank = {node: 0 for node in nodes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        a, b = find(a), find(b)
        if a == b:
            return False
        if rank[a] < rank[b]:
            a, b = b, a
        parent[b] = a
        if rank[a] == rank[b]:
            rank[a] += 1
        return True

    return find, union


def _b8_graph(data, allow_unweighted=False):
    nodes, edges = data.get("nodes"), data.get("edges")
    if (
        not isinstance(nodes, list) or not nodes
        or len(nodes) > 60
        or any(not isinstance(n, str) or not n or len(n) > 40 for n in nodes)
        or len(set(nodes)) != len(nodes)
        or not isinstance(edges, list) or len(edges) > 240
    ):
        raise ValueError("graph_input_out_of_scope")

    parsed = []
    for edge in edges:
        if not isinstance(edge, list) or len(edge) not in (2, 3):
            raise ValueError("invalid_graph_edge")
        u, v = edge[0], edge[1]
        if u not in nodes or v not in nodes:
            raise ValueError("unknown_graph_node")
        if len(edge) == 2 and allow_unweighted:
            weight = Fraction(1)
        elif len(edge) == 3:
            weight = _b1_fraction(str(edge[2]))
        else:
            raise ValueError("edge_weight_required")
        if weight < 0:
            raise ValueError("negative_edge_weight")
        parsed.append((u, v, weight))
    return nodes, parsed


def _b8_decimal_matches_text(actual, expected, tolerance="1e-9"):
    from decimal import Decimal, InvalidOperation
    try:
        value = Decimal(str(actual))
        if not value.is_finite():
            return False
        limit = Decimal(tolerance) * max(Decimal(1), abs(expected))
        return abs(value - expected) <= limit
    except (InvalidOperation, ValueError):
        return False


def _b8_polygon_vertices(raw):
    from decimal import Decimal
    if not isinstance(raw, list) or not 3 <= len(raw) <= 2000:
        raise ValueError("polygon_vertices_out_of_scope")
    vertices = []
    for point in raw:
        if not isinstance(point, list) or len(point) != 2:
            raise ValueError("invalid_polygon_point")
        x, y = Decimal(str(point[0])), Decimal(str(point[1]))
        if not x.is_finite() or not y.is_finite():
            raise ValueError("non_finite_polygon_coordinate")
        vertices.append((x, y))
    return vertices


def _b8_point_location(vertices, point):
    from decimal import Decimal
    px, py = Decimal(str(point[0])), Decimal(str(point[1]))
    winding = 0
    for i, a in enumerate(vertices):
        b = vertices[(i + 1) % len(vertices)]
        cross = (b[0]-a[0])*(py-a[1]) - (px-a[0])*(b[1]-a[1])
        if (
            cross == 0
            and min(a[0], b[0]) <= px <= max(a[0], b[0])
            and min(a[1], b[1]) <= py <= max(a[1], b[1])
        ):
            return "boundary"
        if a[1] <= py < b[1] and cross > 0:
            winding += 1
        elif b[1] <= py < a[1] and cross < 0:
            winding -= 1
    return "inside" if winding != 0 else "outside"


def _verify_batch8(operation, data, result):
    supported = {
        "number_theory.modular_power",
        "number_theory.modular_inverse",
        "number_theory.chinese_remainder",
        "number_theory.chinese_remainder_general",
        "number_theory.divisors",
        "number_theory.euler_totient",
        "number_theory.mobius",
        "number_theory.miller_rabin_64",
        "combinatorics.integer_partitions",
        "graph.dijkstra",
        "graph.minimum_spanning_tree",
        "graph.topological_sort",
        "graph.strongly_connected_components",
        "graph.maximum_flow",
        "discrete.shortest_path",
        "geometry.polygon_area",
        "geometry.point_in_polygon",
        "geometry.triangle_classify",
    }
    if operation not in supported:
        return None

    try:
        from fractions import Fraction
        from decimal import Decimal, localcontext
        from math import gcd, isqrt, sqrt

        # ---------------- NUMBER THEORY ----------------
        if operation == "number_theory.modular_power":
            base = _b8_int(data["base"])
            exponent = _b8_int(data["exponent"])
            modulus = _b8_int(data["modulus"])
            if not 0 <= exponent <= 10**7 or modulus < 1:
                raise ValueError("modular_power_domain_out_of_scope")
            expected = pow(base, exponent, modulus)
            actual = _b8_int(result.get("value"))
            ok = actual == expected
            return _b8_decision(
                ok,
                ("independent_builtin_modular_exponentiation",
                 "exact_residue_check"),
                {"expected": str(expected), "actual": str(actual)},
                "modular_power_mismatch",
            )

        if operation == "number_theory.modular_inverse":
            value = _b8_int(data["value"])
            modulus = _b8_int(data["modulus"])
            if modulus < 2 or gcd(value, modulus) != 1:
                raise ValueError("modular_inverse_domain_out_of_scope")
            inverse = _b8_int(result.get("inverse"))
            ok = (
                0 <= inverse < modulus
                and (value * inverse) % modulus == 1
            )
            return _b8_decision(
                ok,
                ("independent_gcd_condition",
                 "modular_inverse_residue_identity",
                 "canonical_range_check"),
                {"inverse": inverse, "modulus": modulus,
                 "residue": (value * inverse) % modulus},
                "modular_inverse_mismatch",
            )

        if operation == "number_theory.chinese_remainder":
            residues = data.get("remainders")
            moduli = data.get("moduli")
            if (
                not isinstance(residues, list)
                or not isinstance(moduli, list)
                or len(residues) != len(moduli)
                or not 2 <= len(residues) <= 8
            ):
                raise ValueError("crt_input_out_of_scope")

            a = [_b8_int(v) for v in residues]
            m = [_b8_int(v) for v in moduli]
            if any(v < 2 for v in m):
                raise ValueError("crt_modulus_out_of_range")
            if any(gcd(m[i], m[j]) != 1 for i in range(len(m)) for j in range(i)):
                raise ValueError("pairwise_coprime_moduli_required")

            product = 1
            for modulus in m:
                product *= modulus

            x = sum(
                residue * (product // modulus)
                * pow(product // modulus, -1, modulus)
                for residue, modulus in zip(a, m)
            ) % product

            reported = _b8_int(result.get("least_nonnegative_solution"))
            combined = _b8_int(result.get("combined_modulus"))
            residues_out = result.get("verified_residues")
            expected_residues = [str(x % modulus) for modulus in m]
            ok = (
                reported == x
                and combined == product
                and residues_out == expected_residues
                and all((reported - residue) % modulus == 0
                        for residue, modulus in zip(a, m))
            )
            return _b8_decision(
                ok,
                ("independent_crt_construction",
                 "combined_modulus_check",
                 "all_congruence_residue_checks"),
                {"expected_solution": x, "expected_modulus": product,
                 "expected_residues": expected_residues},
                "chinese_remainder_mismatch",
            )

        if operation == "number_theory.chinese_remainder_general":
            residues = data.get("remainders")
            moduli = data.get("moduli")
            if (
                not isinstance(residues, list)
                or not isinstance(moduli, list)
                or len(residues) != len(moduli)
                or not 1 <= len(residues) <= 16
            ):
                raise ValueError("general_crt_input_out_of_scope")

            x, modulus = 0, 1
            conflict = None
            conflict_gcd = None
            for i, (raw_a, raw_n) in enumerate(zip(residues, moduli)):
                a, n = _b8_int(raw_a), _b8_int(raw_n)
                if n < 1:
                    raise ValueError("invalid_crt_modulus")
                g = gcd(modulus, n)
                difference = a - x
                if difference % g:
                    conflict, conflict_gcd = i, g
                    break
                reduced = n // g
                multiplier = (
                    0 if reduced == 1
                    else ((difference // g)
                          * pow(modulus // g, -1, reduced)) % reduced
                )
                x = (x + modulus * multiplier) % (modulus * reduced)
                modulus *= reduced

            if conflict is not None:
                ok = (
                    result.get("consistent") is False
                    and result.get("solution") is None
                    and result.get("combined_modulus") is None
                    and result.get("conflict_index") == conflict
                    and result.get("gcd_previous_modulus_current") == conflict_gcd
                )
                return _b8_decision(
                    ok,
                    ("independent_generalized_crt_compatibility",
                     "gcd_conflict_check"),
                    {"conflict_index": conflict, "gcd": conflict_gcd},
                    "generalized_crt_consistency_mismatch",
                )

            reported = _b8_int(result.get("solution"))
            reported_modulus = _b8_int(result.get("combined_modulus"))
            steps = result.get("steps")
            steps_ok = isinstance(steps, list) and len(steps) == len(residues)
            residues_ok = all(
                (reported - _b8_int(a)) % _b8_int(n) == 0
                for a, n in zip(residues, moduli)
            )
            ok = (
                result.get("consistent") is True
                and reported == x
                and reported_modulus == modulus
                and 0 <= reported < reported_modulus
                and residues_ok
                and steps_ok
            )
            return _b8_decision(
                ok,
                ("independent_generalized_crt_merge",
                 "combined_modulus_check",
                 "congruence_system_check",
                 "step_count_check"),
                {"expected_solution": x, "expected_modulus": modulus,
                 "residues_match": residues_ok, "steps_match": steps_ok},
                "generalized_crt_solution_mismatch",
            )

        if operation == "number_theory.divisors":
            n = _b8_int(data["value"])
            if not 1 <= n <= 10**12:
                raise ValueError("divisor_input_out_of_scope")
            small, large = [], []
            for d in range(1, isqrt(n) + 1):
                if n % d == 0:
                    small.append(d)
                    if d*d != n:
                        large.append(n // d)
            expected = small + list(reversed(large))
            actual = result.get("divisors")
            expected_text = [str(v) for v in expected]
            ok = (
                actual == expected_text
                and result.get("count") == len(expected)
                and len(expected) <= 20000
            )
            return _b8_decision(
                ok,
                ("independent_divisor_enumeration",
                 "sorted_divisor_list_check",
                 "divisor_count_check"),
                {"expected_count": len(expected),
                 "expected_divisors": expected_text},
                "divisor_list_mismatch",
            )

        if operation in {"number_theory.euler_totient", "number_theory.mobius"}:
            n = _b8_int(data["n"])
            if not 1 <= n <= 10**12:
                raise ValueError("arithmetic_function_input_out_of_scope")
            factors = _b8_factors(n)
            expected_factors = [
                {"prime": p, "exponent": e} for p, e in factors
            ]
            reported_factors = result.get("prime_factorization")
            factor_ok = reported_factors == expected_factors

            if operation == "number_theory.euler_totient":
                phi = n
                for p, _ in factors:
                    phi = phi // p * (p - 1)
                value_ok = result.get("phi") == phi
                ok = (
                    result.get("n") == n
                    and factor_ok and value_ok
                )
                expected_value = phi
            else:
                square_free = all(e == 1 for _, e in factors)
                mu = 0 if not square_free else (-1) ** len(factors)
                value_ok = result.get("mobius") == mu
                ok = result.get("n") == n and factor_ok and value_ok
                expected_value = mu

            return _b8_decision(
                ok,
                ("independent_trial_factorization",
                 "prime_factorization_check",
                 "arithmetic_function_identity_check"),
                {"expected_value": expected_value,
                 "expected_factors": expected_factors,
                 "factorization_match": factor_ok,
                 "value_match": value_ok},
                "arithmetic_number_theory_mismatch",
            )

        if operation == "number_theory.miller_rabin_64":
            n = _b8_int(data["n"])
            if not 0 <= n <= 2**64 - 1:
                raise ValueError("miller_rabin_domain_out_of_scope")
            import sympy as sp
            expected = bool(sp.isprime(n))
            ok = (
                result.get("n") == n
                and type(result.get("is_prime")) is bool
                and result.get("is_prime") is expected
                and result.get("deterministic_for_domain") is True
            )
            return _b8_decision(
                ok,
                ("independent_sympy_primality_cross_check",
                 "64_bit_domain_check",
                 "deterministic_domain_flag_check"),
                {"expected_is_prime": expected, "input": n},
                "miller_rabin_result_mismatch",
            )

        # ---------------- INTEGER PARTITIONS ----------------
        if operation == "combinatorics.integer_partitions":
            n = _b8_int(data["n"])
            if not 0 <= n <= 500:
                raise ValueError("partition_input_out_of_scope")

            # Euler's generalized pentagonal recurrence.
            p = [0] * (n + 1)
            p[0] = 1
            for value in range(1, n + 1):
                total = 0
                k = 1
                while True:
                    g1 = k * (3*k - 1) // 2
                    g2 = k * (3*k + 1) // 2
                    if g1 > value:
                        break
                    sign = 1 if k % 2 else -1
                    total += sign * p[value - g1]
                    if g2 <= value:
                        total += sign * p[value - g2]
                    k += 1
                p[value] = total

            ok = (
                result.get("n") == n
                and result.get("partition_count") == str(p[n])
            )
            return _b8_decision(
                ok,
                ("independent_euler_pentagonal_recurrence",
                 "partition_count_check"),
                {"n": n, "expected_partition_count": str(p[n])},
                "integer_partition_count_mismatch",
            )

        # ---------------- GRAPH ALGORITHMS ----------------
        if operation in {
            "graph.dijkstra", "graph.minimum_spanning_tree",
            "graph.topological_sort", "graph.strongly_connected_components",
            "graph.maximum_flow",
        }:
            nodes, edges = _b8_graph(data)
            node_set = set(nodes)

            if operation == "graph.dijkstra":
                start, goal = data.get("start"), data.get("goal")
                if start not in node_set or goal not in node_set:
                    raise ValueError("invalid_dijkstra_terminals")

                distance = {node: None for node in nodes}
                distance[start] = Decimal(0)
                for _ in range(len(nodes) - 1):
                    changed = False
                    for u, v, weight in edges:
                        w = Decimal(weight.numerator) / Decimal(weight.denominator)
                        if distance[u] is not None:
                            candidate = distance[u] + w
                            if distance[v] is None or candidate < distance[v]:
                                distance[v] = candidate
                                changed = True
                    if not changed:
                        break

                path = result.get("path")
                reported = result.get("distance")
                if distance[goal] is None:
                    ok = path is None and reported is None
                    return _b8_decision(
                        ok,
                        ("independent_bellman_ford_unreachability",
                         "unreachable_result_check"),
                        {"goal_reachable": False},
                        "dijkstra_unreachable_result_mismatch",
                    )

                path_ok = (
                    isinstance(path, list) and len(path) >= 1
                    and path[0] == start and path[-1] == goal
                    and all(node in node_set for node in path)
                )
                path_cost = Decimal(0)
                if path_ok:
                    for u, v in zip(path, path[1:]):
                        candidates = [
                            Decimal(w.numerator) / Decimal(w.denominator)
                            for a, b, w in edges if a == u and b == v
                        ]
                        if not candidates:
                            path_ok = False
                            break
                        path_cost += min(candidates)

                shortest = distance[goal]
                cost_ok = path_ok and abs(path_cost - shortest) <= Decimal("1e-9") * max(Decimal(1), abs(shortest))
                reported_ok = _b8_decimal_matches_text(reported, shortest)
                return _b8_decision(
                    path_ok and cost_ok and reported_ok,
                    ("independent_bellman_ford_shortest_distance",
                     "path_edge_validity_check",
                     "path_cost_and_optimality_check"),
                    {"expected_distance": str(shortest),
                     "path_cost": str(path_cost),
                     "path_valid": path_ok,
                     "optimal_cost_match": cost_ok,
                     "reported_distance_match": reported_ok},
                    "dijkstra_path_mismatch",
                )

            if operation == "graph.minimum_spanning_tree":
                chosen_raw = result.get("edges")
                if not isinstance(chosen_raw, list):
                    raise ValueError("mst_edges_missing")
                find, union = _b8_dsu(nodes)
                chosen = []
                total = Decimal(0)

                for edge in chosen_raw:
                    if not isinstance(edge, list) or len(edge) != 3:
                        raise ValueError("invalid_mst_edge")
                    u, v = edge[0], edge[1]
                    w = Decimal(str(edge[2]))
                    matching = [
                        weight for a, b, weight in edges
                        if (a == u and b == v) or (a == v and b == u)
                    ]
                    if u not in node_set or v not in node_set or not matching:
                        raise ValueError("mst_edge_not_in_input")
                    if not any(
                        abs(Decimal(m.numerator) / Decimal(m.denominator) - w)
                        <= Decimal("1e-9") * max(Decimal(1), abs(w))
                        for m in matching
                    ):
                        raise ValueError("mst_edge_weight_mismatch")
                    if not union(u, v):
                        raise ValueError("mst_contains_cycle")
                    chosen.append((u, v, w))
                    total += w

                components = len({find(n) for n in nodes})
                connected = components == 1
                component_match = result.get("components") == components
                connected_match = result.get("connected") is connected
                edge_count_match = len(chosen) == len(nodes) - components
                total_match = _b8_decimal_matches_text(result.get("total_weight"), total)

                # Cycle property: no omitted edge may be lighter than
                # the heaviest edge on its selected-tree path.
                adjacency = {n: [] for n in nodes}
                for u, v, w in chosen:
                    adjacency[u].append((v, w))
                    adjacency[v].append((u, w))

                optimal = True
                for u, v, original_weight in edges:
                    if find(u) != find(v):
                        continue
                    stack = [(u, None, None)]
                    path_max = None
                    visited = {u}
                    while stack:
                        current, parent, maximum = stack.pop()
                        if current == v:
                            path_max = maximum
                            break
                        for nxt, weight in adjacency[current]:
                            if nxt != parent and nxt not in visited:
                                visited.add(nxt)
                                next_max = weight if maximum is None else max(maximum, weight)
                                stack.append((nxt, current, next_max))
                    if path_max is not None:
                        w = Decimal(original_weight.numerator) / Decimal(original_weight.denominator)
                        if path_max > w + Decimal("1e-9") * max(Decimal(1), abs(w)):
                            optimal = False
                            break

                ok = all((
                    component_match, connected_match, edge_count_match,
                    total_match, optimal
                ))
                return _b8_decision(
                    ok,
                    ("selected_edge_membership_check",
                     "acyclic_forest_check",
                     "component_and_edge_count_invariant",
                     "total_weight_check",
                     "minimum_spanning_forest_cycle_property"),
                    {"components": components, "selected_edges": len(chosen),
                     "total_weight": str(total), "optimality_check": optimal},
                    "minimum_spanning_tree_mismatch",
                )

            if operation == "graph.topological_sort":
                outgoing = {n: [] for n in nodes}
                indegree = {n: 0 for n in nodes}
                for u, v, _ in edges:
                    outgoing[u].append(v)
                    indegree[v] += 1
                queue = [n for n in nodes if indegree[n] == 0]
                processed = []
                while queue:
                    u = queue.pop(0)
                    processed.append(u)
                    for v in outgoing[u]:
                        indegree[v] -= 1
                        if indegree[v] == 0:
                            queue.append(v)
                acyclic = len(processed) == len(nodes)

                if not acyclic:
                    ok = (
                        result.get("acyclic") is False
                        and result.get("topological_order") is None
                    )
                    return _b8_decision(
                        ok,
                        ("independent_kahn_cycle_detection",
                         "cyclic_graph_result_check"),
                        {"cycle_detected": True},
                        "topological_cycle_status_mismatch",
                    )

                order = result.get("topological_order")
                valid = (
                    isinstance(order, list)
                    and len(order) == len(nodes)
                    and set(order) == node_set
                )
                positions = {node: i for i, node in enumerate(order)} if valid else {}
                if valid:
                    valid = all(positions[u] < positions[v] for u, v, _ in edges)
                ok = result.get("acyclic") is True and valid
                return _b8_decision(
                    ok,
                    ("independent_acyclicity_check",
                     "topological_permutation_check",
                     "all_directed_edges_ordered_check"),
                    {"acyclic": acyclic, "order_valid": valid},
                    "topological_order_mismatch",
                )

            if operation == "graph.strongly_connected_components":
                adjacency = {n: [] for n in nodes}
                for u, v, _ in edges:
                    adjacency[u].append(v)

                reach = {}
                for origin in nodes:
                    seen = {origin}
                    stack = [origin]
                    while stack:
                        current = stack.pop()
                        for nxt in adjacency[current]:
                            if nxt not in seen:
                                seen.add(nxt)
                                stack.append(nxt)
                    reach[origin] = seen

                components = result.get("components")
                if not isinstance(components, list):
                    raise ValueError("scc_components_missing")
                flattened = [node for comp in components if isinstance(comp, list) for node in comp]
                partition_ok = (
                    len(flattened) == len(nodes)
                    and set(flattened) == node_set
                    and len(flattened) == len(set(flattened))
                    and all(isinstance(comp, list) and comp for comp in components)
                )
                strong = True
                maximal = True
                if partition_ok:
                    for comp in components:
                        for u in comp:
                            for v in comp:
                                if v not in reach[u]:
                                    strong = False
                    for i, a in enumerate(components):
                        for b in components[i+1:]:
                            if any(
                                v in reach[u] and u in reach[v]
                                for u in a for v in b
                            ):
                                maximal = False

                count_ok = result.get("component_count") == len(components)
                ok = partition_ok and strong and maximal and count_ok
                return _b8_decision(
                    ok,
                    ("independent_reachability_closure",
                     "component_partition_check",
                     "mutual_reachability_check",
                     "component_maximality_check"),
                    {"partition_valid": partition_ok,
                     "strong_connectivity": strong,
                     "maximality": maximal,
                     "component_count": len(components)},
                    "strongly_connected_components_mismatch",
                )

            if operation == "graph.maximum_flow":
                source, sink = data.get("source"), data.get("sink")
                if source not in node_set or sink not in node_set or source == sink:
                    raise ValueError("invalid_flow_terminals")
                side_raw = result.get("min_cut_source_side")
                if not isinstance(side_raw, list):
                    raise ValueError("min_cut_source_side_missing")
                side = set(side_raw)
                if not side <= node_set or source not in side or sink in side:
                    raise ValueError("invalid_min_cut_partition")

                expected_cut = []
                cut_capacity = 0
                for u, v, weight in edges:
                    if u in side and v not in side:
                        capacity = weight
                        if capacity.denominator != 1:
                            raise ValueError("non_integer_flow_capacity")
                        capacity_int = capacity.numerator
                        cut_capacity += capacity_int
                        expected_cut.append((u, v, capacity_int))

                actual_cut = result.get("min_cut_edges")
                if not isinstance(actual_cut, list):
                    raise ValueError("min_cut_edges_missing")
                actual_tuples = []
                for item in actual_cut:
                    if not isinstance(item, dict):
                        raise ValueError("invalid_cut_edge")
                    actual_tuples.append((
                        item.get("from"), item.get("to"),
                        _b8_int(item.get("capacity"))
                    ))

                max_flow = _b8_int(result.get("max_flow"))
                cut_match = sorted(actual_tuples) == sorted(expected_cut)
                value_match = max_flow == cut_capacity
                ok = (
                    result.get("method") == "dinic_maximum_flow"
                    and result.get("capacity_semantics") == "directed_nonnegative_integer"
                    and cut_match and value_match
                )
                return _b8_decision(
                    ok,
                    ("source_sink_cut_partition_check",
                     "independent_cut_edge_reconstruction",
                     "cut_capacity_sum_check",
                     "max_flow_min_cut_theorem"),
                    {"max_flow": max_flow, "cut_capacity": cut_capacity,
                     "cut_edges_match": cut_match, "capacity_identity": value_match},
                    "maximum_flow_min_cut_mismatch",
                )

        # ---------------- UNDIRECTED SHORTEST PATH ----------------
        if operation == "discrete.shortest_path":
            nodes, edges = _b8_graph(data, allow_unweighted=True)
            start, goal = data.get("start"), data.get("goal")
            if start not in nodes or goal not in nodes:
                raise ValueError("invalid_shortest_path_terminals")

            adjacency = {n: [] for n in nodes}
            for u, v, weight in edges:
                adjacency[u].append((v, weight))
                adjacency[v].append((u, weight))

            distances = {n: None for n in nodes}
            distances[start] = Fraction(0)
            pending = set(nodes)
            while pending:
                reachable = [n for n in pending if distances[n] is not None]
                if not reachable:
                    break
                current = min(reachable, key=lambda n: distances[n])
                pending.remove(current)
                for neighbor, weight in adjacency[current]:
                    candidate = distances[current] + weight
                    if distances[neighbor] is None or candidate < distances[neighbor]:
                        distances[neighbor] = candidate

            path = result.get("path")
            if distances[goal] is None:
                ok = path is None and result.get("distance") is None
                return _b8_decision(
                    ok,
                    ("independent_undirected_shortest_path",
                     "unreachable_result_check"),
                    {"reachable": False},
                    "discrete_shortest_path_mismatch",
                )

            path_ok = (
                isinstance(path, list) and path
                and path[0] == start and path[-1] == goal
                and all(node in nodes for node in path)
            )
            path_cost = Fraction(0)
            if path_ok:
                for u, v in zip(path, path[1:]):
                    options = [
                        w for a, b, w in edges
                        if (a == u and b == v) or (a == v and b == u)
                    ]
                    if not options:
                        path_ok = False
                        break
                    path_cost += min(options)

            exact_distance = _b1_text(distances[goal])
            reported_distance = result.get("distance")
            try:
                reported = Fraction(str(reported_distance))
                reported_ok = reported == distances[goal]
            except Exception:
                reported_ok = False

            ok = path_ok and path_cost == distances[goal] and reported_ok
            return _b8_decision(
                ok,
                ("independent_exact_fraction_shortest_path",
                 "path_edge_and_cost_check",
                 "optimal_distance_check"),
                {"expected_distance": exact_distance,
                 "path_cost": _b1_text(path_cost),
                 "reported_distance": reported_distance},
                "discrete_shortest_path_mismatch",
            )

        # ---------------- POLYGON GEOMETRY ----------------
        if operation in {"geometry.polygon_area", "geometry.point_in_polygon"}:
            vertices = _b8_polygon_vertices(data.get("vertices"))
            n = len(vertices)
            twice_area = sum(
                vertices[i][0] * vertices[(i+1) % n][1]
                - vertices[(i+1) % n][0] * vertices[i][1]
                for i in range(n)
            )
            signed_area = twice_area / Decimal(2)
            area = abs(signed_area)

            if operation == "geometry.polygon_area":
                reported_signed = Decimal(str(result.get("signed_area_exact")))
                reported_area = Decimal(str(result.get("area_exact")))
                orientation = (
                    "counterclockwise" if signed_area > 0
                    else "clockwise" if signed_area < 0
                    else "degenerate"
                )
                ok = (
                    reported_signed == signed_area
                    and reported_area == area
                    and result.get("orientation") == orientation
                    and result.get("vertex_count") == n
                )
                return _b8_decision(
                    ok,
                    ("independent_shoelace_formula",
                     "signed_area_check", "absolute_area_check",
                     "orientation_check"),
                    {"expected_signed_area": str(signed_area),
                     "expected_area": str(area),
                     "expected_orientation": orientation},
                    "polygon_area_mismatch",
                )

            point = data.get("point")
            if not isinstance(point, list) or len(point) != 2:
                raise ValueError("invalid_test_point")
            location = _b8_point_location(vertices, point)
            inside = location in {"inside", "boundary"}
            ok = (
                result.get("location") == location
                and result.get("inside_or_boundary") is inside
            )
            return _b8_decision(
                ok,
                ("independent_winding_number_point_location",
                 "boundary_inclusion_check"),
                {"expected_location": location,
                 "expected_inside_or_boundary": inside},
                "point_in_polygon_mismatch",
            )

        # ---------------- TRIANGLE CLASSIFICATION ----------------
        if operation == "geometry.triangle_classify":
            from decimal import Decimal, localcontext
            raw = data.get("sides")
            if not isinstance(raw, list) or len(raw) != 3:
                raise ValueError("triangle_side_count_invalid")
            sides = sorted(Decimal(str(v)) for v in raw)
            if any(not v.is_finite() or v <= 0 for v in sides):
                raise ValueError("invalid_triangle_sides")
            a, b, c = sides
            if a + b <= c:
                raise ValueError("invalid_triangle_inequality")

            if a == c:
                side_type = "equilateral"
            elif a == b or b == c:
                side_type = "isosceles"
            else:
                side_type = "scalene"

            with localcontext() as ctx:
                ctx.prec = 80
                lhs = a*a + b*b
                rhs = c*c
                tolerance = Decimal("1e-60") * max(Decimal(1), rhs)
                if abs(lhs-rhs) <= tolerance:
                    angle_type = "right"
                elif lhs > rhs:
                    angle_type = "acute"
                else:
                    angle_type = "obtuse"

                perimeter = a+b+c
                semiperimeter = perimeter/2
                area = (
                    semiperimeter * (semiperimeter-a)
                    * (semiperimeter-b) * (semiperimeter-c)
                ).sqrt()

            sides_match = (
                isinstance(result.get("sorted_sides"), list)
                and len(result["sorted_sides"]) == 3
                and all(
                    Decimal(str(x)) == y
                    for x, y in zip(result["sorted_sides"], sides)
                )
            )
            perimeter_match = _b8_decimal_matches_text(
                result.get("perimeter"), perimeter
            )
            area_match = _b8_decimal_matches_text(
                result.get("area_approx"), area
            )
            ok = (
                result.get("side_classification") == side_type
                and result.get("angle_classification") == angle_type
                and sides_match and perimeter_match and area_match
            )
            return _b8_decision(
                ok,
                ("independent_triangle_inequality",
                 "side_classification_check",
                 "pythagorean_angle_classification",
                 "perimeter_check",
                 "heron_area_check"),
                {"expected_side_classification": side_type,
                 "expected_angle_classification": angle_type,
                 "expected_perimeter": str(perimeter),
                 "expected_area": str(area),
                 "sorted_sides_match": sides_match,
                 "perimeter_match": perimeter_match,
                 "area_match": area_match},
                "triangle_classification_mismatch",
            )

    except Exception as exc:
        return VerificationResult(
            "unknown",
            "stdlib-discrete-graph-geometry/1.0",
            reasons=(type(exc).__name__ + ":batch8_verification_out_of_scope",),
        )

    return None




def _verify_batch9(operation, data, result):
    supported = {
        "symbolic.apart",
        "linear_algebra.characteristic_polynomial",
        "linear_algebra.diagonalize",
        "linear_algebra.eigenvalues",
        "linear_algebra.eigenvectors",
        "linear_algebra.nullspace",
        "linear_algebra.rank",
        "linear_algebra.rref",
        "linear_algebra.trace",
        "multivariable.curl",
        "multivariable.divergence",
        "multivariable.double_integral",
        "multivariable.gradient",
        "multivariable.hessian",
        "multivariable.jacobian",
        "multivariable.laplacian",
        "school.evaluate_function",
        "school.function_domain",
        "school.function_range",
        "school.solve_inequality",
        "school.solve_system",
        "probability.distribution_summary",
        "optimization.maximize_interval",
        "optimization.minimize_interval",
        "optimization.stationary_points",
    }
    if operation not in supported:
        return None

    verifier_id = "sympy-invariant-recomputation/1.1"

    def decision(ok, checks, evidence, reason):
        return VerificationResult(
            "pass" if ok else "fail",
            verifier_id,
            tuple(checks),
            () if ok else (reason,),
            {
                "verification_scope": (
                    "Exact symbolic invariant recomputation. "
                    "This is not an independent CAS implementation."
                ),
                **evidence,
            },
        )

    try:
        import sympy as sp
        from sympy.calculus.util import continuous_domain, function_range
        from .advanced_math import (
            parse_expr_safe,
            _symbols_from_list,
            _var,
            _parse_relation,
        )

        def parse(value):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("invalid_symbolic_text")
            return parse_expr_safe(value)

        def equivalent(actual, expected):
            try:
                candidate = parse(actual)
                return sp.simplify(candidate - expected) == 0
            except Exception:
                return False

        def set_equivalent(actual, expected):
            if not isinstance(actual, str):
                return False
            actual_text = actual.strip()
            if actual_text in {str(expected), sp.sstr(expected)}:
                return True
            try:
                candidate = parse(actual_text)
                if not isinstance(candidate, sp.Set):
                    return False
                if candidate == expected:
                    return True
                return (
                    sp.Complement(candidate, expected) == sp.S.EmptySet
                    and sp.Complement(expected, candidate) == sp.S.EmptySet
                )
            except Exception:
                return False

        def matrix_from(raw):
            if (
                not isinstance(raw, list)
                or not raw
                or any(not isinstance(row, list) or not row for row in raw)
                or len({len(row) for row in raw}) != 1
            ):
                raise ValueError("invalid_matrix_shape")
            return sp.Matrix([
                [parse(str(value)) for value in row]
                for row in raw
            ])

        def matrix_result(raw):
            return matrix_from(raw)

        def matrix_equal(left, right):
            if left.shape != right.shape:
                return False
            return all(
                sp.simplify(left[i, j] - right[i, j]) == 0
                for i in range(left.rows)
                for j in range(left.cols)
            )

        # SYMBOLIC PARTIAL FRACTIONS
        if operation == "symbolic.apart":
            original = parse(data.get("expression"))
            candidate = parse(result.get("exact"))

            symbols = sorted(original.free_symbols, key=str)
            if len(symbols) != 1:
                raise ValueError("apart_requires_one_symbol")
            variable = symbols[0]

            if not original.is_rational_function(variable):
                raise ValueError("apart_requires_rational_function")
            if not candidate.is_rational_function(variable):
                return decision(
                    False,
                    ("rational_function_type_check",),
                    {},
                    "apart_candidate_not_rational",
                )

            original_num, original_den = sp.together(original).as_numer_denom()
            candidate_num, candidate_den = sp.together(candidate).as_numer_denom()

            residual_zero = sp.cancel(original - candidate) == 0
            try:
                original_poly = sp.Poly(original_den, variable).monic()
                candidate_poly = sp.Poly(candidate_den, variable).monic()
                denominator_match = original_poly == candidate_poly
            except Exception:
                denominator_match = sp.simplify(
                    original_den / candidate_den
                ).is_number is True

            return decision(
                residual_zero and denominator_match,
                (
                    "exact_rational_residual_zero",
                    "denominator_domain_comparison",
                ),
                {
                    "residual_zero": residual_zero,
                    "denominator_match": denominator_match,
                    "original_denominator": str(original_den),
                    "candidate_denominator": str(candidate_den),
                },
                "partial_fraction_identity_or_domain_mismatch",
            )

        # LINEAR ALGEBRA
        if operation.startswith("linear_algebra."):
            matrix = matrix_from(data.get("matrix"))
            rows, columns = matrix.shape

            if operation == "linear_algebra.rank":
                expected = int(matrix.rank())
                ok = (
                    result.get("rank") == expected
                    and result.get("rows") == rows
                    and result.get("columns") == columns
                )
                return decision(
                    ok,
                    ("matrix_rank_recomputation", "rank_shape_metadata"),
                    {"expected_rank": expected, "shape": [rows, columns]},
                    "matrix_rank_mismatch",
                )

            if operation == "linear_algebra.rref":
                expected, pivots = matrix.rref()
                actual = matrix_result(result.get("matrix"))
                matrix_ok = matrix_equal(actual, expected)
                pivot_ok = result.get("pivot_columns_zero_based") == list(pivots)
                return decision(
                    matrix_ok and pivot_ok,
                    ("rref_recomputation", "pivot_column_check"),
                    {
                        "expected_pivots": list(pivots),
                        "matrix_match": matrix_ok,
                        "pivots_match": pivot_ok,
                    },
                    "rref_result_mismatch",
                )

            if operation == "linear_algebra.nullspace":
                raw_basis = result.get("basis")
                if not isinstance(raw_basis, list):
                    raise ValueError("nullspace_basis_missing")

                vectors = []
                shape_ok = True
                for raw_vector in raw_basis:
                    if not isinstance(raw_vector, list) or len(raw_vector) != columns:
                        shape_ok = False
                        continue
                    vectors.append(sp.Matrix([parse(str(v)) for v in raw_vector]))

                basis = (
                    sp.Matrix.hstack(*vectors)
                    if vectors else sp.zeros(columns, 0)
                )
                residual_ok = matrix_equal(
                    matrix * basis,
                    sp.zeros(rows, len(vectors)),
                )
                independent = basis.rank() == len(vectors)
                expected_dimension = columns - matrix.rank()
                dimension_ok = (
                    result.get("dimension") == expected_dimension
                    and len(vectors) == expected_dimension
                )
                return decision(
                    shape_ok and residual_ok and independent and dimension_ok,
                    (
                        "nullspace_basis_dimension",
                        "matrix_times_basis_zero",
                        "basis_independence",
                        "rank_nullity_identity",
                    ),
                    {
                        "expected_dimension": expected_dimension,
                        "basis_count": len(vectors),
                        "residual_zero": residual_ok,
                        "independent": independent,
                    },
                    "nullspace_basis_mismatch",
                )

            if rows != columns:
                raise ValueError("square_matrix_required")

            if operation == "linear_algebra.trace":
                expected = matrix.trace()
                return decision(
                    equivalent(result.get("exact"), expected),
                    ("trace_diagonal_sum",),
                    {"expected_trace": str(expected)},
                    "matrix_trace_mismatch",
                )

            if operation == "linear_algebra.characteristic_polynomial":
                candidate = parse(result.get("exact"))
                requested = str(data.get("variable", "t"))
                candidates = [
                    symbol for symbol in candidate.free_symbols
                    if str(symbol) == requested
                ]
                if len(candidates) == 1:
                    variable = candidates[0]
                elif len(candidate.free_symbols) == 1:
                    variable = next(iter(candidate.free_symbols))
                else:
                    raise ValueError("characteristic_variable_ambiguous")

                expected = (variable * sp.eye(rows) - matrix).det()
                ok = sp.simplify(candidate - expected) == 0
                return decision(
                    ok,
                    (
                        "determinant_lambda_identity",
                        "characteristic_polynomial_comparison",
                    ),
                    {
                        "variable": str(variable),
                        "expected_polynomial": str(expected),
                    },
                    "characteristic_polynomial_mismatch",
                )

            if operation == "linear_algebra.diagonalize":
                p = matrix_result(result.get("P"))
                d = matrix_result(result.get("D"))
                if p.shape != matrix.shape or d.shape != matrix.shape:
                    return decision(
                        False,
                        ("diagonalization_shape_check",),
                        {},
                        "diagonalization_shape_mismatch",
                    )
                invertible = sp.simplify(p.det()) != 0
                diagonal = all(
                    sp.simplify(d[i, j]) == 0
                    for i in range(rows)
                    for j in range(columns)
                    if i != j
                )
                similarity = matrix_equal(matrix * p, p * d)
                return decision(
                    invertible and diagonal and similarity,
                    (
                        "P_invertible",
                        "D_diagonal",
                        "A_times_P_equals_P_times_D",
                    ),
                    {
                        "P_invertible": invertible,
                        "D_diagonal": diagonal,
                        "similarity_identity": similarity,
                    },
                    "diagonalization_identity_failed",
                )

            if operation == "linear_algebra.eigenvalues":
                expected = matrix.eigenvals()
                raw = result.get("eigenvalues")
                if not isinstance(raw, list):
                    raise ValueError("eigenvalues_missing")

                seen = []
                valid = True
                total_multiplicity = 0

                for item in raw:
                    if not isinstance(item, dict):
                        valid = False
                        continue
                    value = parse(item.get("value"))
                    match = next(
                        (key for key in expected
                         if sp.simplify(value - key) == 0),
                        None,
                    )
                    if match is None:
                        valid = False
                        continue
                    seen.append(match)
                    if item.get("multiplicity") != expected[match]:
                        valid = False
                    if not isinstance(item.get("multiplicity"), int):
                        valid = False
                    else:
                        total_multiplicity += item["multiplicity"]

                complete = (
                    len(seen) == len(expected)
                    and all(
                        any(sp.simplify(key - item) == 0 for item in seen)
                        for key in expected
                    )
                    and total_multiplicity == rows
                )
                return decision(
                    valid and complete,
                    (
                        "characteristic_polynomial_roots",
                        "algebraic_multiplicity",
                        "eigenvalue_completeness",
                    ),
                    {
                        "expected_eigenvalues": {
                            str(k): int(v) for k, v in expected.items()
                        },
                        "complete": complete,
                    },
                    "eigenvalue_result_mismatch",
                )

            if operation == "linear_algebra.eigenvectors":
                expected_values = matrix.eigenvals()
                raw_spaces = result.get("eigenspaces")
                if not isinstance(raw_spaces, list):
                    raise ValueError("eigenspaces_missing")

                identity = sp.eye(rows)
                seen = []
                all_ok = True

                for space in raw_spaces:
                    if not isinstance(space, dict):
                        all_ok = False
                        continue
                    eigenvalue = parse(space.get("eigenvalue"))
                    matching = next(
                        (key for key in expected_values
                         if sp.simplify(eigenvalue - key) == 0),
                        None,
                    )
                    if matching is None:
                        all_ok = False
                        continue
                    seen.append(matching)

                    if space.get("algebraic_multiplicity") != expected_values[matching]:
                        all_ok = False

                    raw_basis = space.get("basis")
                    if not isinstance(raw_basis, list):
                        all_ok = False
                        continue

                    vectors = []
                    for raw_vector in raw_basis:
                        if not isinstance(raw_vector, list) or len(raw_vector) != rows:
                            all_ok = False
                            continue
                        vector = sp.Matrix([parse(str(v)) for v in raw_vector])
                        if vector == sp.zeros(rows, 1):
                            all_ok = False
                        if not matrix_equal(
                            (matrix - eigenvalue * identity) * vector,
                            sp.zeros(rows, 1),
                        ):
                            all_ok = False
                        vectors.append(vector)

                    basis = (
                        sp.Matrix.hstack(*vectors)
                        if vectors else sp.zeros(rows, 0)
                    )
                    geometric_dimension = len(
                        (matrix - matching * identity).nullspace()
                    )
                    if (
                        basis.rank() != len(vectors)
                        or len(vectors) != geometric_dimension
                    ):
                        all_ok = False

                complete = (
                    len(seen) == len(expected_values)
                    and all(
                        any(sp.simplify(key - item) == 0 for item in seen)
                        for key in expected_values
                    )
                )
                return decision(
                    all_ok and complete,
                    (
                        "eigenvector_residual_identity",
                        "eigenspace_basis_independence",
                        "geometric_dimension",
                        "algebraic_multiplicity",
                        "eigenspace_completeness",
                    ),
                    {"complete": complete},
                    "eigenvector_result_mismatch",
                )

        # MULTIVARIABLE CALCULUS
        if operation.startswith("multivariable."):
            if operation == "multivariable.jacobian":
                raw = data.get("expressions")
                if not isinstance(raw, list) or not raw:
                    raise ValueError("vector_expression_list_missing")
                expressions = [parse(v) for v in raw]
                variables = _symbols_from_list(
                    data["variables"], expressions, maximum=4
                )
                expected = sp.Matrix(expressions).jacobian(variables)
                actual = matrix_result(result.get("matrix"))
                ok = (
                    matrix_equal(actual, expected)
                    and result.get("rows") == expected.rows
                    and result.get("columns") == expected.cols
                )
                return decision(
                    ok,
                    ("jacobian_partial_derivatives", "matrix_shape"),
                    {"expected_matrix": str(expected)},
                    "jacobian_mismatch",
                )

            if operation in {"multivariable.curl", "multivariable.divergence"}:
                components = [parse(v) for v in data.get("components", [])]
                variables = _symbols_from_list(
                    data["variables"], components, maximum=3
                )
                if len(components) != len(variables) or len(variables) not in {2, 3}:
                    raise ValueError("vector_field_dimension_out_of_scope")

                if operation == "multivariable.divergence":
                    expected = sum(
                        sp.diff(component, variable)
                        for component, variable in zip(components, variables)
                    )
                    return decision(
                        equivalent(result.get("exact"), expected),
                        ("divergence_partial_derivative_sum",),
                        {"expected": str(expected)},
                        "divergence_mismatch",
                    )

                if len(variables) != 3:
                    raise ValueError("curl_requires_three_dimensions")
                p, q, r = components
                x, y, z = variables
                expected = [
                    sp.diff(r, y) - sp.diff(q, z),
                    sp.diff(p, z) - sp.diff(r, x),
                    sp.diff(q, x) - sp.diff(p, y),
                ]
                actual = result.get("components")
                ok = (
                    isinstance(actual, list)
                    and len(actual) == 3
                    and all(equivalent(actual[i], expected[i]) for i in range(3))
                    and result.get("variables") == [str(v) for v in variables]
                )
                return decision(
                    ok,
                    ("curl_component_derivative_identities",),
                    {"expected_components": [str(x) for x in expected]},
                    "curl_mismatch",
                )

            if operation in {
                "multivariable.gradient",
                "multivariable.hessian",
                "multivariable.laplacian",
                "multivariable.double_integral",
            }:
                original = parse(data.get("expression"))
                is_double = operation == "multivariable.double_integral"
                variables = _symbols_from_list(
                    data["variables"],
                    [original],
                    minimum=2 if is_double else 1,
                    maximum=2 if is_double else 3,
                )

                if operation == "multivariable.gradient":
                    expected = [sp.diff(original, v) for v in variables]
                    actual = result.get("components")
                    ok = (
                        isinstance(actual, list)
                        and len(actual) == len(expected)
                        and all(equivalent(actual[i], expected[i])
                                for i in range(len(expected)))
                        and result.get("variables") == [str(v) for v in variables]
                    )
                    return decision(
                        ok,
                        ("gradient_component_derivatives",),
                        {"expected": [str(x) for x in expected]},
                        "gradient_mismatch",
                    )

                if operation == "multivariable.hessian":
                    expected = sp.hessian(original, variables)
                    actual = matrix_result(result.get("matrix"))
                    ok = (
                        matrix_equal(actual, expected)
                        and result.get("variables") == [str(v) for v in variables]
                    )
                    return decision(
                        ok,
                        ("hessian_second_partial_derivatives",),
                        {"expected": str(expected)},
                        "hessian_mismatch",
                    )

                if operation == "multivariable.laplacian":
                    expected = sum(
                        sp.diff(original, v, 2) for v in variables
                    )
                    return decision(
                        equivalent(result.get("exact"), expected),
                        ("laplacian_second_derivative_sum",),
                        {"expected": str(expected)},
                        "laplacian_mismatch",
                    )

                bounds = data.get("bounds")
                if not isinstance(bounds, list) or len(bounds) != 2:
                    raise ValueError("double_integral_bounds_invalid")
                limits = []
                for variable, bound in zip(variables, bounds):
                    if not isinstance(bound, list) or len(bound) != 2:
                        raise ValueError("double_integral_bound_pair_invalid")
                    limits.append((
                        variable, parse(str(bound[0])), parse(str(bound[1]))
                    ))
                expected = sp.integrate(original, *limits)
                return decision(
                    equivalent(result.get("exact"), expected),
                    ("iterated_integral_recomputation", "exact_integral_identity"),
                    {"expected": str(expected)},
                    "double_integral_mismatch",
                )

        # SCHOOL OPERATIONS
        if operation == "school.evaluate_function":
            original = parse(data.get("expression"))
            substitutions = data.get("substitutions")
            if not isinstance(substitutions, dict) or not substitutions:
                raise ValueError("function_substitutions_invalid")
            mapping = {
                _var(name, [original]): parse(str(value))
                for name, value in substitutions.items()
            }
            expected = original.subs(mapping)
            return decision(
                equivalent(result.get("exact"), expected),
                ("direct_function_substitution", "exact_residual"),
                {"expected": str(expected)},
                "function_evaluation_mismatch",
            )

        if operation in {"school.function_domain", "school.function_range"}:
            original = parse(data.get("expression"))
            variable = _var(data.get("variable"), [original])

            if operation == "school.function_domain":
                expected = continuous_domain(original, variable, sp.S.Reals)
                return decision(
                    set_equivalent(result.get("solution_set"), expected),
                    ("continuous_domain_recomputation", "set_equivalence"),
                    {"expected": str(expected)},
                    "function_domain_mismatch",
                )

            domain = sp.S.Reals
            if "domain" in data:
                bounds = data["domain"]
                if not isinstance(bounds, list) or len(bounds) != 2:
                    raise ValueError("function_range_bounds_invalid")
                lower, upper = parse(str(bounds[0])), parse(str(bounds[1]))
                if sp.simplify(upper-lower).is_positive is not True:
                    raise ValueError("function_range_bounds_not_ordered")
                domain = sp.Interval(lower, upper)

            expected = function_range(original, variable, domain)
            return decision(
                set_equivalent(result.get("solution_set"), expected),
                ("function_range_recomputation", "set_equivalence"),
                {"expected": str(expected), "domain": str(domain)},
                "function_range_mismatch",
            )

        if operation == "school.solve_inequality":
            raw = data.get("inequality")
            if not isinstance(raw, str):
                raise ValueError("inequality_text_missing")
            relation, delta, detected = _parse_relation(raw)
            raw_variable = data.get("variable")
            if raw_variable is None and detected is None:
                raise ValueError("inequality_variable_missing")

            variable = _var(
                raw_variable if raw_variable is not None else detected.name,
                [delta],
            )
            if delta.free_symbols - {variable}:
                raise ValueError("multivariable_inequality_out_of_scope")

            classes = {
                "<": sp.StrictLessThan,
                "<=": sp.LessThan,
                ">": sp.StrictGreaterThan,
                ">=": sp.GreaterThan,
                "!=": sp.Unequality,
            }
            cls = classes.get(relation)
            if cls is None:
                raise ValueError("inequality_relation_unsupported")

            expected = sp.solve_univariate_inequality(
                cls(delta, 0),
                variable,
                relational=False,
                domain=sp.S.Reals,
            )
            return decision(
                set_equivalent(result.get("solution_set"), expected),
                ("inequality_recomputation", "solution_set_equivalence"),
                {"expected": str(expected)},
                "inequality_solution_mismatch",
            )

        if operation == "school.solve_system":
            equations = data.get("equations")
            if not isinstance(equations, list) or not equations:
                raise ValueError("equation_system_missing")
            parsed = [_parse_relation(item) for item in equations]
            if any(relation != "=" for relation, _, _ in parsed):
                raise ValueError("system_requires_equations")

            expressions = [item[1] for item in parsed]
            variables = _symbols_from_list(
                data["variables"], expressions, minimum=1, maximum=3
            )
            expected = sp.solve(
                expressions, variables, dict=True, simplify=False
            )
            actual = result.get("solutions")
            if not isinstance(actual, list):
                raise ValueError("system_solution_list_missing")

            def mapping_matches(candidate, expected_mapping):
                if not isinstance(candidate, dict):
                    return False
                named = {str(k): v for k, v in expected_mapping.items()}
                if set(candidate) != set(named):
                    return False
                return all(
                    equivalent(candidate[name], named[name])
                    for name in named
                )

            unmatched = list(expected)
            matched = len(actual) == len(expected)
            if matched:
                for candidate in actual:
                    index = next(
                        (
                            i for i, item in enumerate(unmatched)
                            if mapping_matches(candidate, item)
                        ),
                        None,
                    )
                    if index is None:
                        matched = False
                        break
                    unmatched.pop(index)

            return decision(
                matched and result.get("solution_count") == len(expected),
                (
                    "equation_system_recomputation",
                    "solution_substitution",
                    "solution_set_comparison",
                ),
                {"expected_solution_count": len(expected)},
                "equation_system_solution_mismatch",
            )

        # PROBABILITY DISTRIBUTIONS
        if operation == "probability.distribution_summary":
            family = data.get("distribution")
            params = data.get("parameters")
            if not isinstance(params, dict):
                raise ValueError("distribution_parameters_invalid")
            at = parse(str(data["at"])) if "at" in data else None

            if family == "binomial":
                n_expr = parse(str(params["n"]))
                p = parse(str(params["p"]))
                if n_expr.is_integer is not True or n_expr.is_nonnegative is not True:
                    raise ValueError("binomial_n_invalid")
                n = int(n_expr)
                if n > 200 or p.is_real is not True or p.is_number is not True:
                    raise ValueError("binomial_parameter_out_of_scope")
                if p < 0 or p > 1:
                    raise ValueError("binomial_probability_out_of_range")
                mean = n*p
                variance = n*p*(1-p)
                extra_key = "pmf"
                extra = None
                if at is not None:
                    if at.is_integer is not True:
                        raise ValueError("binomial_at_must_be_integer")
                    k = int(at)
                    extra = (
                        sp.Integer(0) if k < 0 or k > n
                        else sp.binomial(n, k)*p**k*(1-p)**(n-k)
                    )

            elif family == "poisson":
                rate = parse(str(params["rate"]))
                if rate.is_positive is not True:
                    raise ValueError("poisson_rate_invalid")
                mean = variance = rate
                extra_key = "pmf"
                extra = None
                if at is not None:
                    if at.is_integer is not True:
                        raise ValueError("poisson_at_must_be_integer")
                    k = int(at)
                    extra = (
                        sp.Integer(0) if k < 0
                        else sp.exp(-rate)*rate**k/sp.factorial(k)
                    )

            elif family == "normal":
                mean = parse(str(params["mean"]))
                sd = parse(str(params["standard_deviation"]))
                if sd.is_positive is not True:
                    raise ValueError("normal_sd_invalid")
                variance = sd**2
                extra_key = "cdf"
                extra = None
                if at is not None:
                    z = (at-mean)/sd
                    extra = sp.Rational(1,2)*(1+sp.erf(z/sp.sqrt(2)))

            elif family == "uniform":
                lower = parse(str(params["lower"]))
                upper = parse(str(params["upper"]))
                if sp.simplify(upper-lower).is_positive is not True:
                    raise ValueError("uniform_bounds_invalid")
                mean = (lower+upper)/2
                variance = (upper-lower)**2/12
                extra_key = "cdf"
                extra = None
                if at is not None:
                    extra = sp.Piecewise(
                        (0, at < lower),
                        ((at-lower)/(upper-lower), at <= upper),
                        (1, True),
                    )

            elif family == "exponential":
                rate = parse(str(params["rate"]))
                if rate.is_positive is not True:
                    raise ValueError("exponential_rate_invalid")
                mean = 1/rate
                variance = 1/rate**2
                extra_key = "cdf"
                extra = None
                if at is not None:
                    extra = sp.Piecewise(
                        (0, at < 0),
                        (1-sp.exp(-rate*at), True),
                    )
            else:
                raise ValueError("distribution_family_out_of_scope")

            checks = [
                result.get("family") == family,
                equivalent(result.get("mean"), mean),
                equivalent(result.get("variance"), variance),
            ]
            names = [
                "distribution_family",
                "theoretical_mean",
                "theoretical_variance",
            ]
            if at is not None:
                checks.append(equivalent(result.get(extra_key), extra))
                names.append("probability_function_identity")

            return decision(
                all(checks),
                names,
                {
                    "family": family,
                    "expected_mean": str(mean),
                    "expected_variance": str(variance),
                },
                "probability_distribution_result_mismatch",
            )

        # OPTIMIZATION
        if operation.startswith("optimization."):
            original = parse(data.get("expression"))
            variable = _var(data.get("variable"), [original])
            derivative = sp.diff(original, variable)

            if operation == "optimization.stationary_points":
                expected_set = sp.solveset(
                    derivative, variable, domain=sp.S.Reals
                )
                if not isinstance(expected_set, sp.FiniteSet) or len(expected_set) > 50:
                    return VerificationResult(
                        "unknown", verifier_id,
                        reasons=("stationary_set_not_finite_or_bounded",),
                    )

                if not set_equivalent(result.get("solution_set"), expected_set):
                    return decision(
                        False,
                        ("stationary_set_recomputation", "set_equivalence"),
                        {"expected": str(expected_set)},
                        "stationary_solution_set_mismatch",
                    )

                raw_points = result.get("stationary_points")
                if not isinstance(raw_points, list):
                    raise ValueError("stationary_points_missing")

                second = sp.diff(original, variable, 2)
                unmatched = list(expected_set)
                details_ok = True

                for item in raw_points:
                    if not isinstance(item, dict):
                        details_ok = False
                        continue
                    point = parse(item.get("point"))
                    index = next(
                        (
                            i for i, expected_point in enumerate(unmatched)
                            if sp.simplify(point-expected_point) == 0
                        ),
                        None,
                    )
                    if index is None:
                        details_ok = False
                        continue
                    expected_point = unmatched.pop(index)
                    details_ok = (
                        details_ok
                        and sp.simplify(derivative.subs(variable, expected_point)) == 0
                        and equivalent(
                            item.get("value"),
                            original.subs(variable, expected_point),
                        )
                        and equivalent(
                            item.get("second_derivative"),
                            second.subs(variable, expected_point),
                        )
                    )

                return decision(
                    details_ok and not unmatched,
                    (
                        "stationary_set_completeness",
                        "first_derivative_zero",
                        "function_value_identity",
                        "second_derivative_identity",
                    ),
                    {
                        "expected_points": [str(x) for x in expected_set],
                        "unmatched_points": len(unmatched),
                    },
                    "stationary_point_details_mismatch",
                )

            lower = parse(str(data["lower"]))
            upper = parse(str(data["upper"]))
            if sp.simplify(upper-lower).is_positive is not True:
                raise ValueError("optimization_interval_invalid")

            stationary = sp.solveset(
                derivative,
                variable,
                domain=sp.Interval(lower, upper),
            )
            if stationary is sp.S.EmptySet:
                critical = []
            elif isinstance(stationary, sp.FiniteSet):
                critical = list(stationary)
            else:
                return VerificationResult(
                    "unknown", verifier_id,
                    reasons=("interval_critical_set_not_finite",),
                )

            expected_candidates = [lower, upper, *critical]
            raw_candidates = result.get("candidates")
            if (
                not isinstance(raw_candidates, list)
                or len(raw_candidates) != len(expected_candidates)
            ):
                return decision(
                    False,
                    ("interval_candidate_count",),
                    {"expected_count": len(expected_candidates)},
                    "optimization_candidate_count_mismatch",
                )

            unmatched = list(expected_candidates)
            values = []
            details_ok = True

            for item in raw_candidates:
                if not isinstance(item, dict):
                    details_ok = False
                    continue
                x_value = parse(item.get("x"))
                index = next(
                    (
                        i for i, candidate in enumerate(unmatched)
                        if sp.simplify(x_value-candidate) == 0
                    ),
                    None,
                )
                if index is None:
                    details_ok = False
                    continue
                point = unmatched.pop(index)
                expected_value = sp.simplify(original.subs(variable, point))
                values.append((point, expected_value))
                if not equivalent(item.get("value"), expected_value):
                    details_ok = False

            best_x = parse(result.get("x"))
            best_value = parse(result.get("value"))
            best_is_candidate = any(
                sp.simplify(best_x-x) == 0 for x, _ in values
            )
            best_value_ok = sp.simplify(
                best_value-original.subs(variable, best_x)
            ) == 0

            is_minimum = operation == "optimization.minimize_interval"
            optimal = True
            for _, candidate_value in values:
                difference = (
                    candidate_value-best_value
                    if is_minimum else best_value-candidate_value
                )
                if difference.is_nonnegative is not True:
                    optimal = False

            expected_type = "minimum" if is_minimum else "maximum"
            ok = (
                result.get("extreme_type") == expected_type
                and details_ok
                and not unmatched
                and best_is_candidate
                and best_value_ok
                and optimal
            )
            return decision(
                ok,
                (
                    "endpoints_and_critical_points_completeness",
                    "candidate_function_values",
                    "reported_extremum_is_candidate",
                    "global_extremum_order",
                ),
                {
                    "expected_type": expected_type,
                    "candidate_count": len(expected_candidates),
                    "best_x": str(best_x),
                    "best_value": str(best_value),
                    "optimality": optimal,
                },
                "interval_extremum_mismatch",
            )

    except Exception as exc:
        return VerificationResult(
            "unknown",
            verifier_id,
            reasons=(
                type(exc).__name__ + ":batch9_verification_out_of_scope",
            ),
        )

    return None



def _verify_batch10(operation, data, result):
    supported = {
        "calculus.limit",
        "calculus.series",
        "differential_equations.solve_linear_ode",
        "logic.truth_table",
        "number_theory.factorize",
        "number_theory.is_prime",
        "proof.verify_identity",
        "statistics.correlation",
        "statistics.covariance",
        "statistics.linear_regression",
    }
    if operation not in supported:
        return None

    verifier_id = "independent-math-recomputation/2.2"

    def decision(ok, checks, evidence, reason):
        return VerificationResult(
            "pass" if ok else "fail",
            verifier_id,
            tuple(checks),
            () if ok else (reason,),
            evidence,
        )

    try:
        import ast
        import re
        import sympy as sp
        from .advanced_math import parse_expr_safe, _var
        from .phase_d import _LogicParser

        def parse(value):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("invalid_symbolic_text")
            return parse_expr_safe(value)

        def equivalent(actual, expected):
            if not isinstance(actual, str):
                return False
            try:
                return sp.simplify(parse(actual) - expected) == 0
            except Exception:
                return False

        def strict_integer(value):
            if isinstance(value, bool):
                raise ValueError("boolean_is_not_an_integer")
            if isinstance(value, int):
                return value
            if isinstance(value, str) and re.fullmatch(r"[0-9]+", value.strip()):
                return int(value.strip())
            raise ValueError("integer_input_out_of_scope")

        def deterministic_prime(n):
            if n < 2:
                return False
            small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
            for prime in small_primes:
                if n % prime == 0:
                    return n == prime
            # Deterministic Miller-Rabin for unsigned 64-bit integers.
            bases = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)
            d, s = n - 1, 0
            while d % 2 == 0:
                d //= 2
                s += 1
            for base in bases:
                a = base % n
                if a in (0, 1):
                    continue
                x = pow(a, d, n)
                if x in (1, n - 1):
                    continue
                for _ in range(s - 1):
                    x = (x * x) % n
                    if x == n - 1:
                        break
                else:
                    return False
            return True

        def parse_ode_solution_expression(source_text, independent, variable_name):
            tree = ast.parse(source_text, mode="eval")
            function_names = {
                "sin", "cos", "tan", "cot", "sec", "csc",
                "sinh", "cosh", "tanh", "coth",
                "asin", "acos", "atan", "acot", "asinh", "acosh", "atanh",
                "exp", "log", "sqrt", "Abs", "erf", "erfc", "erfi", "Ei",
                "Si", "Ci", "Shi", "Chi", "gamma", "LambertW",
                "besselj", "bessely", "besseli", "besselk",
                "airyai", "airybi", "Heaviside", "DiracDelta",
                "Min", "Max", "sign", "re", "im", "arg", "conjugate",
                "floor", "ceiling",
            }
            constants = {"pi": sp.pi, "E": sp.E, "I": sp.I, "oo": sp.oo}
            binary_operators = {
                ast.Add: lambda a, b: a + b,
                ast.Sub: lambda a, b: a - b,
                ast.Mult: lambda a, b: a * b,
                ast.Div: lambda a, b: a / b,
                ast.Pow: lambda a, b: a ** b,
            }
            unary_operators = {
                ast.UAdd: lambda a: +a,
                ast.USub: lambda a: -a,
            }

            def convert(node):
                if isinstance(node, ast.Expression):
                    return convert(node.body)
                if isinstance(node, ast.Constant):
                    if type(node.value) is int:
                        return sp.Integer(node.value)
                    if type(node.value) is float:
                        import math
                        if not math.isfinite(node.value):
                            raise ValueError("non_finite_ode_constant")
                        return sp.Float(node.value)
                    raise ValueError("unsupported_ode_constant")
                if isinstance(node, ast.Name):
                    name = node.id
                    if name == variable_name:
                        return independent
                    if name in constants:
                        return constants[name]
                    if re.fullmatch(r"C[0-9]+", name):
                        return sp.Symbol(name)
                    raise ValueError("unsupported_ode_identifier")
                if isinstance(node, ast.BinOp):
                    operator = binary_operators.get(type(node.op))
                    if operator is None:
                        raise ValueError("unsupported_ode_binary_operator")
                    return operator(convert(node.left), convert(node.right))
                if isinstance(node, ast.UnaryOp):
                    operator = unary_operators.get(type(node.op))
                    if operator is None:
                        raise ValueError("unsupported_ode_unary_operator")
                    return operator(convert(node.operand))
                if isinstance(node, ast.Call):
                    if not isinstance(node.func, ast.Name):
                        raise ValueError("unsupported_ode_call_shape")
                    name = node.func.id
                    if name not in function_names:
                        raise ValueError("unsupported_ode_function")
                    if node.keywords:
                        raise ValueError("ode_keyword_arguments_out_of_scope")
                    function = getattr(sp, name, None)
                    if function is None or not callable(function):
                        raise ValueError("ode_function_unavailable")
                    return function(*[convert(argument) for argument in node.args])
                raise ValueError("unsupported_ode_ast_node")

            for node in ast.walk(tree):
                if isinstance(node, (ast.Attribute, ast.Subscript, ast.Lambda, ast.Dict, ast.List, ast.Tuple, ast.Compare, ast.BoolOp, ast.IfExp, ast.NamedExpr)):
                    raise ValueError("unsafe_ode_ast_node")
            return convert(tree)

        # CALCULUS LIMIT
        if operation == "calculus.limit":
            original = parse(data.get("expression"))
            variable = _var(data.get("variable"), [original])
            point_text = str(data.get("point")).lower()
            if point_text in {"inf", "+inf", "oo", "infinity"}:
                point = sp.oo
            elif point_text in {"-inf", "-oo", "-infinity"}:
                point = -sp.oo
            else:
                point = parse(str(data.get("point")))
            direction = data.get("direction", "both")
            if direction == "both":
                left = sp.limit(original, variable, point, dir="-")
                right = sp.limit(original, variable, point, dir="+")
                exists = bool(left == right or sp.simplify(left - right) == 0)
                expected_limit = sp.sstr(left) if exists else None
                ok = (
                    result.get("left_limit") == sp.sstr(left)
                    and result.get("right_limit") == sp.sstr(right)
                    and result.get("two_sided_exists") is exists
                    and result.get("limit") == expected_limit
                )
                return decision(ok,
                    ("independent_left_limit_recomputation", "independent_right_limit_recomputation", "two_sided_limit_consistency", "reported_limit_consistency"),
                    {"expected_left": sp.sstr(left), "expected_right": sp.sstr(right), "expected_two_sided_exists": exists, "expected_limit": expected_limit},
                    "limit_result_mismatch")
            if direction not in {"+", "-"}:
                raise ValueError("limit_direction_out_of_scope")
            expected = sp.limit(original, variable, point, dir=direction)
            return decision(equivalent(result.get("exact"), expected),
                ("directional_limit_recomputation", "exact_limit_comparison"),
                {"expected_limit": sp.sstr(expected)}, "directional_limit_mismatch")

        # CALCULUS SERIES
        if operation == "calculus.series":
            original = parse(data.get("expression"))
            variable = _var(data.get("variable"), [original])
            order = int(data.get("order", 6))
            point = parse(str(data.get("point", "0")))
            if not 2 <= order <= 14:
                raise ValueError("series_order_out_of_scope")
            expected = sp.series(original, variable, point, order)
            ok = (
                result.get("series") == sp.sstr(expected)
                and result.get("order") == order
                and result.get("variable") == str(variable)
                and result.get("point") == sp.sstr(point)
            )
            return decision(ok,
                ("independent_series_recomputation", "expansion_order_check", "expansion_variable_check", "expansion_point_check"),
                {"expected_series": sp.sstr(expected)}, "series_result_mismatch")

        # LINEAR ODE: verify general solutions and a bounded regular IVP subset.
        if operation == "differential_equations.solve_linear_ode":
            independent = _var(data["independent"])
            dependent_name = data["dependent"]
            if not isinstance(dependent_name, str) or not re.fullmatch(r"[A-Za-z]{1,3}", dependent_name):
                raise ValueError("invalid_dependent_name")
            y = sp.Function(dependent_name)(independent)
            terms = data.get("terms")
            if not isinstance(terms, list) or not terms:
                raise ValueError("invalid_ode_terms")
            highest = 0
            expected_lhs = sp.Integer(0)
            for term in terms:
                if not isinstance(term, dict):
                    raise ValueError("invalid_ode_term")
                order = int(term["order"])
                if not 0 <= order <= 8:
                    raise ValueError("ode_order_out_of_scope")
                coefficient = parse(str(term["coefficient"]))
                if coefficient.free_symbols - {independent}:
                    raise ValueError("ode_coefficient_out_of_scope")
                derivative = y if order == 0 else sp.diff(y, independent, order)
                expected_lhs += coefficient * derivative
                highest = max(highest, order)
            rhs = parse(str(data["rhs"]))
            if rhs.free_symbols - {independent}:
                raise ValueError("ode_rhs_out_of_scope")
            expected_equation = sp.Eq(expected_lhs, rhs)
            solution_text = result.get("solution")
            if not isinstance(solution_text, str) or not solution_text.startswith("Eq(") or not solution_text.endswith(")"):
                raise ValueError("ode_solution_format_invalid")
            inner = solution_text[3:-1]
            depth = 0
            comma_index = None
            for index, char in enumerate(inner):
                if char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                elif char == "," and depth == 0:
                    comma_index = index
                    break
            if comma_index is None:
                raise ValueError("ode_solution_relation_invalid")
            left_text = inner[:comma_index].strip()
            right_text = inner[comma_index + 1:].strip()
            if left_text != str(y):
                raise ValueError("ode_dependent_function_mismatch")
            candidate = parse_ode_solution_expression(right_text, independent, str(independent))
            substituted_lhs = sp.Integer(0)
            for term in terms:
                order = int(term["order"])
                coefficient = parse(str(term["coefficient"]))
                derivative = candidate if order == 0 else sp.diff(candidate, independent, order)
                substituted_lhs += coefficient * derivative
            residual = sp.simplify(sp.together(substituted_lhs - rhs))
            residual_ok = residual == 0
            equation_ok = result.get("equation") == sp.sstr(expected_equation)
            order_ok = result.get("order") == highest
            flag_ok = result.get("verified_by_substitution") is True
            constants = sorted(
                [symbol for symbol in candidate.free_symbols if re.fullmatch(r"C[0-9]+", str(symbol))],
                key=str,
            )
            unexpected_symbols = candidate.free_symbols - {independent} - set(constants)
            if unexpected_symbols:
                raise ValueError("unexpected_ode_solution_symbols")

            raw_initial_conditions = data.get("initial_conditions")
            if raw_initial_conditions is not None:
                checks = (
                    "original_ode_reconstruction",
                    "solution_substitution_residual_zero",
                    "complete_initial_condition_orders",
                    "single_finite_real_initial_point",
                    "polynomial_coefficient_regularity",
                    "nonzero_leading_coefficient_at_initial_point",
                    "initial_value_substitution",
                    "no_arbitrary_constants_after_initial_conditions",
                )
                if not isinstance(raw_initial_conditions, list) or highest < 1:
                    return VerificationResult("unknown", verifier_id, checks,
                        ("initial_condition_shape_or_ode_order_out_of_scope",))
                if len(raw_initial_conditions) != highest:
                    return VerificationResult("unknown", verifier_id, checks,
                        ("complete_initial_condition_set_required",))

                parsed_conditions = []
                seen_orders: set[int] = set()
                initial_point = None
                for item in raw_initial_conditions:
                    if not isinstance(item, dict) or set(item) != {"order", "point", "value"}:
                        return VerificationResult("unknown", verifier_id, checks,
                            ("initial_condition_record_out_of_scope",))
                    condition_order = strict_integer(item["order"])
                    if condition_order < 0 or condition_order >= highest or condition_order in seen_orders:
                        return VerificationResult("unknown", verifier_id, checks,
                            ("initial_condition_orders_incomplete_or_duplicate",))
                    seen_orders.add(condition_order)
                    point_value = parse(str(item["point"]))
                    prescribed_value = parse(str(item["value"]))
                    if (
                        point_value.free_symbols or point_value.is_number is not True
                        or point_value.is_real is not True or point_value.is_finite is not True
                        or prescribed_value.free_symbols or prescribed_value.is_number is not True
                        or prescribed_value.is_real is not True or prescribed_value.is_finite is not True
                    ):
                        return VerificationResult("unknown", verifier_id, checks,
                            ("initial_conditions_must_be_finite_real_constants",))
                    if initial_point is None:
                        initial_point = point_value
                    elif sp.simplify(point_value - initial_point) != 0:
                        return VerificationResult("unknown", verifier_id, checks,
                            ("initial_conditions_must_share_one_point",))
                    parsed_conditions.append((condition_order, point_value, prescribed_value))

                if seen_orders != set(range(highest)):
                    return VerificationResult("unknown", verifier_id, checks,
                        ("initial_condition_orders_incomplete",))

                # Restrict uniqueness claims to regular linear ODEs: polynomial
                # coefficients/RHS and a nonzero leading coefficient at x0.
                coefficient_by_order: dict[int, Any] = {}
                for term in terms:
                    term_order = strict_integer(term["order"])
                    coefficient = parse(str(term["coefficient"]))
                    if not coefficient.is_polynomial(independent):
                        return VerificationResult("unknown", verifier_id, checks,
                            ("ode_coefficient_not_polynomial",))
                    coefficient_by_order[term_order] = (
                        coefficient_by_order.get(term_order, sp.Integer(0)) + coefficient
                    )
                if not rhs.is_polynomial(independent):
                    return VerificationResult("unknown", verifier_id, checks,
                        ("ode_rhs_not_polynomial",))
                leading = coefficient_by_order.get(highest, sp.Integer(0))
                leading_at_point = sp.simplify(leading.subs(independent, initial_point))
                if (leading_at_point == 0 or leading_at_point.is_real is not True
                        or leading_at_point.is_finite is not True):
                    return VerificationResult("unknown", verifier_id, checks,
                        ("ode_leading_coefficient_not_regular_at_initial_point",))

                initial_checks = []
                for condition_order, point_value, prescribed_value in parsed_conditions:
                    derivative_value = sp.diff(candidate, independent, condition_order).subs(
                        independent, point_value
                    )
                    initial_checks.append(sp.simplify(derivative_value - prescribed_value) == 0)
                initial_values_ok = all(initial_checks)
                no_constants_ok = not constants and candidate.free_symbols <= {independent}
                constants_flag_ok = result.get("constants_are_arbitrary_when_unconstrained") is False
                ok = (equation_ok and residual_ok and order_ok and flag_ok
                      and constants_flag_ok and initial_values_ok and no_constants_ok)
                return decision(
                    ok, checks,
                    {
                        "equation_match": equation_ok,
                        "substitution_residual_zero": residual_ok,
                        "initial_condition_count": len(parsed_conditions),
                        "initial_values_match": initial_values_ok,
                        "initial_value_checks": initial_checks,
                        "leading_coefficient_at_initial_point_nonzero": True,
                        "no_arbitrary_constants": no_constants_ok,
                    },
                    "ode_initial_value_solution_or_condition_mismatch",
                )

            constants_flag_ok = result.get("constants_are_arbitrary_when_unconstrained") is True
            constant_count_ok = len(constants) == highest
            affine_ok = True
            for first in constants:
                for second in constants:
                    if sp.simplify(sp.diff(candidate, first, second)) != 0:
                        affine_ok = False
            independence_ok = True
            wronskian_text = "not_required"
            if constants:
                basis = [sp.diff(candidate, constant) for constant in constants]
                wronskian = sp.simplify(sp.wronskian(basis, independent))
                wronskian_text = sp.sstr(wronskian)
                independence_ok = wronskian != 0
            generality_ok = constant_count_ok and affine_ok and independence_ok
            return decision(
                equation_ok and residual_ok and order_ok and flag_ok and constants_flag_ok and generality_ok,
                ("original_ode_reconstruction", "solution_substitution_residual_zero", "ode_order_check", "unconstrained_constant_semantics", "general_solution_constant_count", "arbitrary_constant_linearity", "independent_solution_family_wronskian"),
                {"equation_match": equation_ok, "substitution_residual": sp.sstr(residual), "residual_zero": residual_ok, "expected_constant_count": highest, "reported_constant_count": len(constants), "constant_family_affine": affine_ok, "constant_family_independent": independence_ok, "wronskian": wronskian_text},
                "ode_solution_substitution_or_generality_mismatch")

        # BOOLEAN TRUTH TABLE
        if operation == "logic.truth_table":
            parser = _LogicParser(data.get("expression"))
            tree = parser.parse()
            variables = sorted(parser.variables)
            def independent_eval(node, values):
                op = node[0]
                if op == "var":
                    return values[node[1]]
                if op == "not":
                    return not independent_eval(node[1], values)
                left = independent_eval(node[1], values)
                right = independent_eval(node[2], values)
                if op == "&": return left and right
                if op == "|": return left or right
                if op == "^": return left != right
                if op == "->": return (not left) or right
                if op == "<->": return left == right
                raise ValueError("logic_operator_out_of_scope")
            expected_rows = []
            for mask in range(1 << len(variables)):
                values = {
                    name: bool(mask & (1 << (len(variables) - 1 - index)))
                    for index, name in enumerate(variables)
                }
                expected_rows.append({**values, "result": independent_eval(tree, values)})
            outputs = [row["result"] for row in expected_rows]
            expected_tautology = all(outputs)
            expected_contradiction = not any(outputs)
            expected_satisfiable = any(outputs)
            ok = (
                result.get("variables") == variables
                and result.get("rows") == expected_rows
                and result.get("tautology") is expected_tautology
                and result.get("contradiction") is expected_contradiction
                and result.get("satisfiable") is expected_satisfiable
                and result.get("row_count") == len(expected_rows)
                and result.get("operator_precedence") == "! > & > ^ > | > -> > <->"
            )
            return decision(ok,
                ("truth_assignment_enumeration", "independent_boolean_tree_evaluation", "tautology_contradiction_satisfiability", "row_count_and_variable_order", "operator_precedence_check"),
                {"expected_row_count": len(expected_rows), "expected_tautology": expected_tautology, "expected_contradiction": expected_contradiction, "expected_satisfiable": expected_satisfiable},
                "truth_table_mismatch")

        # IS PRIME. Deliberately verify the boolean result only; this avoids
        # relying on localized display text for mathematical correctness.
        if operation == "number_theory.is_prime":
            n = strict_integer(data["value"])
            if not 0 <= n <= 10**12:
                raise ValueError("prime_test_out_of_verifier_scope")
            expected = deterministic_prime(n)
            actual = result.get("is_prime")
            ok = type(actual) is bool and actual is expected
            return decision(ok,
                ("independent_deterministic_miller_rabin", "prime_boolean_check"),
                {"input": n, "expected_is_prime": expected, "reported_is_prime": actual},
                "primality_result_mismatch")

        # PRIME FACTORIZATION
        if operation == "number_theory.factorize":
            n = strict_integer(data["value"])
            if not 1 <= n <= 10**10:
                raise ValueError("factorization_out_of_verifier_scope")
            raw_factors = result.get("factors")
            if not isinstance(raw_factors, list):
                raise ValueError("factor_list_missing")
            normalized = []
            for item in raw_factors:
                if (
                    not isinstance(item, dict)
                    or set(item) != {"prime", "exponent"}
                    or type(item["prime"]) is not int
                    or type(item["exponent"]) is not int
                ):
                    raise ValueError("factor_entry_shape_invalid")
                normalized.append((item["prime"], item["exponent"]))
            product_check = 1
            prime_checks = True
            exponents_ok = True
            for prime, exponent in normalized:
                if prime < 2 or exponent < 1:
                    exponents_ok = False
                    continue
                if not deterministic_prime(prime):
                    prime_checks = False
                product_check *= prime ** exponent
            sorted_ok = normalized == sorted(normalized)
            unique_ok = len({prime for prime, _ in normalized}) == len(normalized)
            product_match = product_check == n
            exact_expected = " * ".join(
                str(prime) if exponent == 1 else f"{prime}^{exponent}"
                for prime, exponent in normalized
            ) or "1"
            exact_actual = str(result.get("exact", "")).replace(chr(0x00D7), "*").replace(" ", "")
            exact_match = exact_actual == exact_expected.replace(" ", "")
            ok = prime_checks and exponents_ok and sorted_ok and unique_ok and product_match and exact_match
            return decision(ok,
                ("independent_deterministic_factor_primality", "factor_exponent_validation", "factor_order_and_uniqueness", "factor_product_reconstruction", "canonical_factorization_text"),
                {"reported_factors": normalized, "product_match": product_match, "prime_factors_valid": prime_checks, "exponents_valid": exponents_ok, "sorted_factors": sorted_ok, "unique_factors": unique_ok, "exact_text_match": exact_match},
                "prime_factorization_mismatch")

        # SYMBOLIC IDENTITY
        if operation == "proof.verify_identity":
            left = parse(data.get("left"))
            right = parse(data.get("right"))
            residual = sp.simplify(sp.together(left - right))
            expected_verified = residual == 0 or residual.equals(0) is True
            residual_match = equivalent(result.get("residual"), residual)
            flag_match = type(result.get("verified")) is bool and result.get("verified") is bool(expected_verified)
            scope_ok = result.get("scope") == "identity on the common natural domain"
            return decision(residual_match and flag_match and scope_ok,
                ("original_difference_reconstruction", "symbolic_residual_check", "verification_flag_consistency", "common_domain_scope"),
                {"expected_residual": sp.sstr(residual), "expected_verified": bool(expected_verified), "residual_match": residual_match},
                "identity_verification_mismatch")

        # STATISTICS
        if operation in {"statistics.correlation", "statistics.covariance", "statistics.linear_regression"}:
            xs_raw = data.get("x")
            ys_raw = data.get("y")
            if (
                not isinstance(xs_raw, list) or not isinstance(ys_raw, list)
                or len(xs_raw) != len(ys_raw) or len(xs_raw) < 2 or len(xs_raw) > 2000
            ):
                raise ValueError("statistical_sample_shape_invalid")
            xs = [parse(str(value)) for value in xs_raw]
            ys = [parse(str(value)) for value in ys_raw]
            if any(
                value.is_number is not True or value.is_real is not True or value.is_finite is not True
                for value in xs + ys
            ):
                raise ValueError("statistical_samples_not_finite_real")
            n = len(xs)
            xbar = sp.Add(*xs) / n
            ybar = sp.Add(*ys) / n
            covariance = sp.simplify(
                sum((xs[i] - xbar) * (ys[i] - ybar) for i in range(n)) / (n - 1)
            )
            if operation == "statistics.covariance":
                return decision(equivalent(result.get("exact"), covariance),
                    ("sample_mean_recomputation", "sample_covariance_unbiased_formula"),
                    {"expected_covariance": sp.sstr(covariance)}, "covariance_result_mismatch")
            sx2 = sp.simplify(sum((value - xbar)**2 for value in xs) / (n - 1))
            sy2 = sp.simplify(sum((value - ybar)**2 for value in ys) / (n - 1))
            if sx2 == 0 or sy2 == 0:
                raise ValueError("zero_variance_out_of_scope")
            if operation == "statistics.correlation":
                expected = sp.simplify(covariance / sp.sqrt(sx2 * sy2))
                return decision(equivalent(result.get("exact"), expected),
                    ("sample_covariance_recomputation", "sample_variance_recomputation", "pearson_correlation_identity"),
                    {"expected_correlation": sp.sstr(expected)}, "correlation_result_mismatch")
            denominator = sp.simplify(sum((value - xbar)**2 for value in xs))
            if denominator == 0:
                raise ValueError("zero_x_variance_out_of_scope")
            slope = sp.simplify(
                sum((xs[i] - xbar) * (ys[i] - ybar) for i in range(n)) / denominator
            )
            intercept = sp.simplify(ybar - slope * xbar)
            residuals = [sp.simplify(ys[i] - (slope * xs[i] + intercept)) for i in range(n)]
            sse = sp.simplify(sum(value**2 for value in residuals))
            sst = sp.simplify(sum((value - ybar)**2 for value in ys))
            r_squared = sp.simplify(1 - sse / sst) if sst != 0 else sp.S.One
            expected_equation = f"y = {sp.sstr(slope)}*x + {sp.sstr(intercept)}"
            checks = (
                equivalent(result.get("slope"), slope)
                and equivalent(result.get("intercept"), intercept)
                and equivalent(result.get("r_squared"), r_squared)
                and equivalent(result.get("residual_sum_squares"), sse)
                and result.get("sample_size") == n
                and result.get("equation") == expected_equation
            )
            return decision(checks,
                ("least_squares_slope_recomputation", "intercept_recomputation", "residual_sum_of_squares", "coefficient_of_determination", "sample_size_check", "regression_equation_check"),
                {"expected_slope": sp.sstr(slope), "expected_intercept": sp.sstr(intercept), "expected_r_squared": sp.sstr(r_squared), "expected_sse": sp.sstr(sse), "expected_equation": expected_equation},
                "linear_regression_result_mismatch")

    except Exception as exc:
        return VerificationResult(
            "unknown",
            verifier_id,
            reasons=(type(exc).__name__ + ":batch10_verification_out_of_scope",),
        )
    return None

def verify_math_result(operation: str, data: dict[str, Any], output: dict[str, Any]) -> VerificationResult:
    """Return PASS only when an independent identity/solution check succeeds."""
    if not isinstance(output, dict) or output.get("status") != "solved":
        return VerificationResult("not_run", "verifier-router/1.0", reasons=("solver_did_not_solve",))
    result = output.get("result")
    if not isinstance(result, dict):
        return VerificationResult("unknown", "verifier-router/1.0", reasons=("result_shape_unavailable",))
    from .verification_batch11 import verify_uncovered_math_operations
    batch11 = verify_uncovered_math_operations(operation, data, output)
    if batch11 is not None:
        return batch11
    batch10 = _verify_batch10(operation, data, result)
    if batch10 is not None:
        return batch10
    batch9 = _verify_batch9(operation, data, result)
    if batch9 is not None:
        return batch9
    batch8 = _verify_batch8(operation, data, result)
    if batch8 is not None:
        return batch8
    batch7 = _verify_batch7(operation, data, result)
    if batch7 is not None:
        return batch7
    batch6 = _verify_batch6(operation, data, result)
    if batch6 is not None:
        return batch6
    batch5 = _verify_batch5(operation, data, result)
    if batch5 is not None:
        return batch5
    batch2 = _verify_batch2(operation, data, result)
    if batch2 is not None:
        return batch2
    batch1 = _verify_batch1(operation, data, result)
    if batch1 is not None:
        return batch1
    try:
        import sympy as sp
        if operation == "arithmetic.evaluate":
            expression = data.get("expression")
            exact = result.get("exact")
            if not isinstance(expression, str) or not isinstance(exact, str):
                raise ValueError("arithmetic_expression_or_exact_result_missing")
            original = _parse(expression)
            candidate = _parse(exact)
            if original.free_symbols or candidate.free_symbols:
                return VerificationResult("unknown", "sympy-arithmetic-residual/1.0",
                    reasons=("symbolic_or_variable_expression_out_of_scope",))
            if original.is_real is not True or original.is_finite is not True or candidate.is_real is not True or candidate.is_finite is not True:
                return VerificationResult("unknown", "sympy-arithmetic-residual/1.0",
                    reasons=("non_real_or_non_finite_arithmetic_out_of_scope",))
            allowed = {sp.Add, sp.Mul, sp.Pow}
            for node in sp.preorder_traversal(original):
                if node.is_Number:
                    continue
                if node.func not in allowed:
                    return VerificationResult("unknown", "sympy-arithmetic-residual/1.0",
                        reasons=("unsupported_arithmetic_node",))
                if node.func is sp.Pow:
                    exponent = node.exp
                    if not exponent.is_Integer or abs(int(exponent)) > 12:
                        return VerificationResult("unknown", "sympy-arithmetic-residual/1.0",
                            reasons=("power_outside_verifier_scope",))
            residual = sp.simplify(original - candidate)
            checks = ("parse_original_with_symbolic_parser", "parse_candidate_exact_result",
                      "numeric_real_finite_domain", "exact_symbolic_residual_zero")
            return VerificationResult("pass" if residual == 0 else "fail",
                "sympy-arithmetic-residual/1.0", checks,
                () if residual == 0 else ("arithmetic_result_mismatch",),
                {"residual": str(residual), "original": str(original), "candidate": str(candidate)})

        if operation == "school.solve_equation":
            equation = data.get("equation")
            if not isinstance(equation, str) or equation.count("=") != 1:
                raise ValueError("equation_shape_unsupported")
            if _has_domain_sensitive_syntax(equation):
                return VerificationResult("unknown", "sympy-independent-equation-set/1.0",
                    reasons=("equation_domain_restrictions_not_fully_modeled",))
            left_text, right_text = equation.split("=", 1)
            left, right = _parse(left_text), _parse(right_text)
            symbols = sorted(left.free_symbols | right.free_symbols, key=str)
            if data.get("variable"):
                symbol = sp.Symbol(str(data["variable"]), real=True)
                if symbol not in symbols:
                    raise ValueError("declared_variable_not_in_equation")
            elif len(symbols) == 1:
                symbol = symbols[0]
            else:
                raise ValueError("single_variable_required")
            domain = sp.S.Complexes if data.get("domain") == "complex" else sp.S.Reals
            expected = sp.solveset(sp.Eq(left, right), symbol, domain=domain)
            expected_type = type(expected).__name__
            supported_set_types = {"FiniteSet", "ImageSet", "Union", "Intersection", "EmptySet", "Reals", "Interval", "Complement"}
            if expected_type not in supported_set_types:
                return VerificationResult("unknown", "sympy-independent-equation-set/1.1",
                    ("parse_original_relation", "solve_original_relation_independently"),
                    ("solution_set_type_out_of_verifier_scope",), {"expected_set_type": expected_type})
            checks = ("parse_original_relation", "solve_original_relation_independently", "compare_exact_solution_sets")
            if isinstance(expected, sp.FiniteSet):
                candidates = result.get("solutions")
                if not isinstance(candidates, list):
                    raise ValueError("solver_solution_list_missing")
                candidate_set = sp.FiniteSet(*[_parse(str(item)) for item in candidates])
                same = expected == candidate_set
                candidate_set = sp.sstr(candidate_set)
            else:
                # Infinite sets are compared in SymPy's canonical set representation;
                # arbitrary ConditionSet/undecidable descriptions remain UNKNOWN.
                candidate_text = result.get("solution_set")
                candidate_type = result.get("set_type")
                same = (isinstance(candidate_text, str) and len(candidate_text) <= 3500
                        and candidate_text == sp.sstr(expected) and candidate_type == expected_type)
                candidate_set = candidate_text
            if same:
                return VerificationResult("pass", "sympy-independent-equation-set/1.1", checks,
                    evidence={"expected": sp.sstr(expected), "candidate": candidate_set,
                             "set_type": expected_type, "domain": "Reals"})
            return VerificationResult("fail", "sympy-independent-equation-set/1.1", checks,
                ("solution_set_mismatch",), {"expected": sp.sstr(expected), "candidate": candidate_set,
                                              "set_type": expected_type})

        if operation in {"symbolic.simplify", "symbolic.expand", "symbolic.factor", "symbolic.cancel"}:
            original = _parse(data["expression"])
            candidate = _parse(result["exact"])
            if _has_domain_sensitive_syntax(data["expression"]):
                symbols = sorted(original.free_symbols | candidate.free_symbols, key=lambda item: str(item))
                from .advanced_math import parse_expr_safe_with_domain
                original, expected_domain_constraints = parse_expr_safe_with_domain(data["expression"])
                candidate, candidate_domain_constraints = parse_expr_safe_with_domain(result["exact"])
                original_num, original_den = sp.fraction(sp.together(original))
                candidate_num, candidate_den = sp.fraction(sp.together(candidate))
                try:
                    all_polynomial = all(
                        item.is_polynomial(*symbols) for item in
                        (original_num, original_den, candidate_num, candidate_den)
                    )
                except Exception:
                    all_polynomial = False
                if not all_polynomial:
                    return VerificationResult("unknown", "sympy-rational-domain-residual/1.1",
                        reasons=("rational_expression_not_polynomially_bounded",))
                domain_constraints = expected_domain_constraints
                if result.get("domain_constraints") != domain_constraints:
                    return VerificationResult("fail", "sympy-rational-domain-residual/1.1",
                        ("recompute_original_domain_exclusions", "check_returned_domain_constraints"),
                        ("original_domain_constraints_missing_or_tampered",),
                        {"expected_domain_constraints": domain_constraints,
                         "reported_domain_constraints": result.get("domain_constraints")})
                domain_symbols = sorted(original.free_symbols | candidate.free_symbols, key=str)
                original_exclusions = _domain_constraint_factors(domain_constraints, domain_symbols)
                candidate_exclusions = _domain_constraint_factors(candidate_domain_constraints, domain_symbols)
                if original_exclusions is None or candidate_exclusions is None:
                    return VerificationResult("unknown", "sympy-rational-domain-residual/1.2",
                        reasons=("domain_exclusion_factorization_out_of_scope",))
                if not candidate_exclusions.issubset(original_exclusions):
                    return VerificationResult("fail", "sympy-rational-domain-residual/1.2",
                        ("compare_original_and_candidate_domain_exclusions",),
                        ("candidate_introduces_new_domain_exclusions",),
                        {"original_domain_factors": sorted(original_exclusions),
                         "candidate_domain_factors": sorted(candidate_exclusions),
                         "original_domain_constraints": domain_constraints,
                         "candidate_domain_constraints": candidate_domain_constraints})
                residual = sp.cancel(original - candidate)
                ok = residual == 0
                return VerificationResult("pass" if ok else "fail", "sympy-rational-domain-residual/1.2",
                    ("parse_original_rational_expression", "parse_candidate_expression",
                     "recompute_original_domain_exclusions", "compare_candidate_domain_exclusions",
                     "exact_rational_residual_zero"),
                    () if ok else ("nonzero_rational_residual",),
                    {"residual": sp.sstr(residual), "domain_constraints": domain_constraints,
                     "equivalence_scope": "all_points_in_original_domain"})
            if not original.is_polynomial(*sorted(original.free_symbols, key=str)) or not candidate.is_polynomial(*sorted(candidate.free_symbols, key=str)):
                return VerificationResult("unknown", "sympy-symbolic-residual/1.1",
                    reasons=("non_polynomial_symbolic_identity_out_of_scope",))
            residual = sp.simplify(original - candidate)
            checks = ("parse_original_expression", "parse_candidate_expression", "polynomial_residual_zero")
            return VerificationResult("pass" if residual == 0 else "fail", "sympy-symbolic-residual/1.1",
                checks, () if residual == 0 else ("nonzero_symbolic_residual",),
                {"residual": str(residual)})

        if operation == "calculus.derivative":
            if _has_domain_sensitive_syntax(data["expression"]):
                return VerificationResult("unknown", "sympy-derivative-residual/1.1",
                    reasons=("derivative_domain_restrictions_not_fully_modeled",))
            original = _parse(data["expression"])
            variable_name = str(data["variable"])
            if not re.fullmatch(r"[A-Za-z]{1,3}", variable_name):
                raise ValueError("declared_variable_invalid")
            variable = next((item for item in original.free_symbols if str(item) == variable_name), sp.Symbol(variable_name, real=True))
            candidate = _parse(result["exact"])
            order = int(data.get("order", 1))
            if not 1 <= order <= 8:
                raise ValueError("derivative_order_out_of_verifier_scope")
            safe_entire_functions = {sp.exp, sp.sin, sp.cos, sp.sinh, sp.cosh, sp.erf}
            expressions = (original, candidate)
            if any(sp.count_ops(item, visual=False) > 260 for item in expressions):
                return VerificationResult("unknown", "sympy-derivative-residual/1.1",
                    reasons=("derivative_expression_complexity_out_of_scope",))
            if any(func.func not in safe_entire_functions for item in expressions for func in item.atoms(sp.Function)):
                if not all(item.is_polynomial(*sorted(item.free_symbols, key=str)) for item in expressions):
                    return VerificationResult("unknown", "sympy-derivative-residual/1.1",
                        reasons=("derivative_function_domain_out_of_scope",))
            residual = sp.simplify(sp.diff(original, variable, order) - candidate)
            checks = ("recompute_derivative_independently", "bounded_entire_function_scope", "symbolic_residual_zero")
            return VerificationResult("pass" if residual == 0 else "fail", "sympy-derivative-residual/1.1",
                checks, () if residual == 0 else ("derivative_residual_nonzero",), {"residual": str(residual)})

        if operation == "calculus.integral" and result.get("integral_type") == "definite":
            if _has_domain_sensitive_syntax(data["expression"]):
                return VerificationResult("unknown", "sympy-definite-integral-residual/1.0",
                    reasons=("definite_integral_domain_restrictions_not_fully_modeled",))
            original = _parse(data["expression"])
            variable_name = str(data["variable"])
            if not re.fullmatch(r"[A-Za-z]{1,3}", variable_name) or "lower" not in data or "upper" not in data:
                raise ValueError("definite_integral_input_shape_invalid")
            variable = next((item for item in original.free_symbols if str(item) == variable_name), sp.Symbol(variable_name, real=True))
            lower, upper = _parse(str(data["lower"])), _parse(str(data["upper"]))
            if lower.free_symbols or upper.free_symbols or lower.is_real is not True or upper.is_real is not True:
                return VerificationResult("unknown", "sympy-definite-integral-residual/1.0",
                    reasons=("definite_integral_bounds_not_finite_real_constants",))
            if not original.is_polynomial(variable) or any(not coefficient.is_Rational for coefficient in sp.Poly(original, variable).all_coeffs()):
                return VerificationResult("unknown", "sympy-definite-integral-residual/1.0",
                    reasons=("definite_integral_verifier_requires_rational_polynomial",))
            candidate = _parse(result["exact"])
            primitive = sp.integrate(original, variable)
            expected = sp.simplify(primitive.subs(variable, upper) - primitive.subs(variable, lower))
            residual = sp.simplify(expected - candidate)
            checks = ("reconstruct_rational_polynomial", "independent_exact_antiderivative",
                      "evaluate_at_both_bounds", "exact_definite_integral_residual_zero")
            return VerificationResult("pass" if residual == 0 else "fail", "sympy-definite-integral-residual/1.0",
                checks, () if residual == 0 else ("definite_integral_value_mismatch",),
                {"expected": sp.sstr(expected), "candidate": sp.sstr(candidate), "residual": sp.sstr(residual)})

        if operation == "calculus.integral" and result.get("integral_type") == "indefinite":
            if _has_domain_sensitive_syntax(data["expression"]):
                return VerificationResult("unknown", "sympy-antiderivative-residual/1.1",
                    reasons=("integral_domain_restrictions_not_fully_modeled",))
            original = _parse(data["expression"])
            variable_name = str(data["variable"])
            if not re.fullmatch(r"[A-Za-z]{1,3}", variable_name):
                raise ValueError("declared_variable_invalid")
            variable = next((item for item in original.free_symbols if str(item) == variable_name), sp.Symbol(variable_name, real=True))
            candidate = _parse(result["exact"])
            if result.get("evaluation_complete") is not True:
                return VerificationResult("unknown", "sympy-antiderivative-residual/1.1",
                    reasons=("solver_reports_incomplete_antiderivative",))
            safe_entire_functions = {sp.exp, sp.sin, sp.cos, sp.sinh, sp.cosh, sp.erf}
            expressions = (original, candidate)
            if any(sp.count_ops(item, visual=False) > 260 for item in expressions):
                return VerificationResult("unknown", "sympy-antiderivative-residual/1.1",
                    reasons=("antiderivative_expression_complexity_out_of_scope",))
            if any(func.func not in safe_entire_functions for item in expressions for func in item.atoms(sp.Function)):
                if not all(item.is_polynomial(*sorted(item.free_symbols, key=str)) for item in expressions):
                    return VerificationResult("unknown", "sympy-antiderivative-residual/1.1",
                        reasons=("antiderivative_function_domain_out_of_scope",))
            residual = sp.simplify(sp.diff(candidate, variable) - original)
            checks = ("differentiate_returned_antiderivative", "bounded_entire_function_scope", "compare_to_original_integrand")
            return VerificationResult("pass" if residual == 0 else "fail", "sympy-antiderivative-residual/1.1",
                checks, () if residual == 0 else ("antiderivative_residual_nonzero",), {"residual": str(residual)})

        return VerificationResult("unknown", "verifier-router/1.0",
            reasons=("no_independent_verifier_for_operation",))
    except Exception as exc:
        # Do not include raw submitted text or parser internals in public output.
        return VerificationResult("unknown", "verifier-router/1.0",
            reasons=(type(exc).__name__ + ":verification_out_of_scope",))
