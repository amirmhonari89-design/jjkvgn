"""Independent verifier coverage for the remaining FAHMYAR operations.

The verifiers intentionally use bounded, explicit checks. Unsupported symbolic
sets, singularities, non-convergent numerical cases, and malformed outputs return
UNKNOWN rather than being promoted to PASS.
"""
from __future__ import annotations

from fractions import Fraction
import math
import re
from typing import Any

from .verification import VerificationResult


SUPPORTED_OPERATIONS = frozenset({
    "algebra.polynomial.solve",
    "complex.modulus",
    "multivariable.critical_points",
    "numerical.adaptive_simpson_integral",
    "numerical.bisection",
    "numerical.linear_solve",
    "numerical.newton",
    "numerical.newton_system",
    "numerical.rk4_ivp",
    "numerical.simpson_integral",
    "numerical.trapezoid_integral",
    "statistics.mean_t_interval",
    "statistics.mean_z_interval",
    "statistics.one_sample_t_test",
    "statistics.one_sample_z_test",
    "statistics.proportion_wilson_interval",
    "statistics.welch_t_test",
    "visualization.sample_function_2d",
})

VERIFIER_ID = "independent-recomputation-and-invariants/1.0"


def _unknown(reason: str, evidence: dict[str, Any] | None = None) -> VerificationResult:
    return VerificationResult("unknown", VERIFIER_ID, reasons=(reason,), evidence=evidence)


def _decision(ok: bool, checks: tuple[str, ...], evidence: dict[str, Any], reason: str) -> VerificationResult:
    return VerificationResult(
        "pass" if ok else "fail", VERIFIER_ID, checks,
        () if ok else (reason,), evidence,
    )


def _sym(value: Any):
    from .advanced_math import parse_expr_safe
    if not isinstance(value, str) or not value.strip() or len(value) > 1000:
        raise ValueError("symbolic_text_out_of_scope")
    return parse_expr_safe(value)


def _num(value: Any) -> float:
    if isinstance(value, bool) or value is None:
        raise ValueError("invalid_numeric_value")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("non_finite_numeric_value")
    return result


def _int(value: Any, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError("integer_out_of_scope")
    return value


def _bound_num(value: Any) -> float:
    """Read a finite symbolic numeric bound such as 0.5 or pi."""
    expression = _sym(str(value))
    if expression.free_symbols:
        raise ValueError("bound_has_free_symbols")
    return _real_value(expression)


def _close(actual: Any, expected: Any, *, rel: float = 2e-9, abs_: float = 2e-10) -> bool:
    try:
        a, b = _num(actual), _num(expected)
        return math.isclose(a, b, rel_tol=rel, abs_tol=abs_)
    except Exception:
        return False


def _fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _parse_fraction(value: Any) -> Fraction:
    if isinstance(value, bool) or isinstance(value, float) or value is None:
        raise ValueError("invalid_fraction_input")
    if isinstance(value, int):
        return Fraction(value)
    if not isinstance(value, str) or len(value) > 100:
        raise ValueError("invalid_fraction_input")
    return Fraction(value.strip())


def _real_value(expr, substitutions: dict[Any, Any] | None = None) -> float:
    import sympy as sp
    substitutions = substitutions or {}
    value = sp.N(expr.subs(substitutions), 40)
    if value.is_real is not True or value.is_finite is not True:
        raise ValueError("non_real_or_non_finite_evaluation")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non_finite_evaluation")
    return number


def _verify_polynomial_solve(data: dict[str, Any], result: dict[str, Any]) -> VerificationResult:
    import sympy as sp
    equation = data.get("equation")
    if not isinstance(equation, str) or equation.count("=") != 1:
        raise ValueError("polynomial_equation_shape_invalid")
    left_text, right_text = equation.split("=", 1)
    left, right = _sym(left_text), _sym(right_text)
    symbols = sorted(left.free_symbols | right.free_symbols, key=lambda item: str(item))
    if len(symbols) != 1:
        return _unknown("polynomial_solver_verification_requires_one_variable")
    variable = symbols[0]
    poly = sp.Poly(sp.expand(left - right), variable)
    if poly.degree() not in {1, 2} or not all(coef.is_Rational for coef in poly.all_coeffs()):
        return _unknown("polynomial_degree_or_coefficient_out_of_scope")
    # The polynomial solver reports real or complex roots; rebuild the
    # indeterminate without a real-only assumption for the independent solve.
    complex_variable = sp.Symbol(str(variable))
    complex_equation = (left-right).subs(variable, complex_variable)
    expected = sp.solve(sp.Eq(complex_equation, 0), complex_variable)
    roots = result.get("roots")
    if not isinstance(roots, list) or len(roots) > 2:
        raise ValueError("reported_root_list_missing_or_out_of_scope")

    def parse_reported_root(value: Any):
        if not isinstance(value, str) or len(value) > 160:
            raise ValueError("reported_root_text_out_of_scope")
        text = value.replace("√(", "sqrt(")
        text = re.sub(r"(?<=\d)i\b", "*I", text)
        return _sym(text)

    parsed = [parse_reported_root(item) for item in roots]
    candidate = sp.FiniteSet(*parsed)
    expected_set = sp.FiniteSet(*expected)
    discriminant = sp.discriminant(poly.as_expr(), variable) if poly.degree() == 2 else None
    discriminant_ok = (discriminant is None or result.get("discriminant") == sp.sstr(discriminant))
    polynomial_form_ok = False
    if isinstance(result.get("polynomial_form"), str):
        try:
            polynomial_form_ok = sp.expand(_sym(result["polynomial_form"]) - (left-right)) == 0
        except Exception:
            polynomial_form_ok = False
    approximate_ok = True
    approximate_roots = result.get("approximate_roots")
    if approximate_roots is not None:
        approximate_ok = isinstance(approximate_roots, list) and len(approximate_roots) == len(expected)
        if approximate_ok:
            expected_approx = sorted((complex(sp.N(item, 40)) for item in expected), key=lambda value: (value.real, value.imag))
            reported_approx = []
            try:
                reported_approx = [complex(float(item)) for item in approximate_roots]
            except (TypeError, ValueError, OverflowError):
                approximate_ok = False
            if approximate_ok:
                approximate_ok = all(
                    math.isclose(a.real, b.real, rel_tol=2e-10, abs_tol=2e-11)
                    and math.isclose(a.imag, b.imag, rel_tol=2e-10, abs_tol=2e-11)
                    for a, b in zip(sorted(reported_approx, key=lambda value: (value.real, value.imag)), expected_approx)
                )
    ok = (candidate == expected_set and result.get("variable") == str(variable)
          and discriminant_ok and polynomial_form_ok and approximate_ok)
    return _decision(ok,
        ("original_equation_reconstruction", "independent_polynomial_root_set", "exact_root_set_comparison",
         "discriminant_invariant", "polynomial_reconstruction", "approximation_crosscheck"),
        {"expected_roots": [sp.sstr(item) for item in expected], "reported_roots": roots,
         "polynomial_degree": poly.degree(), "discriminant_match": discriminant_ok,
         "polynomial_form_match": polynomial_form_ok, "approximate_roots_match": approximate_ok},
        "polynomial_solution_set_mismatch")


def _verify_complex_modulus(data: dict[str, Any], result: dict[str, Any]) -> VerificationResult:
    value = data.get("value")
    if not isinstance(value, dict) or set(value) != {"real", "imaginary"}:
        raise ValueError("complex_input_shape_invalid")
    real = _parse_fraction(value["real"])
    imaginary = _parse_fraction(value["imaginary"])
    radicand = real * real + imaginary * imaginary
    nroot, droot = math.isqrt(radicand.numerator), math.isqrt(radicand.denominator)
    is_square = nroot * nroot == radicand.numerator and droot * droot == radicand.denominator
    expected_exact = _fraction_text(Fraction(nroot, droot)) if is_square else f"√({_fraction_text(radicand)})"
    approximate = math.sqrt(float(radicand))
    ok = (
        result.get("radicand") == _fraction_text(radicand)
        and result.get("exact") == expected_exact
        and _close(result.get("decimal_approximation"), approximate, rel=1e-12, abs_=1e-14)
    )
    return _decision(ok,
        ("exact_rational_modulus_squared", "perfect_square_radical_normalization", "decimal_approximation_crosscheck"),
        {"expected_radicand": _fraction_text(radicand), "expected_exact": expected_exact,
         "expected_decimal": approximate}, "complex_modulus_mismatch")


def _verify_critical_points(data: dict[str, Any], result: dict[str, Any]) -> VerificationResult:
    import sympy as sp
    expression = _sym(data.get("expression"))
    names = data.get("variables")
    if not isinstance(names, list) or not 1 <= len(names) <= 3 or len(set(names)) != len(names):
        raise ValueError("critical_point_variable_list_invalid")
    symbols = []
    for name in names:
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,15}", name):
            raise ValueError("critical_point_variable_name_invalid")
        match = next((symbol for symbol in expression.free_symbols if str(symbol) == name), None)
        symbols.append(match or sp.Symbol(name, real=True))
    if expression.free_symbols - set(symbols):
        return _unknown("critical_point_expression_has_unlisted_symbols")
    gradients = [sp.diff(expression, symbol) for symbol in symbols]
    expected_solutions = sp.solve(gradients, symbols, dict=True, simplify=False)
    if len(expected_solutions) > 40 or any(not all(symbol in item for symbol in symbols) for item in expected_solutions):
        return _unknown("critical_point_solution_set_not_finite_or_complete")
    reported = result.get("critical_points")
    if not isinstance(reported, list):
        raise ValueError("critical_point_result_shape_invalid")
    if result.get("count") != len(reported):
        return _decision(False, ("critical_point_count_consistency",),
                         {"reported_count": result.get("count"), "actual_list_count": len(reported)},
                         "critical_point_count_mismatch")
    hessian = sp.hessian(expression, symbols)
    unmatched = list(expected_solutions)
    point_checks = []
    for entry in reported:
        if not isinstance(entry, dict) or not isinstance(entry.get("point"), dict):
            raise ValueError("critical_point_entry_invalid")
        point_map = entry["point"]
        if set(point_map) != set(names):
            raise ValueError("critical_point_coordinate_shape_invalid")
        substitutions = {symbol: _sym(str(point_map[name])) for name, symbol in zip(names, symbols)}
        if any(sp.simplify(grad.subs(substitutions)) != 0 for grad in gradients):
            point_checks.append(False)
            continue
        match_index = next((i for i, item in enumerate(unmatched)
                            if all(sp.simplify(item[symbol] - substitutions[symbol]) == 0 for symbol in symbols)), None)
        if match_index is None:
            point_checks.append(False)
            continue
        unmatched.pop(match_index)
        expected_hessian = hessian.subs(substitutions)
        raw_hessian = entry.get("hessian")
        if not isinstance(raw_hessian, list) or len(raw_hessian) != len(symbols):
            point_checks.append(False)
            continue
        try:
            candidate_hessian = sp.Matrix([[_sym(str(cell)) for cell in row] for row in raw_hessian])
            hessian_ok = candidate_hessian.shape == expected_hessian.shape and all(
                sp.simplify(candidate_hessian[i, j] - expected_hessian[i, j]) == 0
                for i in range(expected_hessian.rows) for j in range(expected_hessian.cols)
            )
        except Exception:
            hessian_ok = False
        point_checks.append(hessian_ok)
    ok = not unmatched and all(point_checks) and len(reported) == len(expected_solutions) and result.get("classification") == "hessian_reported_only"
    return _decision(ok,
        ("independent_stationary_equation_recomputation", "critical_point_completeness", "gradient_zero_at_each_point", "hessian_entry_recomputation"),
        {"expected_count": len(expected_solutions), "reported_count": len(reported),
         "unmatched_expected_points": len(unmatched), "hessian_checks": point_checks},
        "critical_point_or_hessian_mismatch")


def _verify_numeric_root(operation: str, data: dict[str, Any], result: dict[str, Any]) -> VerificationResult:
    import sympy as sp
    from .advanced_math import parse_expr_safe
    from .phase_d import _symbol
    variable = _symbol(data.get("variable"))
    expression = parse_expr_safe(data.get("expression"))
    if expression.free_symbols - {variable}:
        return _unknown("numeric_root_has_unlisted_variables")
    root = _num(result.get("root_approx"))
    tolerance = _num(data.get("tolerance", "1e-10"))
    if not 1e-14 <= tolerance <= 0.1:
        raise ValueError("numeric_root_tolerance_out_of_scope")
    fx = _real_value(expression, {variable: sp.Float(root, 40)})
    reported_residual = _num(result.get("residual"))
    residual_matches = math.isclose(reported_residual, fx, rel_tol=3e-5, abs_tol=3e-8)
    checks = ["original_function_evaluation_at_reported_root", "reported_residual_consistency"]
    ok = residual_matches and math.isfinite(root)
    if operation == "numerical.newton":
        ok = ok and abs(fx) <= max(tolerance * 1.05, 1e-12)
    evidence: dict[str, Any] = {"root": root, "recomputed_residual": fx,
                                "reported_residual": reported_residual, "tolerance": tolerance}
    if operation == "numerical.bisection":
        bracket = result.get("bracket")
        if not isinstance(bracket, list) or len(bracket) != 2:
            raise ValueError("bisection_bracket_missing")
        lower, upper = _num(bracket[0]), _num(bracket[1])
        if lower > upper or root < lower - tolerance or root > upper + tolerance:
            ok = False
        f_lower = _real_value(expression, {variable: sp.Float(lower, 40)})
        f_upper = _real_value(expression, {variable: sp.Float(upper, 40)})
        bracketed = f_lower == 0 or f_upper == 0 or f_lower * f_upper <= 0
        width_ok = (upper - lower) / 2 <= tolerance * 1.05
        ok = ok and bracketed and (width_ok or abs(fx) <= tolerance * 1.05)
        checks.extend(("bisection_root_inside_returned_bracket", "bracket_sign_change_or_endpoint_root", "stopping_condition_consistency"))
        evidence.update({"bracket": [lower, upper], "endpoint_values": [f_lower, f_upper], "bracketed": bracketed, "half_width": (upper-lower)/2})
    else:
        derivative = sp.diff(expression, variable)
        derivative_at_root = _real_value(derivative, {variable: sp.Float(root, 40)})
        ok = ok and result.get("method") == "newton" and math.isfinite(derivative_at_root)
        checks.append("newton_method_and_finite_local_derivative")
        evidence["derivative_at_root"] = derivative_at_root
    iterations = result.get("iterations")
    max_iterations = data.get("max_iterations", 80 if operation == "numerical.bisection" else 80)
    ok = ok and isinstance(iterations, int) and not isinstance(iterations, bool) and 0 <= iterations <= max_iterations
    checks.append("iteration_count_bounds")
    return _decision(bool(ok), tuple(checks), evidence, "numerical_root_result_mismatch")


def _lambdified_real(expression, variable):
    import sympy as sp
    fn = sp.lambdify(variable, expression, modules=["math"])
    def evaluate(x: float) -> float:
        value = float(fn(x))
        if not math.isfinite(value):
            raise ValueError("non_finite_integrand")
        return value
    return evaluate


def _composite_integral(fn, lower: float, upper: float, n: int, method: str) -> float:
    h = (upper - lower) / n
    values = [fn(lower + i*h) for i in range(n+1)]
    if method == "simpson":
        return h/3 * (values[0] + values[-1] + 4*sum(values[1:-1:2]) + 2*sum(values[2:-1:2]))
    return h * (0.5*values[0] + sum(values[1:-1]) + 0.5*values[-1])


def _verify_composite_integral(operation: str, data: dict[str, Any], result: dict[str, Any]) -> VerificationResult:
    import sympy as sp
    from .phase_d import _symbol
    variable = _symbol(data.get("variable"))
    expression = _sym(data.get("expression"))
    if expression.free_symbols - {variable}:
        return _unknown("integrand_has_unlisted_variables")
    lower, upper = _bound_num(data.get("lower")), _bound_num(data.get("upper"))
    n_used = _int(result.get("subintervals_used"), 4, 4096)
    if n_used % 2:
        raise ValueError("reported_subinterval_count_invalid")
    method = "simpson" if operation == "numerical.simpson_integral" else "trapezoid"
    if result.get("method") != ("composite_simpson" if method == "simpson" else "composite_trapezoid"):
        raise ValueError("quadrature_method_label_mismatch")
    fn = _lambdified_real(expression, variable)
    coarse = _composite_integral(fn, lower, upper, n_used//2, method)
    fine = _composite_integral(fn, lower, upper, n_used, method)
    denominator = 15.0 if method == "simpson" else 3.0
    expected_error = abs(fine-coarse)/denominator
    reported_value = _num(result.get("value_approx"))
    reported_error = _num(result.get("estimated_error"))
    lower_exact, upper_exact = _sym(str(data.get("lower"))), _sym(str(data.get("upper")))
    exact = sp.integrate(expression, (variable, lower_exact, upper_exact))
    if exact.has(sp.Integral) or exact.is_real is not True or exact.is_finite is not True:
        return _unknown("integral_exact_or_finite_reference_unavailable")
    exact_value = _real_value(exact)
    allowed_error = max(2.5*expected_error, 2e-10*max(1.0, abs(exact_value)))
    ok = (
        math.isclose(_num(result.get("bounds")[0]), lower, rel_tol=1e-12, abs_tol=1e-12)
        and math.isclose(_num(result.get("bounds")[1]), upper, rel_tol=1e-12, abs_tol=1e-12)
        and math.isclose(reported_error, expected_error, rel_tol=5e-5, abs_tol=2e-12)
        and abs(reported_value-exact_value) <= allowed_error
    )
    return _decision(ok,
        ("independent_exact_integral_reference", "composite_grid_reconstruction", "error_estimate_recomputation", "reported_bounds_and_method"),
        {"reference_integral": exact_value, "reported_value": reported_value,
         "expected_error_estimate": expected_error, "reported_error_estimate": reported_error,
         "allowed_value_error": allowed_error}, "numerical_integral_result_mismatch")


def _verify_adaptive_integral(data: dict[str, Any], result: dict[str, Any]) -> VerificationResult:
    import sympy as sp
    from .phase_d import _symbol
    variable = _symbol(data.get("variable"))
    expression = _sym(data.get("expression"))
    if expression.free_symbols - {variable}:
        return _unknown("integrand_has_unlisted_variables")
    lower, upper = _bound_num(data.get("lower")), _bound_num(data.get("upper"))
    if lower == upper:
        raise ValueError("adaptive_integral_degenerate_interval")
    tolerance = _num(data.get("tolerance", "1e-9"))
    reported = _num(result.get("value_approx"))
    estimated = _num(result.get("estimated_absolute_error"))
    if result.get("converged") is not True or result.get("method") != "adaptive_simpson_recursive":
        raise ValueError("adaptive_integral_convergence_flag_invalid")
    lower_exact, upper_exact = _sym(str(data.get("lower"))), _sym(str(data.get("upper")))
    exact = sp.integrate(expression, (variable, lower_exact, upper_exact))
    if exact.has(sp.Integral) or exact.is_real is not True or exact.is_finite is not True:
        return _unknown("adaptive_integral_reference_unavailable")
    reference = _real_value(exact)
    allowed = max(2.5*tolerance, 1e-11*max(1.0, abs(reference)))
    ok = estimated >= 0 and estimated <= tolerance*1.001 and abs(reported-reference) <= allowed
    return _decision(ok,
        ("independent_exact_integral_reference", "adaptive_error_budget_check", "convergence_and_method_flags"),
        {"reference_integral": reference, "reported_value": reported,
         "estimated_absolute_error": estimated, "requested_tolerance": tolerance,
         "allowed_value_error": allowed}, "adaptive_simpson_result_mismatch")


def _verify_linear_solve(data: dict[str, Any], result: dict[str, Any]) -> VerificationResult:
    import sympy as sp
    raw_matrix, raw_vector = data.get("matrix"), data.get("vector")
    if not isinstance(raw_matrix, list) or not isinstance(raw_vector, list) or len(raw_matrix) != len(raw_vector):
        raise ValueError("linear_system_input_shape_invalid")
    matrix = sp.Matrix(raw_matrix)
    vector = sp.Matrix(raw_vector)
    if matrix.rows != matrix.cols or matrix.det() == 0:
        return _unknown("linear_system_singular_or_non_square")
    candidate_values = result.get("solution_approx")
    if not isinstance(candidate_values, list) or len(candidate_values) != matrix.cols:
        raise ValueError("linear_solution_shape_invalid")
    candidate = sp.Matrix([sp.Float(_num(item), 30) for item in candidate_values])
    residual = matrix.evalf(40)*candidate - vector.evalf(40)
    residual_inf = max(abs(float(item)) for item in residual)
    reported_residual = _num(result.get("residual_inf"))
    exact_solution = matrix.LUsolve(vector)
    exact_values = [float(sp.N(item, 30)) for item in exact_solution]
    solution_ok = all(math.isclose(_num(candidate_values[i]), exact_values[i], rel_tol=2e-9, abs_tol=2e-10) for i in range(matrix.cols))
    ok = solution_ok and residual_inf <= 2e-8 and math.isclose(reported_residual, residual_inf, rel_tol=4e-5, abs_tol=2e-10)
    return _decision(ok,
        ("independent_exact_linear_system_solution", "A_x_minus_b_residual", "reported_residual_consistency"),
        {"exact_solution": exact_values, "reported_solution": [_num(v) for v in candidate_values],
         "recomputed_residual_inf": residual_inf, "reported_residual_inf": reported_residual},
        "linear_solve_result_mismatch")


def _verify_newton_system(data: dict[str, Any], result: dict[str, Any]) -> VerificationResult:
    import sympy as sp
    names = data.get("variables")
    equations = data.get("equations")
    if not isinstance(names, list) or not isinstance(equations, list) or len(names) not in {2, 3} or len(equations) != len(names):
        raise ValueError("newton_system_input_shape_invalid")
    symbols = [sp.Symbol(str(name), real=True) for name in names]
    expressions = [_sym(item) for item in equations]
    if any(expr.free_symbols - set(symbols) for expr in expressions):
        return _unknown("newton_system_has_unlisted_symbols")
    solution = result.get("solution_approx")
    if not isinstance(solution, dict) or set(solution) != set(names):
        raise ValueError("newton_system_solution_shape_invalid")
    substitutions = {symbol: sp.Float(_num(solution[name]), 40) for name, symbol in zip(names, symbols)}
    residuals = [_real_value(expr, substitutions) for expr in expressions]
    residual_inf = max(abs(value) for value in residuals)
    tolerance = _num(data.get("tolerance", "1e-9"))
    reported = _num(result.get("residual_inf_norm"))
    ok = residual_inf <= tolerance*1.05 and math.isclose(reported, residual_inf, rel_tol=5e-5, abs_tol=2e-10)
    return _decision(ok,
        ("original_nonlinear_system_reconstruction", "independent_substitution_residual", "reported_residual_norm_consistency"),
        {"residuals": residuals, "recomputed_inf_norm": residual_inf,
         "reported_inf_norm": reported, "tolerance": tolerance}, "newton_system_residual_mismatch")


def _verify_rk4(data: dict[str, Any], result: dict[str, Any]) -> VerificationResult:
    import mpmath as mp
    import sympy as sp
    from .phase_d import _symbol
    x_symbol, y_symbol = _symbol(data.get("independent")), _symbol(data.get("dependent"))
    if x_symbol == y_symbol:
        raise ValueError("rk4_variable_collision")
    rhs = _sym(data.get("rhs"))
    if rhs.free_symbols - {x_symbol, y_symbol}:
        return _unknown("rk4_rhs_has_unlisted_symbols")
    x0, y0, x_end = _num(data.get("x0")), _num(data.get("y0")), _num(data.get("x_end"))
    steps = _int(data.get("steps"), 1, 1200)
    trajectory = result.get("trajectory_sample")
    if not isinstance(trajectory, list) or len(trajectory) < 2 or len(trajectory) > 81:
        raise ValueError("rk4_trajectory_shape_invalid")
    if result.get("method") != "classical_rk4" or result.get("steps") != steps or not _close(result.get("x_end"), x_end):
        raise ValueError("rk4_method_or_endpoint_contract_invalid")
    points = [(_num(item[0]), _num(item[1])) for item in trajectory if isinstance(item, list) and len(item) == 2]
    if len(points) != len(trajectory) or not _close(points[0][0], x0) or not _close(points[0][1], y0) or not _close(points[-1][0], x_end):
        raise ValueError("rk4_trajectory_endpoint_invalid")
    if any(points[i][0] == points[i-1][0] for i in range(1, len(points))):
        raise ValueError("rk4_trajectory_abscissa_not_strict")
    fn = sp.lambdify((x_symbol, y_symbol), rhs, modules=["mpmath"])
    mp.mp.dps = 35
    try:
        reference = mp.odefun(lambda x, y: fn(x, y), x0, y0, tol=mp.mpf("1e-28"), degree=30)
        ref_end = float(reference(x_end))
        ref_points = [float(reference(x)) for x, _ in points[1:-1]]
    except Exception:
        return _unknown("independent_rk4_reference_solver_failed")
    h = abs((x_end-x0)/steps)
    if h > 0.25:
        return _unknown("rk4_step_size_outside_independent_verifier_scope")
    # The O(h^4) envelope allows for RK4's documented approximation while
    # still rejecting materially inconsistent or tampered trajectories.
    scale = max(1.0, abs(ref_end), *(abs(v) for v in ref_points))
    allowed = max(2e-10*scale, 2.0*(h**4)*scale)
    end_value = _num(result.get("y_end_approx"))
    trajectory_ok = all(abs(actual-expected) <= allowed for (_, actual), expected in zip(points[1:-1], ref_points))
    ok = abs(end_value-ref_end) <= allowed and abs(points[-1][1]-end_value) <= 2e-10*max(1.0, abs(end_value)) and trajectory_ok
    return _decision(ok,
        ("independent_mpmath_ode_reference", "rk4_endpoint_consistency", "sampled_trajectory_crosscheck"),
        {"reference_y_end": ref_end, "reported_y_end": end_value,
         "allowed_rk4_error_envelope": allowed, "sampled_points_checked": len(ref_points)},
        "rk4_trajectory_mismatch")


def _verify_statistics(operation: str, data: dict[str, Any], result: dict[str, Any]) -> VerificationResult:
    import mpmath as mp
    mp.mp.dps = 45

    def student_cdf(t: float, df: float) -> mp.mpf:
        t_mp, df_mp = mp.mpf(str(t)), mp.mpf(str(df))
        if t_mp == 0:
            return mp.mpf("0.5")
        x = df_mp/(df_mp+t_mp*t_mp)
        tail = mp.betainc(df_mp/2, mp.mpf("0.5"), 0, x, regularized=True)/2
        return tail if t_mp < 0 else 1-tail

    def student_quantile(probability: float, df: float) -> float:
        target = mp.mpf(str(probability)); lo, hi = mp.mpf("0"), mp.mpf("1")
        while student_cdf(float(hi), df) < target and hi < 1e7:
            hi *= 2
        for _ in range(150):
            mid = (lo+hi)/2
            if student_cdf(float(mid), df) < target:
                lo = mid
            else:
                hi = mid
        return float((lo+hi)/2)

    def z_critical(confidence: float) -> float:
        return float(mp.sqrt(2)*mp.erfinv(mp.mpf(str(confidence))))

    if operation == "statistics.mean_t_interval":
        mean = _num(data["sample_mean"]); sd = _num(data["sample_standard_deviation"])
        n = _int(data["sample_size"], 2, 10**7); confidence = _num(data["confidence"])
        df = n-1; critical = student_quantile((1+confidence)/2, df)
        margin = critical*sd/math.sqrt(n)
        expected = {"lower": mean-margin, "upper": mean+margin, "margin_of_error": margin, "t_critical": critical}
        checks = all(_close(result.get(key), value, rel=2e-8, abs_=2e-9) for key, value in expected.items()) and result.get("degrees_of_freedom") == df and _close(result.get("confidence"), confidence)
    elif operation == "statistics.mean_z_interval":
        mean = _num(data["sample_mean"]); sigma = _num(data["population_sigma"])
        n = _int(data["sample_size"], 1, 10**9); confidence = _num(data["confidence"])
        critical = 0.0 if sigma == 0 else z_critical(confidence); margin = critical*sigma/math.sqrt(n)
        expected = {"lower": mean-margin, "upper": mean+margin, "margin_of_error": margin, "z_critical": critical}
        checks = all(_close(result.get(key), value, rel=2e-9, abs_=2e-10) for key, value in expected.items()) and _close(result.get("confidence"), confidence)
    elif operation == "statistics.proportion_wilson_interval":
        n = _int(data["sample_size"], 1, 10**9); k = _int(data["successes"], 0, n); confidence = _num(data["confidence"])
        z = z_critical(confidence); p = k/n; z2=z*z; denom=1+z2/n
        center=(p+z2/(2*n))/denom
        half=z*math.sqrt(p*(1-p)/n+z2/(4*n*n))/denom
        expected={"lower":max(0.0,center-half),"upper":min(1.0,center+half),"sample_proportion":p,"z_critical":z}
        checks=all(_close(result.get(key),value,rel=2e-9,abs_=2e-10) for key,value in expected.items()) and _close(result.get("confidence"),confidence)
    elif operation == "statistics.one_sample_z_test":
        mean=_num(data["sample_mean"]); null=_num(data["hypothesized_mean"]); sigma=_num(data["population_sigma"])
        n=_int(data["sample_size"],1,10**9); alt=data["alternative"]
        z=(mean-null)/(sigma/math.sqrt(n)); cdf=float((1+mp.erf(mp.mpf(str(z))/mp.sqrt(2)))/2)
        p=2*min(cdf,1-cdf) if alt=="two-sided" else 1-cdf if alt=="greater" else cdf
        checks=_close(result.get("z_statistic"),z,rel=2e-9,abs_=2e-10) and _close(result.get("p_value_approx"),p,rel=2e-8,abs_=2e-10) and result.get("alternative")==alt
        expected={"z_statistic":z,"p_value":p}
    elif operation == "statistics.one_sample_t_test":
        mean=_num(data["sample_mean"]); null=_num(data["hypothesized_mean"]); sd=_num(data["sample_standard_deviation"])
        n=_int(data["sample_size"],2,10**7); alt=data["alternative"]
        df=n-1; t=(mean-null)/(sd/math.sqrt(n)); cdf=float(student_cdf(t,df))
        p=2*min(cdf,1-cdf) if alt=="two-sided" else 1-cdf if alt=="greater" else cdf
        checks=_close(result.get("t_statistic"),t,rel=2e-9,abs_=2e-10) and result.get("degrees_of_freedom")==df and _close(result.get("p_value_approx"),p,rel=2e-8,abs_=2e-10) and result.get("alternative")==alt
        expected={"t_statistic":t,"df":df,"p_value":p}
    elif operation == "statistics.welch_t_test":
        a=[_num(v) for v in data["sample_a"]]; b=[_num(v) for v in data["sample_b"]]; alt=data["alternative"]
        if len(a)<2 or len(b)<2:
            raise ValueError("welch_sample_size_invalid")
        ma,mb=math.fsum(a)/len(a),math.fsum(b)/len(b)
        va=sum((x-ma)**2 for x in a)/(len(a)-1); vb=sum((x-mb)**2 for x in b)/(len(b)-1)
        aa,bb=va/len(a),vb/len(b); se=math.sqrt(aa+bb)
        df=(aa+bb)**2/(aa*aa/(len(a)-1)+bb*bb/(len(b)-1)); t=(ma-mb)/se
        cdf=float(student_cdf(t,df)); p=2*min(cdf,1-cdf) if alt=="two-sided" else 1-cdf if alt=="greater" else cdf
        checks=(_close(result.get("mean_a"),ma) and _close(result.get("mean_b"),mb)
                and _close(result.get("t_statistic"),t,rel=2e-9,abs_=2e-10)
                and _close(result.get("degrees_of_freedom_approx"),df,rel=2e-8,abs_=2e-9)
                and _close(result.get("p_value_approx"),p,rel=2e-8,abs_=2e-10)
                and result.get("alternative")==alt)
        expected={"mean_a":ma,"mean_b":mb,"t_statistic":t,"df":df,"p_value":p}
    else:
        raise ValueError("unsupported_statistics_operation")
    return _decision(bool(checks),
        ("independent_statistical_formula_recomputation", "distribution_quantile_or_tail_probability", "reported_parameter_consistency"),
        {"expected": expected}, "statistical_inference_result_mismatch")


def _verify_visualization(data: dict[str, Any], result: dict[str, Any]) -> VerificationResult:
    import sympy as sp
    from decimal import Decimal, localcontext
    from .phase_d import _symbol
    variable = _symbol(data.get("variable"))
    expression = _sym(data.get("expression"))
    if expression.free_symbols - {variable}:
        return _unknown("visualization_expression_has_unlisted_symbols")
    lower, upper = Decimal(str(_bound_num(data["lower"]))), Decimal(str(_bound_num(data["upper"])))
    samples = _int(data.get("samples", 160), 20, 400)
    points = result.get("points")
    if not isinstance(points, list) or len(points) != samples+1:
        raise ValueError("visualization_sample_count_mismatch")
    valid_values=[]; point_checks=[]
    with localcontext() as ctx:
        ctx.prec=50
        for i, point in enumerate(points):
            x = lower+(upper-lower)*Decimal(i)/Decimal(samples)
            expected_x = format(x, ".16g")
            if not isinstance(point, dict) or not _close(point.get("x"), float(x), rel=1e-13, abs_=1e-13):
                point_checks.append(False); continue
            try:
                exact_x=sp.Rational(str(x))
                y_expr=expression.subs(variable, exact_x)
                y_num=sp.N(y_expr, 40)
                if y_num.is_real is not True or y_num.is_finite is not True:
                    expected_y=None
                else:
                    y_float=float(y_num)
                    expected_y=None if not math.isfinite(y_float) or abs(y_float)>1e6 else y_float
            except Exception:
                expected_y=None
            actual_y=point.get("y")
            if expected_y is None:
                point_ok=actual_y is None
            else:
                point_ok=_close(actual_y, expected_y, rel=2e-9, abs_=2e-10)
                if point_ok: valid_values.append(expected_y)
            point_checks.append(point_ok)
    valid_count=len(valid_values)
    y_range=result.get("y_range_observed")
    range_ok=(isinstance(y_range,list) and len(y_range)==2 and valid_values
              and _close(y_range[0],min(valid_values),rel=2e-9,abs_=2e-10)
              and _close(y_range[1],max(valid_values),rel=2e-9,abs_=2e-10))
    ok=(all(point_checks) and result.get("variable")==str(variable)
        and result.get("expression")==sp.sstr(expression)
        and result.get("valid_samples")==valid_count
        and result.get("requested_samples")==samples+1 and range_ok
        and result.get("method")=="bounded_server_side_sampling")
    return _decision(bool(ok),
        ("independent_symbolic_sample_recomputation", "grid_and_sample_count_validation", "undefined_sample_gap_validation", "observed_range_recomputation"),
        {"sample_count":len(points),"valid_samples":valid_count,"point_checks_passed":sum(point_checks),
         "observed_range": [min(valid_values),max(valid_values)] if valid_values else None},
        "visualization_sample_mismatch")


def verify_uncovered_math_operations(operation: str, data: dict[str, Any], output: dict[str, Any]) -> VerificationResult | None:
    """Verify one of the 18 operations previously lacking explicit coverage."""
    if operation not in SUPPORTED_OPERATIONS:
        return None
    if not isinstance(output, dict) or output.get("status") != "solved":
        return VerificationResult("not_run", VERIFIER_ID, reasons=("solver_did_not_solve",))
    result=output.get("result")
    if not isinstance(result,dict):
        return _unknown("result_shape_unavailable")
    try:
        if operation=="algebra.polynomial.solve": return _verify_polynomial_solve(data,result)
        if operation=="complex.modulus": return _verify_complex_modulus(data,result)
        if operation=="multivariable.critical_points": return _verify_critical_points(data,result)
        if operation in {"numerical.bisection","numerical.newton"}: return _verify_numeric_root(operation,data,result)
        if operation in {"numerical.simpson_integral","numerical.trapezoid_integral"}: return _verify_composite_integral(operation,data,result)
        if operation=="numerical.adaptive_simpson_integral": return _verify_adaptive_integral(data,result)
        if operation=="numerical.linear_solve": return _verify_linear_solve(data,result)
        if operation=="numerical.newton_system": return _verify_newton_system(data,result)
        if operation=="numerical.rk4_ivp": return _verify_rk4(data,result)
        if operation.startswith("statistics."): return _verify_statistics(operation,data,result)
        if operation=="visualization.sample_function_2d": return _verify_visualization(data,result)
    except Exception as exc:
        return _unknown(type(exc).__name__+":batch11_verification_out_of_scope")
    return None
