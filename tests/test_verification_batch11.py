from copy import deepcopy

import pytest

from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result

CASES = [
    ("algebra.polynomial.solve", {"equation": "x^2-5*x+6=0"}),
    ("complex.modulus", {"value": {"real": "3", "imaginary": "4"}}),
    ("multivariable.critical_points", {"expression": "x**2+y**2", "variables": ["x", "y"]}),
    ("numerical.adaptive_simpson_integral", {"expression": "x**2", "variable": "x", "lower": "0", "upper": "1", "tolerance": "1e-9"}),
    ("numerical.bisection", {"expression": "x**2-2", "variable": "x", "lower": "1", "upper": "2"}),
    ("numerical.linear_solve", {"matrix": [[3, 1], [1, 2]], "vector": [9, 8]}),
    ("numerical.newton", {"expression": "x**2-2", "variable": "x", "initial": "1.5"}),
    ("numerical.newton_system", {"equations": ["x**2+y**2-5", "x-y-1"], "variables": ["x", "y"], "initial": {"x": 2, "y": 1}}),
    ("numerical.rk4_ivp", {"rhs": "y", "independent": "x", "dependent": "y", "x0": "0", "y0": "1", "x_end": "1", "steps": 20}),
    ("numerical.simpson_integral", {"expression": "x**2", "variable": "x", "lower": "0", "upper": "1"}),
    ("numerical.trapezoid_integral", {"expression": "x**2", "variable": "x", "lower": "0", "upper": "1"}),
    ("statistics.mean_t_interval", {"sample_mean": "10", "sample_standard_deviation": "2", "sample_size": 25, "confidence": "0.95"}),
    ("statistics.mean_z_interval", {"sample_mean": "10", "population_sigma": "2", "sample_size": 25, "confidence": "0.95"}),
    ("statistics.one_sample_t_test", {"sample_mean": "10", "hypothesized_mean": "9", "sample_standard_deviation": "2", "sample_size": 25, "alternative": "two-sided"}),
    ("statistics.one_sample_z_test", {"sample_mean": "10", "hypothesized_mean": "9", "population_sigma": "2", "sample_size": 25, "alternative": "two-sided"}),
    ("statistics.proportion_wilson_interval", {"successes": 60, "sample_size": 100, "confidence": "0.95"}),
    ("statistics.welch_t_test", {"sample_a": [1, 2, 2, 3, 4], "sample_b": [2, 3, 4, 5, 6], "alternative": "two-sided"}),
    ("visualization.sample_function_2d", {"expression": "x**2", "variable": "x", "lower": -2, "upper": 2, "samples": 20}),
]


@pytest.mark.parametrize("operation,data", CASES)
def test_batch11_independent_positive_verification(operation, data):
    output = solve_math_request({"operation": operation, "data": data})
    assert output.get("status") == "solved", output
    verdict = verify_math_result(operation, data, output)
    assert verdict.status == "pass", verdict.to_dict()
    assert verdict.verifier_id == "independent-recomputation-and-invariants/1.0"


MUTATIONS = [
    ("algebra.polynomial.solve", "roots", ["2", "4"]),
    ("complex.modulus", "exact", "6"),
    ("multivariable.critical_points", "count", 0),
    ("numerical.adaptive_simpson_integral", "value_approx", "99"),
    ("numerical.bisection", "root_approx", "1.9"),
    ("numerical.linear_solve", "solution_approx", [2, 9]),
    ("numerical.newton", "root_approx", "1.5"),
    ("numerical.newton_system", "solution_approx", {"x": 2.1, "y": 1}),
    ("numerical.rk4_ivp", "y_end_approx", "99"),
    ("numerical.simpson_integral", "value_approx", "99"),
    ("numerical.trapezoid_integral", "value_approx", "99"),
    ("statistics.mean_t_interval", "lower", "99"),
    ("statistics.mean_z_interval", "lower", "99"),
    ("statistics.one_sample_t_test", "p_value_approx", "0.5"),
    ("statistics.one_sample_z_test", "z_statistic", "99"),
    ("statistics.proportion_wilson_interval", "upper", "2"),
    ("statistics.welch_t_test", "p_value_approx", "1"),
    ("visualization.sample_function_2d", "valid_samples", 1),
]


@pytest.mark.parametrize("operation,field,bad_value", MUTATIONS)
def test_batch11_rejects_tampered_results(operation, field, bad_value):
    data = deepcopy(dict(CASES)[operation])
    output = solve_math_request({"operation": operation, "data": data})
    assert output.get("status") == "solved", output
    output["result"][field] = bad_value
    verdict = verify_math_result(operation, data, output)
    assert verdict.status == "fail", verdict.to_dict()

EDGE_CASES = [
    ("complex.modulus", {"value": {"real": "1", "imaginary": "2"}}),
    ("multivariable.critical_points", {"expression": "(x**2-1)**2+y**2", "variables": ["x", "y"]}),
    ("numerical.adaptive_simpson_integral", {"expression": "sin(x)", "variable": "x", "lower": "0", "upper": "pi", "tolerance": "1e-9"}),
    ("numerical.bisection", {"expression": "x**3-1000", "variable": "x", "lower": "0", "upper": "100", "tolerance": "1e-10"}),
    ("numerical.newton_system", {"equations": ["x**2+y**2-5", "x-y-1"], "variables": ["x", "y"], "initial": {"x": "2.01", "y": "1.01"}}),
    ("statistics.mean_t_interval", {"sample_mean": "4", "sample_standard_deviation": "0", "sample_size": 12, "confidence": "0.99"}),
    ("statistics.mean_z_interval", {"sample_mean": "4", "population_sigma": "0", "sample_size": 12, "confidence": "0.95"}),
    ("statistics.welch_t_test", {"sample_a": [4, 5, 6, 7, 8], "sample_b": [1, 2, 2, 3, 4], "alternative": "greater"}),
    ("visualization.sample_function_2d", {"expression": "1/x", "variable": "x", "lower": -1, "upper": 1, "samples": 20}),
]


@pytest.mark.parametrize("operation,data", EDGE_CASES)
def test_batch11_supported_edge_cases(operation, data):
    output = solve_math_request({"operation": operation, "data": data})
    assert output.get("status") == "solved", output
    verdict = verify_math_result(operation, data, output)
    assert verdict.status == "pass", verdict.to_dict()


@pytest.mark.parametrize("operation,data,expected_status", [
    ("algebra.polynomial.solve", {"equation": "x^2-2=0"}, "pass"),
    ("algebra.polynomial.solve", {"equation": "x^2+1=0"}, "pass"),
    ("numerical.rk4_ivp", {"rhs": "y", "independent": "x", "dependent": "y", "x0": "0", "y0": "1", "x_end": "1", "steps": 2}, "unknown"),
])
def test_batch11_exactness_scope_is_explicit(operation, data, expected_status):
    output = solve_math_request({"operation": operation, "data": data})
    assert output.get("status") == "solved", output
    verdict = verify_math_result(operation, data, output)
    assert verdict.status == expected_status, verdict.to_dict()
