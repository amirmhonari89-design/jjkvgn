from __future__ import annotations

from pathlib import Path
import inspect
import json

import pytest
from jsonschema import Draft202012Validator

from fahmyar_core.advanced_math import ADVANCED_OPERATIONS, ENGINE_SUBVERSION, parse_expr_safe
from fahmyar_core.math_workbench import solve_math_request, supported_math_operations

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas" / "math_workbench_output_v1.json").read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)


SAMPLES = {
    "symbolic.simplify": {"expression": "(x^2-1)/(x-1)"},
    "symbolic.expand": {"expression": "(x+1)^3"},
    "symbolic.factor": {"expression": "x^2-5x+6"},
    "symbolic.cancel": {"expression": "(x^2-1)/(x-1)"},
    "symbolic.apart": {"expression": "1/(x*(x+1))"},
    "school.solve_equation": {"equation": "sin(x)=0", "variable": "x"},
    "school.solve_inequality": {"inequality": "x^2-4>=0", "variable": "x"},
    "school.solve_system": {"equations": ["2x+y=5", "x-y=1"], "variables": ["x", "y"]},
    "school.function_domain": {"expression": "1/(x-2)", "variable": "x"},
    "school.function_range": {"expression": "x^2", "variable": "x", "domain": ["-2", "3"]},
    "school.evaluate_function": {"expression": "sin(x)+x^2", "substitutions": {"x": "pi/2"}},
    "calculus.limit": {"expression": "sin(x)/x", "variable": "x", "point": "0"},
    "calculus.derivative": {"expression": "exp(x)*sin(x)", "variable": "x", "order": 2},
    "calculus.integral": {"expression": "exp(-x^2)", "variable": "x"},
    "calculus.series": {"expression": "exp(x)", "variable": "x", "point": "0", "order": 7},
    "multivariable.gradient": {"expression": "x^2*y+sin(x*y)", "variables": ["x", "y"]},
    "multivariable.jacobian": {"expressions": ["x^2+y", "x*y"], "variables": ["x", "y"]},
    "multivariable.hessian": {"expression": "x^2*y+y^3", "variables": ["x", "y"]},
    "multivariable.divergence": {"components": ["x^2", "y^2"], "variables": ["x", "y"]},
    "multivariable.curl": {"components": ["-y", "x", "0"], "variables": ["x", "y", "z"]},
    "multivariable.laplacian": {"expression": "x^2+y^2", "variables": ["x", "y"]},
    "multivariable.double_integral": {"expression": "x+y", "variables": ["x", "y"], "bounds": [["0", "1"], ["0", "2"]]},
    "multivariable.critical_points": {"expression": "x^2+y^2", "variables": ["x", "y"]},
    "differential_equations.solve_linear_ode": {
        "independent": "x", "dependent": "y",
        "terms": [{"order": 2, "coefficient": "1"}, {"order": 0, "coefficient": "9"}],
        "rhs": "0",
    },
    "linear_algebra.eigenvalues": {"matrix": [[1, 2], [2, 1]]},
    "linear_algebra.eigenvectors": {"matrix": [[2, 0], [0, 3]]},
    "linear_algebra.rank": {"matrix": [[1, 2, 3], [2, 4, 6]]},
    "linear_algebra.rref": {"matrix": [[1, 2, 3], [2, 4, 6]]},
    "linear_algebra.nullspace": {"matrix": [[1, 2, 3], [2, 4, 6]]},
    "linear_algebra.diagonalize": {"matrix": [[1, 0], [0, 2]]},
    "linear_algebra.characteristic_polynomial": {"matrix": [[1, 2], [2, 1]], "variable": "l"},
    "linear_algebra.trace": {"matrix": [[1, 2], [2, 3]]},
    "statistics.linear_regression": {"x": [1, 2, 3], "y": [2, 4, 6]},
    "statistics.covariance": {"x": [1, 2, 3], "y": [2, 4, 6]},
    "statistics.correlation": {"x": [1, 2, 3], "y": [2, 4, 6]},
    "probability.distribution_summary": {"distribution": "normal", "parameters": {"mean": "0", "standard_deviation": "1"}, "at": "0"},
    "optimization.stationary_points": {"expression": "x^3-3x", "variable": "x"},
    "optimization.minimize_interval": {"expression": "(x-2)^2", "variable": "x", "lower": "0", "upper": "5"},
    "optimization.maximize_interval": {"expression": "x*(4-x)", "variable": "x", "lower": "0", "upper": "4"},
    "discrete.shortest_path": {"nodes": ["A", "B", "C"], "edges": [["A", "B", 2], ["B", "C", 3], ["A", "C", 10]], "start": "A", "goal": "C"},
}


@pytest.mark.parametrize("operation", sorted(op for op, (_domain, phase, _handler) in ADVANCED_OPERATIONS.items() if phase in {"B", "C"}))
def test_every_phase_b_c_operation_has_valid_synthetic_smoke(operation):
    output = solve_math_request({"operation": operation, "data": SAMPLES[operation]})
    assert output["status"] == "solved", (operation, output)
    assert output["phase"] in {"B", "C"}
    assert output["symbolic_engine_version"] == ENGINE_SUBVERSION
    VALIDATOR.validate(output)


def test_phase_b_c_operation_inventory_is_92_with_explicit_phase_counts():
    operations = supported_math_operations()
    operations = [item for item in operations if item["phase"] in {"B", "C"}]
    assert len(operations) == 92
    assert len({item["operation"] for item in operations}) == 92
    assert sum(item["phase"] == "B" for item in operations) == 64
    assert sum(item["phase"] == "C" for item in operations) == 28
    assert {op for op, (_domain, phase, _handler) in ADVANCED_OPERATIONS.items() if phase in {"B", "C"}} == set(SAMPLES)


def test_safe_parser_supports_school_math_and_exact_numbers():
    expr = parse_expr_safe("(۱٫۵ + ۲٫۵)x^2 + sin(pi/2)")
    assert str(expr) == "4.0*x**2 + 1" or str(expr) == "4*x**2 + 1"


@pytest.mark.parametrize("source", [
    "__import__('os').system('id')",
    "open('/etc/passwd').read()",
    "x.__class__",
    "lambda x: x+1",
    "[x for x in range(10)]",
    "x; import os",
])
def test_safe_parser_rejects_code_and_python_syntax(source):
    with pytest.raises(Exception):
        parse_expr_safe(source)


def test_safe_parser_rejects_whitespace_token_ambiguity_and_huge_power():
    with pytest.raises(Exception):
        parse_expr_safe("x y")
    with pytest.raises(Exception):
        parse_expr_safe("x^100000")


def test_equation_solver_uses_real_domain_and_reports_infinite_solution_set():
    output = solve_math_request({"operation": "school.solve_equation", "data": {"equation": "sin(x)=0", "variable": "x"}})
    assert output["status"] == "solved"
    assert "ImageSet" in output["result"]["solution_set"]


def test_system_solver_supports_multiple_variables():
    output = solve_math_request({"operation": "school.solve_system", "data": {"equations": ["2x+y=5", "x-y=1"], "variables": ["x", "y"]}})
    assert output["status"] == "solved"
    assert output["result"]["solutions"] == [{"x": "2", "y": "1"}]


def test_integral_that_cannot_be_expressed_elementarily_is_not_claimed_as_failure():
    output = solve_math_request({"operation": "calculus.integral", "data": {"expression": "exp(-x^2)", "variable": "x"}})
    assert output["status"] == "solved"
    assert output["result"]["evaluation_complete"] is True
    assert "erf" in output["result"]["exact"]


def test_unevaluated_integral_is_explicitly_labelled_when_present():
    output = solve_math_request({"operation": "calculus.integral", "data": {"expression": "sin(x^x)", "variable": "x"}})
    assert output["status"] == "solved"
    assert isinstance(output["result"]["evaluation_complete"], bool)


def test_ode_solution_is_checked_by_substitution():
    output = solve_math_request({"operation": "differential_equations.solve_linear_ode", "data": SAMPLES["differential_equations.solve_linear_ode"]})
    assert output["status"] == "solved"
    assert output["result"]["verified_by_substitution"] is True


def test_rectangular_linear_algebra_is_supported_for_rank_and_nullspace():
    output = solve_math_request({"operation": "linear_algebra.rank", "data": {"matrix": [[1, 2, 3], [2, 4, 6]]}})
    assert output["status"] == "solved"
    assert output["result"]["rank"] == 1


def test_probability_rejects_non_integer_count_for_discrete_distribution():
    output = solve_math_request({"operation": "probability.distribution_summary", "data": {"distribution": "binomial", "parameters": {"n": 8, "p": "1/2"}, "at": "2.5"}})
    assert output["status"] == "invalid_input"
    assert output["code"] == "integer_value_required"


def test_sympy_safe_api_does_not_use_expression_evaluation_helpers():
    source = inspect.getsource(__import__("fahmyar_core.advanced_math", fromlist=["x"]))
    for forbidden in ("parse_expr(", "sympify(", "eval(", "exec(", "lambdify("):
        assert forbidden not in source


def test_binomial_requires_strict_integer_n_not_truncation():
    output = solve_math_request({
        "operation": "probability.distribution_summary",
        "data": {"distribution": "binomial", "parameters": {"n": 5.5, "p": "1/2"}},
    })
    assert output["status"] == "invalid_input"
    assert output["code"] == "integer_out_of_range"


@pytest.mark.parametrize("operation,data", [
    ("statistics.covariance", {"x": ["1", "x", "3"], "y": ["2", "4", "6"]}),
    ("statistics.correlation", {"x": ["1", "2", "3"], "y": ["2", "y", "6"]}),
    ("statistics.linear_regression", {"x": ["1", "2", "3"], "y": ["2", "oo", "6"]}),
])
def test_statistics_reject_non_finite_or_symbolic_samples(operation, data):
    output = solve_math_request({"operation": operation, "data": data})
    assert output["status"] == "invalid_input"
    assert output["code"] == "finite_real_required"


def test_ode_rhs_cannot_smuggle_dependent_symbol_as_independent_forcing():
    data = {
        "independent": "x", "dependent": "y",
        "terms": [{"order": 1, "coefficient": "1"}, {"order": 0, "coefficient": "-1"}],
        "rhs": "y",
    }
    output = solve_math_request({"operation": "differential_equations.solve_linear_ode", "data": data})
    assert output["status"] == "invalid_input"
    assert output["code"] == "ode_rhs_variables"


def test_ode_order_must_be_integer_not_float():
    data = {
        "independent": "x", "dependent": "y",
        "terms": [{"order": 1.5, "coefficient": "1"}],
        "rhs": "0",
    }
    output = solve_math_request({"operation": "differential_equations.solve_linear_ode", "data": data})
    assert output["status"] == "invalid_input"
    assert output["code"] == "integer_out_of_range"


def test_optimization_compares_candidate_values_exactly():
    output = solve_math_request({
        "operation": "optimization.minimize_interval",
        "data": {"expression": "x^2-2x", "variable": "x", "lower": "0", "upper": "2"},
    })
    assert output["status"] == "solved"
    assert output["result"]["x"] == "1"
    assert output["result"]["value"] == "-1"
    assert output["result"]["comparison_method"] == "exact_symbolic_order"


def test_two_sided_limit_accepts_matching_infinite_limits():
    output = solve_math_request({
        "operation": "calculus.limit",
        "data": {"expression": "1/x^2", "variable": "x", "point": "0", "direction": "both"},
    })
    assert output["status"] == "solved"
    assert output["result"]["two_sided_exists"] is True
    assert output["result"]["limit"] == "oo"


def test_parser_rejects_extreme_scientific_notation_before_number_construction():
    with pytest.raises(Exception):
        parse_expr_safe("1e1000000")


def test_matrix_characteristic_polynomial_has_valid_default_symbol():
    output = solve_math_request({
        "operation": "linear_algebra.characteristic_polynomial",
        "data": {"matrix": [[1, 0], [0, 2]]},
    })
    assert output["status"] == "solved"
    assert output["result"]["variables"] == ["t"]
    assert "t" in output["result"]["exact"]


def test_function_domain_refuses_undeclared_extra_variables():
    output = solve_math_request({
        "operation": "school.function_domain",
        "data": {"expression": "1/(x-y)", "variable": "x"},
    })
    assert output["status"] == "unsupported_scope"
    assert output["code"] == "multiple_variables"


def test_function_range_rejects_reversed_interval():
    output = solve_math_request({
        "operation": "school.function_range",
        "data": {"expression": "x^2", "variable": "x", "domain": ["2", "-2"]},
    })
    assert output["status"] == "invalid_input"
    assert output["code"] == "invalid_domain_bounds"


def test_ode_rejects_duplicate_initial_condition_key():
    data = {
        "independent": "x", "dependent": "y",
        "terms": [{"order": 2, "coefficient": "1"}, {"order": 0, "coefficient": "1"}],
        "rhs": "0",
        "initial_conditions": [
            {"order": 0, "point": "0", "value": "1"},
            {"order": 0, "point": "0", "value": "2"},
        ],
    }
    output = solve_math_request({"operation": "differential_equations.solve_linear_ode", "data": data})
    assert output["status"] == "invalid_input"
    assert output["code"] == "duplicate_initial_condition"


def test_interval_optimization_handles_no_stationary_point_inside_interval():
    output = solve_math_request({
        "operation": "optimization.minimize_interval",
        "data": {"expression": "x^2-6x-5", "variable": "x", "lower": "0", "upper": "2"},
    })
    assert output["status"] == "solved"
    assert output["result"]["x"] == "2"
    assert output["result"]["value"] == "-13"
    assert len(output["result"]["candidates"]) == 2


def test_general_transcendental_equations_are_solved_symbolically_with_real_domain():
    logarithm = solve_math_request({
        "operation": "school.solve_equation",
        "data": {"equation": "log(x)=2", "variable": "x"},
    })
    assert logarithm["status"] == "solved"
    assert "exp(2)" in logarithm["result"]["solution_set"] or "E**2" in logarithm["result"]["solution_set"]

    exponential = solve_math_request({
        "operation": "school.solve_equation",
        "data": {"equation": "exp(x)=5", "variable": "x"},
    })
    assert exponential["status"] == "solved"
    assert "log(5)" in exponential["result"]["solution_set"]


def test_transcendental_inequality_is_solved_on_real_domain():
    output = solve_math_request({
        "operation": "school.solve_inequality",
        "data": {"inequality": "sin(x)>0", "variable": "x"},
    })
    assert output["status"] == "solved"
    assert "Interval" in output["result"]["solution_set"] or "Union" in output["result"]["solution_set"] or "ImageSet" in output["result"]["solution_set"]


def test_indefinite_integral_exposes_arbitrary_constant():
    output = solve_math_request({
        "operation": "calculus.integral",
        "data": {"expression": "3x^2", "variable": "x"},
    })
    assert output["status"] == "solved"
    assert output["result"]["exact"] == "x**3"
    assert output["result"]["constant_of_integration"] == "C (arbitrary real constant)"
    assert output["result"]["display_expression"] == "x**3 + C"


def test_initial_value_problem_is_solved_with_initial_condition():
    data = {
        "independent": "x", "dependent": "y",
        "terms": [{"order": 1, "coefficient": "1"}, {"order": 0, "coefficient": "-2"}],
        "rhs": "0",
        "initial_conditions": [{"order": 0, "point": "0", "value": "3"}],
    }
    output = solve_math_request({"operation": "differential_equations.solve_linear_ode", "data": data})
    assert output["status"] == "solved"
    assert output["result"]["verified_by_substitution"] is True
    assert "3*exp(2*x)" in output["result"]["solution"]


def test_multivariable_operators_follow_vector_calculus_identities():
    divergence = solve_math_request({
        "operation": "multivariable.divergence",
        "data": {"components": ["x^2", "y^2", "z^2"], "variables": ["x", "y", "z"]},
    })
    assert divergence["status"] == "solved"
    assert divergence["result"]["exact"] == "2*x + 2*y + 2*z"

    curl = solve_math_request({
        "operation": "multivariable.curl",
        "data": {"components": ["-y/2", "x/2", "0"], "variables": ["x", "y", "z"]},
    })
    assert curl["status"] == "solved"
    assert curl["result"]["components"] == ["0", "0", "1"]
