"""Reviewed semantic input contracts beyond required/optional key checks.

Only explicit, source-reviewed rules are marked implemented. Operations without
a rule remain NOT_IMPLEMENTED. This module validates input admissibility; it
does not claim the solver result is mathematically correct.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from math import gcd
from typing import Any
import re

from .contracts import get_operation_contract, load_operation_contract_registry


@dataclass(frozen=True)
class SemanticValidation:
    status: str
    errors: tuple[str, ...] = ()
    checks: tuple[str, ...] = ()


def _exact(value: Any) -> Fraction | None:
    if isinstance(value, bool) or isinstance(value, float) or value is None:
        return None
    if isinstance(value, int):
        return Fraction(value)
    if not isinstance(value, str) or len(value) > 120:
        return None
    text = value.strip()
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:/[+-]?\d+)?", text):
        return None
    try:
        if "/" in text:
            numerator, denominator = text.split("/", 1)
            if int(denominator) == 0:
                return None
            return Fraction(int(numerator), int(denominator))
        return Fraction(Decimal(text))
    except (ValueError, ArithmeticError):
        return None


def _integer(value: Any) -> int | None:
    number = _exact(value)
    return number.numerator if number is not None and number.denominator == 1 else None


# These rules were checked against the corresponding operation guards/kernels.
_RULES: dict[str, dict[str, str]] = {
    # Arithmetic / probability / counting
    "arithmetic.sqrt": {"value": "nonnegative_number"},
    "percentage.of": {"percent": "number", "value": "number"},
    "percentage.change": {"old": "nonzero_number", "new": "number"},
    "fraction.simplify": {"numerator": "integer", "denominator": "nonzero_integer"},
    "combinatorics.factorial": {"n": "integer_0_1000"},
    "combinatorics.permutation": {"n": "integer_0_1000", "r": "integer_0_1000"},
    "combinatorics.combination": {"n": "integer_0_1000", "r": "integer_0_1000"},
    "combinatorics.integer_partitions": {"n": "integer_0_500"},
    "probability.classical": {"favorable": "integer_nonnegative", "total": "integer_positive"},
    "probability.complement": {"p": "probability"},
    "probability.union": {"p_a": "probability", "p_b": "probability", "p_intersection": "probability"},
    "probability.independent_product": {"p_a": "probability", "p_b": "probability", "independent": "true"},
    "probability.conditional": {"p_intersection": "probability", "p_b": "probability_positive"},
    "ratio.simplify": {"values": "nonnegative_list_2_20"},
    "ratio.split": {"values": "nonnegative_list_2_20", "total": "nonnegative_number"},
    "statistics.describe": {"values": "number_list_1_1000"},

    # Number theory: exact bounds taken from phase D/E kernels.
    "number_theory.gcd": {"values": "integer_list_2_100"},
    "number_theory.lcm": {"values": "integer_list_2_100"},
    "number_theory.is_prime": {"value": "integer_0_1e12"},
    "number_theory.factorize": {"value": "integer_1_1e10"},
    "number_theory.divisors": {"value": "integer_1_1e12"},
    "number_theory.euler_totient": {"n": "integer_1_1e12"},
    "number_theory.mobius": {"n": "integer_1_1e12"},
    "number_theory.miller_rabin_64": {"n": "integer_0_2p64_minus_1"},
    "number_theory.modular_power": {
        "base": "integer_signed_1e100", "exponent": "integer_0_1e7", "modulus": "integer_1_1e100"
    },
    "number_theory.modular_inverse": {"value": "integer_signed_1e100", "modulus": "integer_2_1e100"},
    "number_theory.chinese_remainder": {
        "remainders": "integer_list_2_8_signed_1e20", "moduli": "integer_list_2_8_2_1e20"
    },
    "number_theory.chinese_remainder_general": {
        "remainders": "integer_list_1_16_signed_1e18", "moduli": "integer_list_1_16_1_1e18"
    },

    # Sequences, vectors and coordinate geometry
    "sequences.arithmetic": {"first": "number", "difference": "number", "n": "integer_1_1e6"},
    "sequences.geometric": {"first": "number", "ratio": "number", "n": "integer_1_500"},
    "vectors.add": {"a": "number_list_2_3", "b": "number_list_2_3"},
    "vectors.subtract": {"a": "number_list_2_3", "b": "number_list_2_3"},
    "vectors.dot": {"a": "number_list_2_3", "b": "number_list_2_3"},
    "vectors.cross": {"a": "number_list_2_3", "b": "number_list_2_3"},
    "vectors.magnitude": {"a": "number_list_2_3"},
    "coordinate_geometry.distance": {"point1": "number_list_exact_2", "point2": "number_list_exact_2"},
    "coordinate_geometry.midpoint": {"point1": "number_list_exact_2", "point2": "number_list_exact_2"},
    "coordinate_geometry.slope": {"point1": "number_list_exact_2", "point2": "number_list_exact_2"},

    # Statistics requiring aligned finite sample vectors
    "statistics.correlation": {"x": "number_list_2_1000", "y": "number_list_2_1000"},
    "statistics.covariance": {"x": "number_list_2_1000", "y": "number_list_2_1000"},
    "statistics.linear_regression": {"x": "number_list_2_1000", "y": "number_list_2_1000"},

    # Phase E graph contract: nodes and edges are bounded, references resolved.
    "graph.topological_sort": {"nodes": "node_list_1_100_any", "edges": "graph_edges_500"},
    "graph.strongly_connected_components": {"nodes": "node_list_1_100_any", "edges": "graph_edges_500"},
    "graph.maximum_flow": {"nodes": "node_list_1_100_any", "edges": "graph_edges_500"},
    # Phase D graph contract uses string IDs and at most 60 nodes/240 edges.
    "graph.dijkstra": {
        "nodes": "string_list_1_60", "edges": "graph_edges_240",
        "start": "node_identifier", "goal": "node_identifier",
    },
    "graph.minimum_spanning_tree": {"nodes": "string_list_1_60", "edges": "graph_edges_240"},
    "discrete.shortest_path": {"nodes": "string_list_1_60", "edges": "weighted_or_unweighted_graph_edges_240", "start":"node_identifier", "goal":"node_identifier"},

    # Geometry: exact positive dimensions and bounded simple-polygon inputs.
    "geometry.area": {"shape": "shape_name", "dimensions": "positive_dimension_map"},
    "geometry.perimeter": {"shape": "shape_name", "dimensions": "positive_dimension_map"},
    "geometry.volume": {"shape": "shape_name", "dimensions": "positive_dimension_map"},
    "geometry.surface_area": {"shape": "shape_name", "dimensions": "positive_dimension_map"},
    "geometry.polygon_area": {"vertices": "point_list_3_150"},
    "geometry.point_in_polygon": {"vertices": "point_list_3_150", "point": "number_list_exact_2"},
    "geometry.triangle_classify": {"sides": "positive_list_exact_3"},

    # Statistical summaries and intervals with explicit domains.
    "statistics.mean_t_interval": {
        "sample_mean": "number", "sample_standard_deviation": "nonnegative_number",
        "sample_size": "integer_2_1e7", "confidence": "confidence_90_95_99"
    },
    "statistics.one_sample_t_test": {
        "sample_mean": "number", "hypothesized_mean": "number",
        "sample_standard_deviation": "positive_number", "sample_size": "integer_2_1e7",
        "alternative": "alternative_hypothesis"
    },
    "statistics.welch_t_test": {
        "sample_a": "number_list_2_2000", "sample_b": "number_list_2_2000",
        "alternative": "alternative_hypothesis"
    },
    "statistics.mean_z_interval": {
        "sample_mean": "number", "population_sigma": "positive_number",
        "sample_size": "integer_1_1e7", "confidence": "confidence_90_95_99"
    },
    "statistics.one_sample_z_test": {
        "sample_mean": "number", "hypothesized_mean": "number",
        "population_sigma": "positive_number", "sample_size": "integer_1_1e7",
        "alternative": "alternative_hypothesis"
    },
    "statistics.proportion_wilson_interval": {
        "sample_size": "integer_1_1e7", "successes": "integer_nonnegative",
        "confidence": "confidence_90_95_99"
    },

    "arithmetic.evaluate": {"expression":"safe_expression"},
    "algebra.polynomial.simplify": {"expression":"safe_expression"},
    "algebra.polynomial.derivative": {"expression":"safe_expression"},
    "algebra.polynomial.evaluate": {"expression":"safe_expression","at":"number"},
    "algebra.polynomial.solve": {"equation":"equality_relation"},
    "algebra.inequality.solve": {"inequality":"inequality_relation"},
    "calculus.derivative": {"expression":"safe_expression","variable":"symbol_1_3"},
    "calculus.integral": {"expression":"safe_expression","variable":"symbol_1_3"},
    "calculus.limit": {"expression":"safe_expression","variable":"symbol_1_3","point":"limit_point"},
    "calculus.series": {
        "expression":"safe_expression", "variable":"symbol_1_3",
        "point":"finite_constant_expression", "order":"integer_2_14",
    },
    "calculus.polynomial.integral": {"expression":"safe_expression"},
    "calculus.polynomial.definite_integral": {"expression":"safe_expression","lower":"number","upper":"number"},
    "symbolic.apart": {"expression":"safe_expression"},
    "symbolic.cancel": {"expression":"safe_expression"},
    "symbolic.expand": {"expression":"safe_expression"},
    "symbolic.factor": {"expression":"safe_expression"},
    "symbolic.simplify": {"expression":"safe_expression"},
    "proof.verify_identity": {"left":"safe_expression","right":"safe_expression"},
    "trigonometry.special_angle": {"angle_degrees":"integer_-360_360","function":"trig_function"},
    "school.solve_equation": {"equation":"equality_relation"},
    "school.solve_inequality": {"inequality":"inequality_relation"},
    "school.solve_system": {"equations":"equation_list_1_6","variables":"symbol_list_1_3"},
    "school.function_domain": {"expression":"safe_expression","variable":"symbol_1_3"},
    "school.function_range": {"expression":"safe_expression","variable":"symbol_1_3"},
    "school.evaluate_function": {"expression":"safe_expression","substitutions":"numeric_substitution_map"},
    "optimization.stationary_points": {"expression":"safe_expression","variable":"symbol_1_3"},
    "optimization.minimize_interval": {"expression":"safe_expression","variable":"symbol_1_3","lower":"number","upper":"number"},
    "optimization.maximize_interval": {"expression":"safe_expression","variable":"symbol_1_3","lower":"number","upper":"number"},
    "linear_algebra.characteristic_polynomial": {"matrix":"symbolic_matrix_1_8","variable":"symbol_1_3"},
    "linear_algebra.diagonalize": {"matrix":"symbolic_matrix_1_8","variable":"symbol_1_3"},
    "linear_algebra.eigenvalues": {"matrix":"symbolic_matrix_1_8","variable":"symbol_1_3"},
    "linear_algebra.eigenvectors": {"matrix":"symbolic_matrix_1_8","variable":"symbol_1_3"},
    "linear_algebra.nullspace": {"matrix":"symbolic_rectangular_matrix_1_8","variable":"symbol_1_3"},
    "linear_algebra.rank": {"matrix":"symbolic_rectangular_matrix_1_8","variable":"symbol_1_3"},
    "linear_algebra.rref": {"matrix":"symbolic_rectangular_matrix_1_8","variable":"symbol_1_3"},
    "linear_algebra.trace": {"matrix":"symbolic_matrix_1_8","variable":"symbol_1_3"},
    "linear_algebra.determinant": {"matrix":"exact_square_matrix_1_8"},
    "linear_algebra.inverse": {"matrix":"exact_square_matrix_1_8"},
    "linear_algebra.solve_system": {"matrix":"exact_matrix_1_8","vector":"number_list_1_8"},
    "complex.add": {"a":"complex_pair","b":"complex_pair"},
    "complex.subtract": {"a":"complex_pair","b":"complex_pair"},
    "complex.multiply": {"a":"complex_pair","b":"complex_pair"},
    "complex.divide": {"a":"complex_pair","b":"complex_pair"},
    "complex.conjugate": {"value":"complex_pair"},
    "complex.modulus": {"value":"complex_pair"},
    "complex.power_integer": {"value":"complex_pair","exponent":"integer_-100_100"},
    "logic.truth_table": {"expression":"logic_expression"},
    "multivariable.gradient": {"expression":"safe_expression","variables":"symbol_list_1_3"},
    "multivariable.hessian": {"expression":"safe_expression","variables":"symbol_list_1_3"},
    "multivariable.laplacian": {"expression":"safe_expression","variables":"symbol_list_1_3"},
    "multivariable.critical_points": {"expression":"safe_expression","variables":"symbol_list_1_3"},
    "multivariable.jacobian": {"expressions":"expression_list_1_6","variables":"symbol_list_1_4"},
    "multivariable.divergence": {"components":"expression_list_2_3","variables":"symbol_list_2_3"},
    "multivariable.curl": {"components":"expression_list_3","variables":"symbol_list_3"},
    "multivariable.double_integral": {"expression":"safe_expression","variables":"symbol_list_2","bounds":"bounds_list_2"},
    "differential_equations.solve_linear_ode": {"independent":"symbol_1_3","dependent":"symbol_1_3","rhs":"safe_expression","terms":"ode_terms_1_6"},
    "probability.distribution_summary": {"distribution":"distribution_name","parameters":"distribution_parameters"},
    "numerical.bisection": {"expression":"safe_expression","variable":"symbol_1_3","lower":"number","upper":"number"},
    "numerical.newton": {"expression":"safe_expression","variable":"symbol_1_3","initial":"number"},
    "numerical.simpson_integral": {"expression":"safe_expression","variable":"symbol_1_3","lower":"number","upper":"number"},
    "numerical.trapezoid_integral": {"expression":"safe_expression","variable":"symbol_1_3","lower":"number","upper":"number"},
    "numerical.adaptive_simpson_integral": {"expression":"safe_expression","variable":"symbol_1_3","lower":"number","upper":"number"},
    "numerical.rk4_ivp": {"rhs":"safe_expression","independent":"symbol_1_3","dependent":"symbol_1_3","x0":"number","y0":"number","x_end":"number","steps":"integer_1_1200"},
    "numerical.linear_solve": {"matrix":"number_matrix_1_8","vector":"number_list_1_8"},
    "numerical.newton_system": {
        "equations":"residual_expression_list_2_3", "variables":"symbol_list_2_3",
        "initial":"numeric_substitution_map", "tolerance":"positive_decimal_1e_13_1e_2",
        "max_iterations":"integer_1_60",
    },
    "visualization.sample_function_2d": {
        "expression":"safe_expression", "variable":"symbol_1_3", "lower":"number",
        "upper":"number", "samples":"integer_20_400",
    },
}


def _list_error(value: Any, rule: str, field: str) -> str | None:
    if rule == "nonnegative_list_2_20":
        minimum, maximum = 2, 20
    elif rule == "integer_list_2_100":
        minimum, maximum = 2, 100
    elif rule == "integer_list_2_8_signed_1e20":
        minimum, maximum = 2, 8
    elif rule == "integer_list_2_8_2_1e20":
        minimum, maximum = 2, 8
    elif rule == "integer_list_1_16_signed_1e18":
        minimum, maximum = 1, 16
    elif rule == "integer_list_1_16_1_1e18":
        minimum, maximum = 1, 16
    elif rule == "number_list_1_8":
        minimum, maximum = 1, 8
    elif rule == "number_list_1_1000":
        minimum, maximum = 1, 1000
    elif rule == "number_list_2_1000":
        minimum, maximum = 2, 1000
    elif rule == "number_list_2_2000":
        minimum, maximum = 2, 2000
    elif rule == "number_list_2_3":
        minimum, maximum = 2, 3
    elif rule == "number_list_exact_2":
        minimum = maximum = 2
    elif rule == "positive_list_exact_3":
        minimum = maximum = 3
    elif rule == "point_list_3_150":
        minimum, maximum = 3, 150
    else:
        return None
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        return field + f":must_be_list_{minimum}_{maximum}"
    if rule == "point_list_3_150":
        for index, point in enumerate(value):
            if not isinstance(point, list) or len(point) != 2 or any(_exact(v) is None for v in point):
                return field + f"[{index}]:must_be_numeric_coordinate_pair"
        return None
    integer_rule = rule.startswith("integer")
    for index, item in enumerate(value):
        number = _integer(item) if integer_rule else _exact(item)
        if number is None:
            return field + f"[{index}]:" + ("must_be_exact_integer" if integer_rule else "must_be_exact_number")
        if rule in {"nonnegative_list_2_20", "positive_list_exact_3"} and number < 0:
            return field + f"[{index}]:must_be_nonnegative"
        if rule == "positive_list_exact_3" and number <= 0:
            return field + f"[{index}]:must_be_positive"
        if rule == "nonnegative_list_2_20" and number < 0:
            return field + f"[{index}]:must_be_nonnegative"
        if rule == "integer_list_2_8_signed_1e20" and abs(number) > 10**20:
            return field + f"[{index}]:out_of_range"
        if rule == "integer_list_2_8_2_1e20" and not 2 <= number <= 10**20:
            return field + f"[{index}]:out_of_range"
        if rule == "integer_list_1_16_signed_1e18" and abs(number) > 10**18:
            return field + f"[{index}]:out_of_range"
        if rule == "integer_list_1_16_1_1e18" and not 1 <= number <= 10**18:
            return field + f"[{index}]:out_of_range"
    return None



def _safe_expression(value: Any, field: str) -> str | None:
    if not isinstance(value, str) or not value.strip() or len(value) > 420:
        return field + ":invalid_expression_length_or_type"
    try:
        from .advanced_math import parse_expr_safe
        parse_expr_safe(value)
    except Exception:
        return field + ":expression_outside_safe_symbolic_grammar"
    return None



def _safe_symbols(value: Any) -> set[str] | None:
    if not isinstance(value,str) or not value.strip() or len(value)>420:
        return None
    try:
        from .advanced_math import parse_expr_safe
        return {str(symbol) for symbol in parse_expr_safe(value).free_symbols}
    except Exception:
        return None


def _relation_error(value: Any, field: str, inequality: bool) -> str | None:
    if not isinstance(value, str) or len(value) > 420:
        return field + ":invalid_relation"
    matches = list(re.finditer(r"(<=|>=|==|!=|=|<|>)", value))
    if len(matches) != 1:
        return field + ":requires_exactly_one_comparison"
    operator = matches[0].group(1)
    if inequality and operator not in {"<", "<=", ">", ">=", "!="}:
        return field + ":inequality_operator_required"
    if not inequality and operator not in {"=", "=="}:
        return field + ":equality_operator_required"
    left = value[:matches[0].start()].strip()
    right = value[matches[0].end():].strip()
    if not left or not right:
        return field + ":missing_relation_operand"
    return _safe_expression(left, field) or _safe_expression(right, field)


def _symbol(value: Any, field: str) -> str | None:
    return None if isinstance(value, str) and re.fullmatch(r"[A-Za-z]{1,3}", value) else field + ":invalid_symbol"


def _matrix_error(value: Any, field: str, exact: bool, square: bool = True) -> str | None:
    if not isinstance(value, list) or not 1 <= len(value) <= 8:
        return field + ":invalid_row_count"
    if any(not isinstance(row, list) or not 1 <= len(row) <= 8 for row in value):
        return field + ":invalid_column_count"
    if len({len(row) for row in value}) != 1:
        return field + ":ragged_matrix"
    if square and len(value) != len(value[0]):
        return field + ":square_matrix_required"
    for row_index, row in enumerate(value):
        for column_index, item in enumerate(row):
            if exact:
                if _exact(item) is None:
                    return f"{field}[{row_index}][{column_index}]:must_be_exact_number"
            else:
                issue = _safe_expression(str(item), f"{field}[{row_index}][{column_index}]")
                if issue:
                    return issue
    return None


def _expression_list_error(value: Any, field: str, minimum: int, maximum: int) -> str | None:
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        return field + f":must_be_list_{minimum}_{maximum}"
    for index, item in enumerate(value):
        issue = _safe_expression(item, f"{field}[{index}]")
        if issue:
            return issue
    return None


def _field_error(value: Any, rule: str, field: str) -> str | None:
    if rule == "safe_expression":
        return _safe_expression(value, field)
    if rule == "finite_constant_expression":
        if isinstance(value, bool) or value is None:
            return field + ":must_be_finite_constant_expression"
        if _exact(value) is not None:
            return None
        if not isinstance(value, str) or not value.strip() or len(value) > 120:
            return field + ":must_be_finite_constant_expression"
        try:
            from .advanced_math import parse_expr_safe
            parsed = parse_expr_safe(value)
            if parsed.free_symbols or parsed.is_finite is not True:
                return field + ":must_be_finite_constant_expression"
            return None
        except Exception:
            return field + ":must_be_finite_constant_expression"
    if rule == "positive_decimal_1e_13_1e_2":
        try:
            decimal_value = Decimal(str(value))
        except Exception:
            return field + ":must_be_decimal_in_range"
        if not decimal_value.is_finite() or not Decimal("1e-13") <= decimal_value <= Decimal("1e-2"):
            return field + ":must_be_decimal_in_range"
        return None
    if rule in {"integer_2_14", "integer_1_60", "integer_20_400"}:
        number = _integer(value)
        if number is None:
            return field + ":must_be_exact_integer"
        bounds = {
            "integer_2_14": (2, 14),
            "integer_1_60": (1, 60),
            "integer_20_400": (20, 400),
        }
        low, high = bounds[rule]
        return None if low <= number <= high else field + ":out_of_range"
    if rule == "equality_relation":
        return _relation_error(value, field, inequality=False)
    if rule == "inequality_relation":
        return _relation_error(value, field, inequality=True)
    if rule == "symbol_1_3":
        return _symbol(value, field)
    if rule == "node_identifier":
        return None if isinstance(value,str) and 1<=len(value)<=40 else field+":invalid_node_identifier"
    if rule == "integer_-360_360" or rule == "integer_-100_100" or rule == "integer_1_1200":
        number = _integer(value)
        if number is None:
            return field + ":must_be_exact_integer"
        bounds = {"integer_-360_360":(-360,360),"integer_-100_100":(-100,100),"integer_1_1200":(1,1200)}
        low, high = bounds[rule]
        return None if low <= number <= high else field + ":out_of_range"
    if rule == "trig_function":
        return None if isinstance(value,str) and value in {"sin","cos","tan"} else field + ":unsupported_trigonometric_function"
    if rule == "limit_point":
        if isinstance(value,str) and value.strip().lower() in {"inf","+inf","oo","infinity","-inf","-oo","-infinity"}:
            return None
        return None if _exact(value) is not None or _safe_expression(str(value),field) is None else field + ":invalid_limit_point"
    if rule in {"symbol_list_1_3","symbol_list_1_4","symbol_list_2_3","symbol_list_2","symbol_list_3"}:
        low,high={"symbol_list_1_3":(1,3),"symbol_list_1_4":(1,4),"symbol_list_2_3":(2,3),"symbol_list_2":(2,2),"symbol_list_3":(3,3)}[rule]
        if not isinstance(value,list) or not low <= len(value) <= high:
            return field + f":must_be_list_{low}_{high}"
        if any(_symbol(item,field) for item in value):
            return field + ":contains_invalid_symbol"
        return None if len(set(value)) == len(value) else field + ":duplicate_symbol"
    if rule in {"expression_list_1_6","expression_list_2_3","expression_list_3"}:
        low,high={"expression_list_1_6":(1,6),"expression_list_2_3":(2,3),"expression_list_3":(3,3)}[rule]
        return _expression_list_error(value,field,low,high)
    if rule in {"symbolic_matrix_1_8","symbolic_rectangular_matrix_1_8","exact_square_matrix_1_8","exact_matrix_1_8","number_square_matrix_1_8","number_matrix_1_8"}:
        return _matrix_error(value,field,exact=rule not in {"symbolic_matrix_1_8","symbolic_rectangular_matrix_1_8"},square=rule not in {"exact_matrix_1_8","symbolic_rectangular_matrix_1_8","number_matrix_1_8"})
    if rule == "number_list_1_8":
        return _list_error(value,"number_list_1_8",field)
    if rule == "complex_pair":
        if not isinstance(value,dict) or set(value)!={"real","imaginary"}:
            return field + ":must_be_real_imaginary_object"
        return None if _exact(value["real"]) is not None and _exact(value["imaginary"]) is not None else field + ":components_must_be_exact_numbers"
    if rule == "equation_list_1_6":
        if not isinstance(value,list) or not 1 <= len(value) <= 6:
            return field + ":must_be_list_1_6"
        for index,item in enumerate(value):
            issue=_relation_error(item,f"{field}[{index}]",False)
            if issue: return issue
        return None
    if rule == "residual_expression_list_2_3":
        if not isinstance(value, list) or not 2 <= len(value) <= 3:
            return field + ":must_be_residual_expression_list_2_3"
        for index, item in enumerate(value):
            issue = _safe_expression(item, f"{field}[{index}]")
            if issue:
                return issue
        return None
    if rule == "numeric_substitution_map":
        if not isinstance(value,dict) or not 1 <= len(value) <= 4:
            return field + ":must_be_object_with_1_4_items"
        for key,item in value.items():
            if _symbol(key,field) or _exact(item) is None:
                return field + ":contains_invalid_symbol_or_value"
        return None
    if rule == "bounds_list_2":
        if not isinstance(value,list) or len(value)!=2:
            return field + ":must_have_two_bounds"
        for bound in value:
            if not isinstance(bound,list) or len(bound)!=2 or any(_exact(item) is None for item in bound):
                return field + ":each_bound_must_be_exact_pair"
            if _exact(bound[1]) <= _exact(bound[0]):
                return field + ":upper_bound_must_exceed_lower"
        return None
    if rule == "ode_terms_1_6":
        if not isinstance(value,list) or not 1 <= len(value) <= 6:
            return field + ":must_be_list_1_6"
        for index,term in enumerate(value):
            if not isinstance(term,dict) or set(term)!={"order","coefficient"}:
                return field + f"[{index}]:invalid_ode_term_fields"
            order=_integer(term["order"])
            if order is None or not 0 <= order <= 4:
                return field + f"[{index}]:order_out_of_range"
            if _safe_expression(str(term["coefficient"]),field+f"[{index}].coefficient"):
                return field + f"[{index}]:invalid_coefficient_expression"
        return None
    if rule == "distribution_name":
        return None if isinstance(value,str) and value in {"binomial","poisson","normal","uniform","exponential"} else field + ":unsupported_distribution"
    if rule == "distribution_parameters":
        return None if isinstance(value,dict) and len(value)<=4 else field + ":invalid_parameter_object"
    if rule == "logic_expression":
        if not isinstance(value,str) or not 1 <= len(value) <= 240:
            return field + ":invalid_logic_expression_length"
        try:
            from .phase_d import _LogicParser
            _LogicParser(value).parse()
        except Exception:
            return field + ":outside_bounded_logic_grammar"
        return None
    if rule == "true":
        return None if value is True else field + ":must_be_true_boolean"
    if rule == "shape_name":
        return None if isinstance(value, str) and value in {"square","rectangle","circle","triangle","trapezoid","parallelogram","rhombus","cube","cuboid","cylinder","sphere","cone"} else field + ":unsupported_shape"
    if rule == "positive_dimension_map":
        if not isinstance(value, dict):
            return field + ":must_be_object"
        if any(not isinstance(key,str) or _exact(item) is None or _exact(item) <= 0 for key,item in value.items()):
            return field + ":all_dimensions_must_be_positive_exact_numbers"
        return None
    if rule == "alternative_hypothesis":
        return None if isinstance(value,str) and value in {"two-sided", "greater", "less"} else field + ":invalid_alternative"
    if rule == "confidence_90_95_99":
        number = _exact(value)
        return None if number in {Fraction(9,10),Fraction(19,20),Fraction(99,100)} else field + ":invalid_confidence"
    if rule.startswith(("integer_list_", "number_list_")) or rule in {"number_list_exact_2","positive_list_exact_3","point_list_3_150","number_list_1_8"}:
        return _list_error(value, rule, field)
    if rule == "integer":
        n = _integer(value)
        return None if n is not None else field + ":must_be_exact_integer"
    if rule in {"nonzero_integer", "integer_0_1000", "integer_nonnegative", "integer_positive",
                "integer_0_500", "integer_0_1e12", "integer_1_1e10", "integer_1_1e12",
                "integer_0_2p64_minus_1", "integer_0_1e7", "integer_1_1e100", "integer_2_1e100",
                "integer_signed_1e100", "integer_1_1e6", "integer_1_500", "integer_2_1e7", "integer_1_1e7"}:
        n = _integer(value)
        if n is None:
            return field + ":must_be_exact_integer"
        limits = {
            "nonzero_integer": (None, None),
            "integer_0_1000": (0,1000), "integer_nonnegative": (0,None), "integer_positive": (1,None),
            "integer_0_500": (0,500), "integer_0_1e12": (0,10**12),
            "integer_1_1e10": (1,10**10), "integer_1_1e12": (1,10**12),
            "integer_0_2p64_minus_1": (0,2**64-1), "integer_0_1e7": (0,10**7),
            "integer_1_1e100": (1,10**100), "integer_2_1e100": (2,10**100),
            "integer_signed_1e100": (-10**100,10**100), "integer_1_1e6": (1,10**6),
            "integer_1_500": (1,500), "integer_2_1e7": (2,10**7),
            "integer_1_1e7": (1,10**7),
        }
        low, high = limits[rule]
        if rule == "nonzero_integer" and n == 0:
            return field + ":must_be_nonzero"
        if low is not None and n < low or high is not None and n > high:
            return field + ":out_of_range"
        return None
    if rule in {"nonnegative_number", "positive_number", "nonzero_number", "probability", "probability_positive", "number"}:
        number = _exact(value)
        if number is None:
            return field + ":must_be_exact_number"
        if rule == "nonnegative_number" and number < 0:
            return field + ":must_be_nonnegative"
        if rule == "positive_number" and number <= 0:
            return field + ":must_be_positive"
        if rule == "nonzero_number" and number == 0:
            return field + ":must_be_nonzero"
        if rule == "probability" and not 0 <= number <= 1:
            return field + ":probability_out_of_range"
        if rule == "probability_positive" and not 0 < number <= 1:
            return field + ":must_be_in_0_1"
        return None
    if rule == "integer_0_1000" or rule == "integer_nonnegative" or rule == "integer_positive":
        n = _integer(value)
        if n is None:
            return field + ":must_be_exact_integer"
        return None
    if rule.endswith("list_2_20") or rule.endswith("list_1_1000"):
        return _list_error(value, rule, field)
    if rule == "node_list_1_100_any":
        if not isinstance(value,list) or not 1 <= len(value) <= 100:
            return field + ":invalid_node_count"
        if any(isinstance(item,bool) or not isinstance(item,(str,int)) or item=="" for item in value):
            return field + ":invalid_node_id"
        if len(set((type(item).__name__,item) for item in value)) != len(value):
            return field + ":duplicate_node_id"
        return None
    if rule in {"string_list_1_100", "string_list_1_60"}:
        maximum = 100 if rule.endswith("100") else 60
        if not isinstance(value,list) or not 1 <= len(value) <= maximum:
            return field + ":invalid_node_count"
        if any(not isinstance(item,str) or not item or len(item)>40 for item in value):
            return field + ":invalid_node_id"
        if len(set(value)) != len(value):
            return field + ":duplicate_node_id"
        return None
    if rule in {"graph_edges_500", "graph_edges_240", "weighted_or_unweighted_graph_edges_240"}:
        maximum = 500 if rule == "graph_edges_500" else 240
        if not isinstance(value,list) or len(value)>maximum:
            return field + ":invalid_edge_count"
        for index,edge in enumerate(value):
            allowed_lengths = {2,3} if rule in {"weighted_or_unweighted_graph_edges_240","graph_edges_500"} else {3}
            if not isinstance(edge,list) or len(edge) not in allowed_lengths:
                return field+f"[{index}]:invalid_edge_shape"
            if any(isinstance(item,bool) or not isinstance(item,(str,int)) or item=="" for item in edge[:2]):
                return field+f"[{index}]:invalid_endpoint"
            if len(edge)==3:
                weight=_exact(edge[2])
                if weight is None or weight<0 or (rule!="weighted_or_unweighted_graph_edges_240" and weight.denominator!=1):
                    return field+f"[{index}]:invalid_weight"
                if rule!="weighted_or_unweighted_graph_edges_240" and weight>10**12:
                    return field+f"[{index}]:weight_out_of_range"
        return None
    if rule.startswith("integer_list_"):
        return _list_error(value,rule,field)
    return field + ":unknown_semantic_rule"


def validate_operation_semantics(operation: str, data: dict[str, Any]) -> SemanticValidation:
    registry=load_operation_contract_registry()["operations"]
    if operation not in registry or not isinstance(data,dict):
        return SemanticValidation("UNAVAILABLE",("operation_or_data_unavailable",))
    contract=get_operation_contract(operation)
    if contract is None:
        return SemanticValidation("UNAVAILABLE",("field_contract_unavailable",))
    allowed=set(contract["required"])|set(contract["optional"])
    if set(contract["required"])-set(data) or set(data)-allowed:
        return SemanticValidation("FAIL",("field_set_mismatch",))
    rule=_RULES.get(operation)
    if rule is None:
        return SemanticValidation("NOT_IMPLEMENTED",(),("semantic_contract_missing",))
    errors=[]
    for field,field_rule in rule.items():
        if field in data:
            issue=_field_error(data[field],field_rule,field)
            if issue:
                errors.append(issue)

    # Cross-field invariants and bounded optional parameters.
    if operation in {"calculus.integral","calculus.polynomial.definite_integral",
                     "numerical.bisection","numerical.simpson_integral",
                     "numerical.trapezoid_integral","numerical.adaptive_simpson_integral",
                     "optimization.minimize_interval","optimization.maximize_interval",
                     "visualization.sample_function_2d"}:
        if "lower" in data and "upper" in data:
            lower, upper = _exact(data["lower"]), _exact(data["upper"])
            if lower is None or upper is None:
                errors.append("integration_bounds_must_be_exact_numbers")
            elif operation in {"numerical.simpson_integral","numerical.trapezoid_integral",
                               "numerical.adaptive_simpson_integral","calculus.integral"}:
                if lower == upper: errors.append("integration_bounds_must_differ")
            elif lower >= upper:
                errors.append("upper_bound_must_exceed_lower")
    if operation=="calculus.integral" and (("lower" in data) != ("upper" in data)):
        errors.append("integral_bounds_must_be_provided_together")
    if operation in {"calculus.derivative","algebra.polynomial.derivative","calculus.series"} and "order" in data:
        order=_integer(data["order"])
        low,high=(2,14) if operation=="calculus.series" else (1,8) if operation=="calculus.derivative" else (1,12)
        if order is None or not low<=order<=high: errors.append("order_out_of_range")
    if operation=="calculus.limit" and "direction" in data and data["direction"] not in {"both","+","-"}:
        errors.append("invalid_limit_direction")
    if operation=="school.solve_equation":
        issue=_relation_error(data.get("equation"),"equation",False)
        if issue: errors.append(issue)
        if "variable" in data and _symbol(data["variable"],"variable"): errors.append("variable_invalid")
        if "domain" in data and data["domain"] not in {"real","complex","integer","natural","rational"}:
            errors.append("domain_invalid")
    if operation=="school.solve_inequality":
        issue=_relation_error(data.get("inequality"),"inequality",True)
        if issue: errors.append(issue)
        if "variable" in data and _symbol(data["variable"],"variable"): errors.append("variable_invalid")
        if "domain" in data and data["domain"] not in {"real","integer","natural","rational"}:
            errors.append("domain_invalid")
    if operation=="school.solve_system":
        raw_variables = data.get("variables", [])
        declared = set(raw_variables) if isinstance(raw_variables, list) and all(
            isinstance(item, str) for item in raw_variables
        ) else set()
        raw_equations = data.get("equations", [])
        if not isinstance(raw_equations, list):
            errors.append("system_equations_must_be_list")
        else:
            for equation in raw_equations:
                if not isinstance(equation, str):
                    errors.append("system_equation_symbol_parse_failed")
                    break
                symbols=set()
                for side in re.split(r"(?<![<>=!])=(?!=)",equation):
                    side_symbols=_safe_symbols(side)
                    if side_symbols is None:
                        errors.append("system_equation_symbol_parse_failed")
                        break
                    symbols.update(side_symbols)
                if not symbols.issubset(declared):
                    errors.append("system_uses_undeclared_variable")
                    break
    # Declared symbol sets must cover every symbol used by the bounded expression.
    if operation in {"calculus.derivative","calculus.integral","calculus.limit",
                     "calculus.series","optimization.stationary_points",
                     "optimization.minimize_interval","optimization.maximize_interval",
                     "numerical.bisection","numerical.newton",
                     "numerical.simpson_integral","numerical.trapezoid_integral",
                     "numerical.adaptive_simpson_integral","visualization.sample_function_2d",
                     "school.function_domain","school.function_range"}:
        symbols=_safe_symbols(data.get("expression"))
        variable=data.get("variable")
        if symbols is not None and isinstance(variable,str) and not symbols.issubset({variable}):
            errors.append("expression_uses_undeclared_variable")
    if operation=="school.evaluate_function":
        symbols=_safe_symbols(data.get("expression"))
        substitutions=data.get("substitutions")
        if symbols is not None and isinstance(substitutions,dict) and not symbols.issubset(set(substitutions)):
            errors.append("function_substitution_missing_variable")
    if operation in {"multivariable.gradient","multivariable.hessian","multivariable.laplacian",
                     "multivariable.critical_points","multivariable.jacobian",
                     "multivariable.divergence","multivariable.curl"}:
        raw_variables = data.get("variables", [])
        if not isinstance(raw_variables, list) or not raw_variables or any(
            not isinstance(item, str) or not item for item in raw_variables
        ):
            errors.append("multivariable_variables_invalid")
            variables = set()
        else:
            variables = set(raw_variables)
        fields=("expression",) if "expression" in data else ("expressions",) if "expressions" in data else ("components",)
        for field in fields:
            values=data.get(field,[])
            if isinstance(values,str):
                values=[values]
            elif not isinstance(values,list):
                errors.append("multivariable_expression_collection_invalid")
                continue
            for expression in values:
                if not isinstance(expression,str):
                    errors.append("multivariable_expression_invalid")
                    break
                symbols=_safe_symbols(expression)
                if symbols is not None and not symbols.issubset(variables):
                    errors.append("multivariable_expression_uses_undeclared_variable")
                    break
    if operation=="school.solve_equation" and "variable" in data:
        relation=data.get("equation","")
        if not isinstance(relation, str):
            errors.append("equation_relation_invalid")
        else:
            symbols=set()
            for side in re.split(r"(?<![<>=!])=(?!=)",relation):
                side_symbols=_safe_symbols(side)
                if side_symbols is not None: symbols.update(side_symbols)
            if symbols and symbols!={data["variable"]}: errors.append("equation_uses_undeclared_variable")
    if operation=="school.solve_inequality" and "variable" in data:
        relation=data.get("inequality","")
        if not isinstance(relation, str):
            errors.append("inequality_relation_invalid")
        else:
            symbols=set()
            for side in re.split(r"<=|>=|!=|<|>",relation):
                side_symbols=_safe_symbols(side)
                if side_symbols is not None: symbols.update(side_symbols)
            if symbols and symbols!={data["variable"]}: errors.append("inequality_uses_undeclared_variable")
    if operation=="differential_equations.solve_linear_ode":
        symbols=_safe_symbols(data.get("rhs"))
        allowed={data.get("independent"),data.get("dependent")}
        if symbols is not None and not symbols.issubset(allowed):
            errors.append("ode_rhs_uses_undeclared_variable")
    if operation=="school.function_range" and "domain" in data:
        domain=data["domain"]
        if not isinstance(domain,list) or len(domain)!=2 or any(_exact(item) is None for item in domain):
            errors.append("domain_must_be_two_exact_bounds")
        elif _exact(domain[0])>=_exact(domain[1]):
            errors.append("domain_upper_must_exceed_lower")
    if operation=="trigonometry.special_angle":
        angle=_integer(data.get("angle_degrees"))
        if angle is not None:
            normalized=angle%360
            reference=normalized if normalized<=90 else 180-normalized if normalized<=180 else normalized-180 if normalized<=270 else 360-normalized
            if reference not in {0,30,45,60,90}: errors.append("angle_not_supported_special")
            if data.get("function")=="tan" and normalized in {90,270}:
                errors.append("tangent_undefined_at_angle")
    if operation=="complex.divide":
        value=data.get("b")
        if isinstance(value,dict) and _exact(value.get("real"))==0 and _exact(value.get("imaginary"))==0:
            errors.append("complex_division_by_zero")
    if operation=="complex.power_integer":
        exponent=_integer(data.get("exponent")); value=data.get("value")
        if exponent is not None and exponent<0 and isinstance(value,dict):
            if _exact(value.get("real"))==0 and _exact(value.get("imaginary"))==0:
                errors.append("negative_power_of_complex_zero")
    if operation in {"multivariable.divergence","multivariable.curl"}:
        components,variables=data.get("components"),data.get("variables")
        if isinstance(components,list) and isinstance(variables,list) and len(components)!=len(variables):
            errors.append("component_variable_count_mismatch")
    if operation=="multivariable.double_integral":
        bounds=data.get("bounds")
        if isinstance(bounds,list) and len(bounds)==2:
            for index,bound in enumerate(bounds):
                if isinstance(bound,list) and len(bound)==2:
                    lower,upper=_exact(bound[0]),_exact(bound[1])
                    if lower is not None and upper is not None and lower>=upper:
                        errors.append("double_integral_bounds_must_increase")
                        break
    if operation=="differential_equations.solve_linear_ode":
        if data.get("independent")==data.get("dependent"):
            errors.append("ode_independent_dependent_must_differ")
        if "initial_conditions" in data:
            conditions=data["initial_conditions"]
            if not isinstance(conditions,list) or len(conditions)>4:
                errors.append("initial_conditions_invalid")
            else:
                seen=set()
                for item in conditions:
                    if not isinstance(item,dict) or set(item)!={"order","point","value"}:
                        errors.append("initial_condition_shape_invalid"); break
                    order=_integer(item["order"])
                    if order is None or not 0<=order<=4 or order in seen:
                        errors.append("initial_condition_order_invalid"); break
                    seen.add(order)
                    if _safe_expression(str(item["point"]),"initial_condition.point") or _safe_expression(str(item["value"]),"initial_condition.value"):
                        errors.append("initial_condition_expression_invalid"); break
    if operation in {"numerical.simpson_integral","numerical.trapezoid_integral"}:
        n=_integer(data.get("subintervals",200))
        if n is None or not 2<=n<=2048: errors.append("subintervals_out_of_range")
        elif operation=="numerical.simpson_integral" and n%2: errors.append("simpson_requires_even_subintervals")
    if operation=="numerical.adaptive_simpson_integral":
        tol=_exact(data.get("tolerance","1e-9"))
        depth=_integer(data.get("max_depth",16))
        # Decimal scientific notation is valid for this approximate numeric input.
        try:
            from decimal import Decimal
            decimal_tol=Decimal(str(data.get("tolerance","1e-9")))
        except Exception:
            decimal_tol=None
        if decimal_tol is None or not decimal_tol.is_finite() or not Decimal("1e-12")<=decimal_tol<=Decimal("0.1"):
            errors.append("adaptive_tolerance_out_of_range")
        if depth is None or not 4<=depth<=18: errors.append("adaptive_depth_out_of_range")
    if operation in {"numerical.bisection","numerical.newton"}:
        maximum=_integer(data.get("max_iterations",80))
        tolerance=data.get("tolerance","1e-10")
        try:
            from decimal import Decimal
            tol=Decimal(str(tolerance))
        except Exception:
            tol=None
        if maximum is None or not 1<=maximum<=120: errors.append("max_iterations_out_of_range")
        if tol is None or not tol.is_finite() or not Decimal("1e-14")<=tol<=Decimal("0.1"):
            errors.append("tolerance_out_of_range")
    if operation=="numerical.newton_system":
        variables, initial, equations = data.get("variables"), data.get("initial"), data.get("equations")
        allowed = set(variables) if isinstance(variables, list) else set()
        if isinstance(variables, list) and isinstance(initial, dict) and set(variables) != set(initial):
            errors.append("initial_keys_must_match_variables")
        if isinstance(variables, list) and isinstance(equations, list):
            if len(equations) != len(variables):
                errors.append("newton_system_equation_variable_count_mismatch")
            for expression in equations:
                symbols = _safe_symbols(expression)
                if symbols is None:
                    errors.append("newton_system_residual_expression_invalid")
                    break
                if not symbols.issubset(allowed):
                    errors.append("newton_system_uses_undeclared_variable")
                    break
    if operation=="numerical.rk4_ivp":
        if data.get("independent")==data.get("dependent"):
            errors.append("ode_independent_dependent_must_differ")
        x0,y0,xend=(_exact(data.get(key)) for key in ("x0","y0","x_end"))
        if None not in (x0,y0,xend) and abs(x0)>10**12 or None not in (x0,y0,xend) and abs(y0)>10**12 or None not in (x0,y0,xend) and abs(xend)>10**12:
            errors.append("initial_state_out_of_range")
    if operation=="linear_algebra.solve_system":
        matrix,vector=data.get("matrix"),data.get("vector")
        if isinstance(matrix,list) and isinstance(vector,list):
            if len(matrix)!=len(vector): errors.append("matrix_vector_row_mismatch")
            elif matrix and isinstance(matrix[0],list) and len(matrix[0])!=len(vector):
                errors.append("matrix_vector_column_mismatch")
    if operation=="probability.distribution_summary":
        family,params=data.get("distribution"),data.get("parameters")
        expected={"binomial":{"n","p"},"poisson":{"rate"},"normal":{"mean","standard_deviation"},
                  "uniform":{"lower","upper"},"exponential":{"rate"}}.get(family)
        if expected is not None and isinstance(params,dict) and set(params)!=expected:
            errors.append("distribution_parameter_keys_mismatch")
        if isinstance(params,dict) and family=="binomial":
            n,p=_integer(params.get("n")),_exact(params.get("p"))
            if n is None or not 0<=n<=200: errors.append("binomial_n_out_of_range")
            if p is None or not 0<=p<=1: errors.append("binomial_p_out_of_range")
        if isinstance(params,dict) and family in {"poisson","exponential"}:
            rate=_exact(params.get("rate"))
            if rate is None or rate<=0: errors.append("distribution_rate_must_be_positive")
        if isinstance(params,dict) and family=="normal":
            sd=_exact(params.get("standard_deviation"))
            if sd is None or sd<=0: errors.append("normal_sd_must_be_positive")
        if isinstance(params,dict) and family=="uniform":
            lo,hi=_exact(params.get("lower")),_exact(params.get("upper"))
            if lo is None or hi is None or hi<=lo: errors.append("uniform_upper_must_exceed_lower")
    if operation=="probability.distribution_summary" and "at" in data:
        at=data["at"]
        if _safe_expression(str(at),"at"): errors.append("distribution_at_invalid")
    if operation=="probability.classical":
        favorable,total=_integer(data.get("favorable")),_integer(data.get("total"))
        if favorable is not None and total is not None and favorable>total:
            errors.append("favorable_exceeds_total")
    if operation in {"combinatorics.permutation","combinatorics.combination"}:
        n,r=_integer(data.get("n")),_integer(data.get("r"))
        if n is not None and r is not None and r>n:
            errors.append("r_exceeds_n")
    if operation=="probability.union":
        a,b,i=(_exact(data.get(k)) for k in ("p_a","p_b","p_intersection"))
        if None not in (a,b,i) and (i>min(a,b) or a+b-i>1):
            errors.append("inconsistent_probability_events")
    if operation=="probability.conditional":
        i,b=_exact(data.get("p_intersection")),_exact(data.get("p_b"))
        if i is not None and b is not None and i>b:
            errors.append("intersection_exceeds_condition")
    if operation in {"ratio.simplify","ratio.split"}:
        values=data.get("values")
        if isinstance(values,list):
            numbers=[_exact(v) for v in values]
            if numbers and all(v is not None for v in numbers) and sum(numbers,Fraction(0))==0:
                errors.append("ratio_parts_all_zero")
    if operation in {"combinatorics.permutation","combinatorics.combination"}:
        n,r=_integer(data.get("n")),_integer(data.get("r"))
        if n is not None and r is not None and r>n:
            errors.append("r_exceeds_n")
    if operation in {"number_theory.modular_inverse"}:
        value,modulus=_integer(data.get("value")),_integer(data.get("modulus"))
        if value is not None and modulus is not None and gcd(value,modulus)!=1:
            errors.append("modular_inverse_requires_coprime_value")
    if operation in {"number_theory.chinese_remainder","number_theory.chinese_remainder_general"}:
        residues,moduli=data.get("remainders"),data.get("moduli")
        if isinstance(residues,list) and isinstance(moduli,list):
            if len(residues)!=len(moduli):
                errors.append("crt_input_lengths_must_match")
            elif operation=="number_theory.chinese_remainder":
                values=[_integer(v) for v in moduli]
                if all(v is not None for v in values):
                    for i in range(len(values)):
                        if any(gcd(values[i],values[j])!=1 for j in range(i)):
                            errors.append("crt_moduli_must_be_pairwise_coprime")
                            break
    if operation in {"vectors.add","vectors.subtract","vectors.dot","vectors.cross"}:
        a,b=data.get("a"),data.get("b")
        if isinstance(a,list) and isinstance(b,list) and len(a)!=len(b):
            errors.append("vector_dimensions_must_match")
    if operation in {"statistics.correlation","statistics.covariance","statistics.linear_regression",
                     "statistics.welch_t_test"}:
        x,y=data.get("x"),data.get("y")
        if operation=="statistics.welch_t_test":
            x,y=data.get("sample_a"),data.get("sample_b")
        if isinstance(x,list) and isinstance(y,list) and len(x)!=len(y) and operation!="statistics.welch_t_test":
            errors.append("sample_lengths_must_match")
    if operation in {"graph.topological_sort","graph.strongly_connected_components","graph.maximum_flow",
                     "graph.dijkstra","graph.minimum_spanning_tree","discrete.shortest_path"}:
        nodes=data.get("nodes")
        edges=data.get("edges")
        if isinstance(nodes,list) and isinstance(edges,list):
            node_set=set(nodes)
            for index,edge in enumerate(edges):
                if len(edge)>=2 and (edge[0] not in node_set or edge[1] not in node_set):
                    errors.append("graph_edge_references_unknown_node")
                    break
        if operation in {"graph.dijkstra","discrete.shortest_path"}:
            if data.get("start") not in set(nodes or []) or data.get("goal") not in set(nodes or []):
                errors.append("graph_terminals_must_exist")
        if operation=="graph.maximum_flow":
            if data.get("source") not in set(nodes or []) or data.get("sink") not in set(nodes or []) or data.get("source")==data.get("sink"):
                errors.append("flow_terminals_must_be_distinct_existing_nodes")
    if operation.startswith("geometry.") and operation in {"geometry.area","geometry.perimeter","geometry.volume","geometry.surface_area"}:
        shape=data.get("shape")
        dims=data.get("dimensions")
        if isinstance(shape,str) and isinstance(dims,dict):
            allowed=None
            if operation in {"geometry.area","geometry.perimeter"}:
                allowed={
                    "square":{"side"},"rectangle":{"length","width"},"circle":{"radius"},
                    "triangle":{"base","height"} if operation=="geometry.area" else {"a","b","c"},
                    "trapezoid":{"base1","base2","height"},"parallelogram":{"base","height"},
                    "rhombus":{"diagonal1","diagonal2"},
                }
                if operation=="geometry.perimeter":
                    allowed={"square":{"side"},"rectangle":{"length","width"},"circle":{"radius"},"triangle":{"a","b","c"}}
            elif operation=="geometry.volume":
                allowed={"cube":{"side"},"cuboid":{"length","width","height"},
                         "cylinder":{"radius","height"},"sphere":{"radius"},"cone":{"radius","height"}}
            else:
                allowed={"cube":{"side"},"cuboid":{"length","width","height"},
                         "sphere":{"radius"},"cylinder":{"radius","height"}}
            expected=allowed.get(shape)
            if expected is None or set(dims)!=expected:
                errors.append("geometry_shape_dimension_contract_mismatch")
    if operation=="geometry.point_in_polygon" and "point" not in data:
        errors.append("point_in_polygon_point_required")
    if operation=="geometry.triangle_classify":
        sides=data.get("sides")
        if isinstance(sides,list) and len(sides)==3:
            values=[_exact(v) for v in sides]
            if all(v is not None and v>0 for v in values):
                a,b,c=values
                if a+b<=c or a+c<=b or b+c<=a:
                    errors.append("triangle_inequality_violated")
    if operation=="number_theory.proportion_wilson_interval":
        successes,n=_integer(data.get("successes")),_integer(data.get("sample_size"))
        if successes is not None and n is not None and successes>n:
            errors.append("successes_exceed_sample_size")
    if operation=="number_theory.modular_inverse":
        value,modulus=_integer(data.get("value")),_integer(data.get("modulus"))
        if value is not None and modulus is not None and gcd(value,modulus)!=1:
            errors.append("modular_inverse_requires_coprime_value")
    return SemanticValidation("FAIL" if errors else "PASS",tuple(sorted(set(errors))),tuple(sorted(rule)))


def semantic_contract_coverage() -> dict[str,Any]:
    registry=load_operation_contract_registry()["operations"]
    operations={}
    for name,contract in sorted(registry.items()):
        field_rules=set(_RULES.get(name,{}))
        allowed_fields=set(contract["required"]) | set(contract["optional"])
        missing=sorted(set(contract["required"])-field_rules)
        unexpected=sorted(field_rules-allowed_fields)
        has_rule=name in _RULES and not missing and not unexpected
        operations[name]={
            "status":"IMPLEMENTED" if has_rule else "NOT_IMPLEMENTED",
            "fields":_RULES.get(name,{}),
            "missing_required_fields":missing,
            "unexpected_rule_fields":unexpected,
        }
    implemented=sum(item["status"]=="IMPLEMENTED" for item in operations.values())
    unexpected_rules=sorted(set(_RULES)-set(registry))
    unexpected_fields={name:item["unexpected_rule_fields"] for name,item in operations.items() if item["unexpected_rule_fields"]}
    return {
        "schema":"fahmyar.semantic_operation_contract_coverage",
        "version":"1.0.0",
        "operation_count":len(registry),
        "semantic_contract_implemented_count":implemented,
        "semantic_contract_not_implemented_count":len(registry)-implemented,
        "unexpected_semantic_rules":unexpected_rules,
        "unexpected_rule_fields":unexpected_fields,
        "required_field_coverage_status":"PASS" if implemented==len(registry) and not unexpected_rules and not unexpected_fields else "FAIL",
        "operations":operations,
        "non_claims":[
            "field validation is not a mathematical correctness proof",
            "semantic preconditions do not replace independent result verification",
            "solver execution and independent verification remain separate",
        ],
    }
