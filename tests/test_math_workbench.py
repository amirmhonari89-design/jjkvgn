from __future__ import annotations

from fractions import Fraction

import pytest
from jsonschema import Draft202012Validator

from fahmyar_core.math_workbench import (
    ENGINE_VERSION,
    OPERATIONS,
    parse_polynomial,
    solve_math_request,
    supported_math_operations,
)


def solve(operation, data):
    return solve_math_request({"operation": operation, "data": data})


def result(operation, data):
    output = solve(operation, data)
    assert output["status"] == "solved", output
    return output["result"]


def test_math_engine_version_and_operation_inventory_are_explicit():
    assert ENGINE_VERSION == "0.6.0-alpha"
    assert len(OPERATIONS) == 52
    assert len(supported_math_operations()) == 126
    assert len({domain for domain, _handler in OPERATIONS.values()}) >= 8


def test_arithmetic_uses_exact_fraction_arithmetic():
    assert result("arithmetic.evaluate", {"expression": "1/2 + 3/4 * 2"})["exact"] == "2"


def test_arithmetic_supports_persian_digits_and_decimal_separator():
    assert result("arithmetic.evaluate", {"expression": "۱٫۵ + ۲٫۲۵"})["exact"] == "15/4"


def test_arithmetic_supports_powers_and_parentheses():
    assert result("arithmetic.evaluate", {"expression": "(2+3)^3"})["exact"] == "125"


def test_arithmetic_rejects_binary_float_payloads():
    output = solve("percentage.of", {"percent": 12.5, "value": 80})
    assert output["status"] == "invalid_input"
    assert output["code"] == "invalid_number"


def test_fraction_simplification_normalizes_negative_denominator():
    output = result("fraction.simplify", {"numerator": 42, "denominator": -56})
    assert output["exact"] == "-3/4"
    assert output["numerator"] == -3
    assert output["denominator"] == 4


def test_fraction_simplification_rejects_zero_denominator():
    output = solve("fraction.simplify", {"numerator": 1, "denominator": 0})
    assert output["status"] == "invalid_input"
    assert output["code"] == "division_by_zero"


def test_percentage_of():
    assert result("percentage.of", {"percent": 15, "value": 240})["exact"] == "36"


def test_percentage_change():
    output = result("percentage.change", {"old": 80, "new": 100})
    assert output["exact_percent"] == "25"
    assert output["direction"] == "increase"


def test_percentage_change_rejects_zero_baseline():
    output = solve("percentage.change", {"old": 0, "new": 3})
    assert output["code"] == "zero_baseline"


def test_ratio_simplification_with_multiple_parts():
    assert result("ratio.simplify", {"values": [12, 18, 30]})["exact"] == "2:3:5"


def test_ratio_simplification_supports_fractional_parts():
    assert result("ratio.simplify", {"values": ["1/2", "3/4"]})["exact"] == "2:3"


def test_ratio_all_zero_is_rejected():
    assert solve("ratio.simplify", {"values": [0, 0]})["code"] == "zero_ratio"


def test_ratio_split_conserves_total_exactly():
    output = result("ratio.split", {"values": [2, 3, 5], "total": 200})
    assert output["exact_shares"] == ["40", "60", "100"]
    assert output["sum_check"] == "200"


@pytest.mark.parametrize(
    ("operation", "data", "expected"),
    [
        ("number_theory.gcd", {"values": [84, 126, 210]}, "42"),
        ("number_theory.lcm", {"values": [12, 18, 30]}, "180"),
        ("combinatorics.factorial", {"n": 6}, "720"),
        ("combinatorics.permutation", {"n": 8, "r": 3}, "336"),
        ("combinatorics.combination", {"n": 8, "r": 3}, "56"),
    ],
)
def test_number_theory_and_discrete_math_operations(operation, data, expected):
    assert result(operation, data)["exact"] == expected


def test_prime_test():
    assert result("number_theory.is_prime", {"value": 997})["is_prime"] is True
    assert result("number_theory.is_prime", {"value": 999})["is_prime"] is False


def test_prime_factorization():
    output = result("number_theory.factorize", {"value": 360})
    assert output["exact"] == "2^3 × 3^2 × 5"
    assert output["factors"] == [
        {"prime": 2, "exponent": 3},
        {"prime": 3, "exponent": 2},
        {"prime": 5, "exponent": 1},
    ]


def test_statistics_exact_descriptive_measures():
    output = result("statistics.describe", {"values": [1, 2, 2, 3, 4]})
    assert output["mean"] == "12/5"
    assert output["median"] == "2"
    assert output["modes"] == ["2"]
    assert output["range"] == "3"
    assert output["population_variance"] == "26/25"
    assert output["sample_variance"] == "13/10"


def test_statistics_multimodal_and_all_unique_cases():
    multi = result("statistics.describe", {"values": [1, 1, 2, 2, 3]})
    unique = result("statistics.describe", {"values": [1, 2, 3]})
    assert multi["modes"] == ["1", "2"]
    assert unique["modes"] == []


def test_probability_classical_exact():
    output = result("probability.classical", {"favorable": 3, "total": 8})
    assert output["exact"] == "3/8"
    assert output["percent"] == "75/2"


def test_probability_complement_union_and_conditional():
    assert result("probability.complement", {"p": "3/8"})["exact"] == "5/8"
    assert result("probability.union", {"p_a": "1/2", "p_b": "1/3", "p_intersection": "1/6"})["exact"] == "2/3"
    assert result("probability.conditional", {"p_intersection": "1/8", "p_b": "1/2"})["exact"] == "1/4"


def test_probability_product_requires_explicit_independence():
    denied = solve("probability.independent_product", {"p_a": "1/2", "p_b": "1/4", "independent": False})
    allowed = result("probability.independent_product", {"p_a": "1/2", "p_b": "1/4", "independent": True})
    assert denied["status"] == "unsupported_scope"
    assert allowed["exact"] == "1/8"


def test_probability_rejects_impossible_values():
    assert solve("probability.classical", {"favorable": 9, "total": 8})["status"] == "invalid_input"
    assert solve("probability.complement", {"p": "3/2"})["code"] == "probability_out_of_range"


@pytest.mark.parametrize(
    ("operation", "data", "expected"),
    [
        ("geometry.area", {"shape": "square", "dimensions": {"side": 4}}, "16"),
        ("geometry.area", {"shape": "rectangle", "dimensions": {"length": 5, "width": 3}}, "15"),
        ("geometry.area", {"shape": "triangle", "dimensions": {"base": 10, "height": 6}}, "30"),
        ("geometry.area", {"shape": "trapezoid", "dimensions": {"base1": 5, "base2": 9, "height": 4}}, "28"),
        ("geometry.area", {"shape": "parallelogram", "dimensions": {"base": 7, "height": 3}}, "21"),
        ("geometry.area", {"shape": "rhombus", "dimensions": {"diagonal1": 6, "diagonal2": 8}}, "24"),
        ("geometry.perimeter", {"shape": "rectangle", "dimensions": {"length": 5, "width": 3}}, "16"),
        ("geometry.volume", {"shape": "cube", "dimensions": {"side": 3}}, "27"),
        ("geometry.volume", {"shape": "cuboid", "dimensions": {"length": 2, "width": 3, "height": 4}}, "24"),
        ("geometry.surface_area", {"shape": "sphere", "dimensions": {"radius": 3}}, "36π"),
    ],
)
def test_geometry_formulas(operation, data, expected):
    assert result(operation, data)["exact"] == expected


def test_geometry_circle_uses_symbolic_pi_and_approximation():
    output = result("geometry.area", {"shape": "circle", "dimensions": {"radius": 2}})
    assert output["exact"] == "4π"
    assert output["decimal_approximation"].startswith("12.566370614359")


def test_geometry_heron_formula_and_triangle_inequality():
    assert result("geometry.area", {"shape": "triangle", "dimensions": {"a": 3, "b": 4, "c": 5}})["exact"] == "6"
    invalid = solve("geometry.area", {"shape": "triangle", "dimensions": {"a": 1, "b": 2, "c": 3}})
    assert invalid["code"] == "invalid_triangle"


def test_polynomial_simplification_and_sparse_evaluation():
    assert result("algebra.polynomial.simplify", {"expression": "2x^2 + 3x - 4 + x^2 - 5x + 1"})["exact"] == "3*x^2 - 2*x - 3"
    assert result("algebra.polynomial.evaluate", {"expression": "x^2 + 1", "at": 3})["exact"] == "10"


def test_polynomial_solver_linear_and_quadratic_cases():
    assert result("algebra.polynomial.solve", {"equation": "2x + 4 = 0"})["roots"] == ["-2"]
    assert result("algebra.polynomial.solve", {"equation": "x^2 - 5x + 6 = 0"})["roots"] == ["2", "3"]
    assert result("algebra.polynomial.solve", {"equation": "x^2 - 4x + 4 = 0"})["solution_type"] == "one_real_repeated"
    assert result("algebra.polynomial.solve", {"equation": "x^2 + 1 = 0"})["solution_type"] == "two_complex"


def test_polynomial_solver_real_irrational_roots_have_two_distinct_exact_forms():
    output = result("algebra.polynomial.solve", {"equation": "x^2 - 2 = 0"})
    assert output["solution_type"] == "two_real_irrational"
    assert len(output["roots"]) == 2
    assert output["roots"][0] != output["roots"][1]
    assert len(output["approximate_roots"]) == 2


def test_polynomial_solver_constant_equations():
    assert result("algebra.polynomial.solve", {"equation": "0=0"})["solution_type"] == "all_real"
    assert result("algebra.polynomial.solve", {"equation": "1=0"})["solution_type"] == "no_solution"


def test_polynomial_parser_rejects_multiple_variables_and_non_polynomial_division():
    assert solve("algebra.polynomial.simplify", {"expression": "x+y"})["status"] == "unsupported_scope"
    assert solve("algebra.polynomial.simplify", {"expression": "1/x"})["status"] == "unsupported_scope"


def test_polynomial_parser_rejects_ambiguous_implicit_product_after_division():
    output = solve("algebra.polynomial.simplify", {"expression": "3/4x"})
    assert output["status"] == "unsupported_scope"
    assert output["code"] == "ambiguous_implicit_product_after_division"


def test_polynomial_degree_and_power_are_bounded():
    assert solve("algebra.polynomial.simplify", {"expression": "x^99"})["status"] == "unsupported_scope"
    assert solve("algebra.polynomial.solve", {"equation": "x^3-1=0"})["status"] == "unsupported_scope"


def test_derivative_integral_and_definite_integral():
    assert result("algebra.polynomial.derivative", {"expression": "3x^3-2x+7"})["exact"] == "9*x^2 - 2"
    assert result("calculus.polynomial.integral", {"expression": "2x+3"})["exact"] == "x^2 + 3*x + C"
    assert result("calculus.polynomial.definite_integral", {"expression": "2x", "lower": 0, "upper": 3})["exact"] == "9"


def test_matrix_determinant_and_linear_system_unique_solution():
    assert result("linear_algebra.determinant", {"matrix": [[2, 1], [1, -1]]})["exact"] == "-3"
    output = result("linear_algebra.solve_system", {"matrix": [[2, 1], [1, -1]], "vector": [5, 1]})
    assert output["solution_type"] == "unique"
    assert output["solution"] == ["2", "1"]


def test_matrix_solver_distinguishes_infinite_and_no_solution():
    infinite = result("linear_algebra.solve_system", {"matrix": [[1, 1], [2, 2]], "vector": [2, 4]})
    inconsistent = result("linear_algebra.solve_system", {"matrix": [[1, 1], [2, 2]], "vector": [2, 5]})
    assert infinite["solution_type"] == "infinitely_many"
    assert inconsistent["solution_type"] == "no_solution"


def test_matrix_solver_rejects_ragged_or_oversized_input():
    assert solve("linear_algebra.solve_system", {"matrix": [[1, 2], [3]], "vector": [1, 2]})["status"] == "invalid_input"
    too_large = [[1 for _ in range(7)] for _ in range(7)]
    assert solve("linear_algebra.determinant", {"matrix": too_large})["status"] == "invalid_input"


@pytest.mark.parametrize(
    ("function", "angle", "expected"),
    [
        ("sin", 30, "1/2"),
        ("sin", 120, "√3/2"),
        ("sin", 210, "-1/2"),
        ("cos", 120, "-1/2"),
        ("cos", 240, "-1/2"),
        ("cos", 300, "1/2"),
        ("tan", 45, "1"),
        ("tan", 210, "√3/3"),
        ("tan", 135, "-1"),
    ],
)
def test_trigonometric_special_angles_and_quadrants(function, angle, expected):
    assert result("trigonometry.special_angle", {"function": function, "angle_degrees": angle})["exact"] == expected


def test_trigonometry_rejects_undefined_and_unlisted_angles():
    assert solve("trigonometry.special_angle", {"function": "tan", "angle_degrees": 90})["code"] == "undefined_trigonometric_value"
    assert solve("trigonometry.special_angle", {"function": "sin", "angle_degrees": 17})["status"] == "unsupported_scope"


def test_unsupported_operation_fails_closed():
    output = solve("topology.classify", {"space": "R2"})
    assert output["status"] == "unsupported_scope"
    assert output["code"] == "unsupported_operation"


def test_payload_shape_and_unknown_fields_are_rejected():
    assert solve_math_request({"operation": "arithmetic.evaluate", "data": {}, "admin": True})["status"] == "invalid_input"
    assert solve("fraction.simplify", {"numerator": 1, "denominator": 2, "extra": "secret"})["code"] == "unknown_fields"


def test_untrusted_code_and_prompt_injection_text_are_not_executed_or_reflected():
    hostile = "__import__('os').system('echo hacked')"
    output = solve("arithmetic.evaluate", {"expression": hostile})
    assert output["status"] in {"invalid_input", "unsupported_scope"}
    assert "hacked" not in str(output)
    assert "__import__" not in str(output)


def test_input_payload_schema_is_closed_and_versioned():
    import json
    from pathlib import Path

    schema = json.loads((Path(__file__).resolve().parents[1] / "schemas" / "math_workbench_output_v1.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    output = solve("algebra.polynomial.solve", {"equation": "x^2-5x+6=0"})
    Draft202012Validator(schema).validate(output)


def test_registry_contains_one_domain_for_every_supported_operation():
    for operation, (_domain, handler) in OPERATIONS.items():
        assert callable(handler), operation
        assert "." in operation, operation


def test_exact_and_irrational_square_roots():
    assert result("arithmetic.sqrt", {"value": "81/16"})["exact"] == "9/4"
    irrational = result("arithmetic.sqrt", {"value": 2})
    assert irrational["exact"] == "√(2)"
    assert irrational["decimal_approximation"].startswith("1.414213562373")
    assert solve("arithmetic.sqrt", {"value": -1})["status"] == "unsupported_scope"


def test_linear_and_quadratic_inequalities():
    linear = result("algebra.inequality.solve", {"inequality": "x-2>0"})
    assert linear["solution_set"] == "(2, +∞)"
    quadratic = result("algebra.inequality.solve", {"inequality": "x^2-5x+6>=0"})
    assert quadratic["solution_set"] == "(−∞, 2] ∪ [3, +∞)"
    inside = result("algebra.inequality.solve", {"inequality": "-x^2+5x-6>0"})
    assert inside["solution_set"] == "(2, 3)"


def test_inequality_constant_repeated_root_and_not_equal_cases():
    all_real = result("algebra.inequality.solve", {"inequality": "x^2+1>0"})
    assert all_real["solution_set"] == "(−∞, +∞)"
    point = result("algebra.inequality.solve", {"inequality": "x^2-4x+4<=0"})
    assert point["solution_set"] == "[2, 2]"
    excluded = result("algebra.inequality.solve", {"inequality": "x^2-4!=0"})
    assert excluded["solution_set"] == "(−∞, -2) ∪ (-2, 2) ∪ (2, +∞)"
    assert len(excluded["intervals"]) == 3


def test_inequality_irrational_roots_and_unsupported_degree():
    irrational = result("algebra.inequality.solve", {"inequality": "x^2-2<0"})
    assert irrational["intervals"][0]["lower"] is not None
    assert irrational["intervals"][0]["upper"] is not None
    assert solve("algebra.inequality.solve", {"inequality": "x^3>0"})["status"] == "unsupported_scope"


def test_arithmetic_and_geometric_sequences():
    arithmetic = result("sequences.arithmetic", {"first": 2, "difference": 3, "n": 5})
    geometric = result("sequences.geometric", {"first": 2, "ratio": 3, "n": 4})
    assert arithmetic["nth_term"] == "14" and arithmetic["sum_first_n"] == "40"
    assert geometric["nth_term"] == "54" and geometric["sum_first_n"] == "80"


def test_coordinate_geometry_operations():
    assert result("coordinate_geometry.midpoint", {"point1": [0, 0], "point2": [4, 6]})["exact"] == ["2", "3"]
    assert result("coordinate_geometry.distance", {"point1": [0, 0], "point2": [3, 4]})["exact"] == "5"
    line = result("coordinate_geometry.slope", {"point1": [0, 1], "point2": [2, 5]})
    assert line["slope"] == "2" and line["y_intercept"] == "1"
    vertical = result("coordinate_geometry.slope", {"point1": [3, 1], "point2": [3, 5]})
    assert vertical["line_type"] == "vertical"


def test_vector_operations_in_two_and_three_dimensions():
    assert result("vectors.add", {"a": [1, 2], "b": [3, 4]})["exact"] == ["4", "6"]
    assert result("vectors.dot", {"a": [1, 2, 3], "b": [4, 5, 6]})["exact"] == "32"
    assert result("vectors.cross", {"a": [1, 2, 3], "b": [4, 5, 6]})["exact"] == ["-3", "6", "-3"]
    assert result("vectors.magnitude", {"a": [3, 4]})["exact"] == "5"
    assert solve("vectors.dot", {"a": [1, 2], "b": [1, 2, 3]})["code"] == "vector_dimension_mismatch"


def test_matrix_inverse_and_singular_matrix():
    inverse = result("linear_algebra.inverse", {"matrix": [[1, 2], [3, 4]]})
    assert inverse["invertible"] is True
    assert inverse["exact"] == [["-2", "1"], ["3/2", "-1/2"]]
    singular = result("linear_algebra.inverse", {"matrix": [[1, 2], [2, 4]]})
    assert singular["invertible"] is False


def test_all_new_operations_are_in_registry():
    expected = {
        "arithmetic.sqrt", "algebra.inequality.solve", "sequences.arithmetic", "sequences.geometric",
        "coordinate_geometry.midpoint", "coordinate_geometry.distance", "coordinate_geometry.slope",
        "vectors.add", "vectors.subtract", "vectors.dot", "vectors.cross", "vectors.magnitude",
        "linear_algebra.inverse",
    }
    assert expected <= set(OPERATIONS)


def test_complex_arithmetic_exact_operations():
    a = {"real": "1", "imaginary": "2"}
    b = {"real": "3", "imaginary": "-1"}
    assert result("complex.add", {"a": a, "b": b})["exact"] == "4 + i"
    assert result("complex.subtract", {"a": a, "b": b})["exact"] == "-2 + 3i"
    assert result("complex.multiply", {"a": a, "b": b})["exact"] == "5 + 5i"
    assert result("complex.divide", {"a": a, "b": b})["exact"] == "1/10 + 7/10i"
    assert result("complex.conjugate", {"value": a})["exact"] == "1 - 2i"
    assert result("complex.conjugate", {"value": {"real": 0, "imaginary": 1}})["exact"] == "-i"
    assert result("complex.modulus", {"value": a})["exact"] == "√(5)"
    assert result("complex.power_integer", {"value": a, "exponent": 2})["exact"] == "-3 + 4i"

def test_complex_division_by_zero_and_negative_power_guard():
    zero = {"real": 0, "imaginary": 0}
    one = {"real": 1, "imaginary": 0}
    assert solve("complex.divide", {"a": one, "b": zero})["code"] == "complex_division_by_zero"
    assert solve("complex.power_integer", {"value": zero, "exponent": -1})["code"] == "complex_zero_negative_power"


def test_geometric_sequence_guards_excessive_exact_output_size():
    huge_ratio = str(2 ** 100)
    output = solve("sequences.geometric", {"first": 1, "ratio": huge_ratio, "n": 500})
    assert output["status"] == "unsupported_scope"
    assert output["code"] == "result_too_large"


def test_complex_power_guards_excessive_exact_output_size():
    output = solve("complex.power_integer", {"value": {"real": str(2 ** 130), "imaginary": 0}, "exponent": 100})
    assert output["status"] == "unsupported_scope"
    assert output["code"] == "result_too_large"
