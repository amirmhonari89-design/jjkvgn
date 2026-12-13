import pytest
from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result

ODE_DATA = {
    "independent": "x",
    "dependent": "y",
    "terms": [
        {"order": 2, "coefficient": "1"},
        {"order": 0, "coefficient": "9"},
    ],
    "rhs": "0",
}

CASES = [
    ("calculus.limit", {"expression": "sin(x)/x", "variable": "x", "point": "0"}),
    ("calculus.limit", {"expression": "x**2", "variable": "x", "point": "2", "direction": "+"}),
    ("calculus.series", {"expression": "exp(x)", "variable": "x", "point": "0", "order": 7}),
    ("differential_equations.solve_linear_ode", ODE_DATA),
    ("logic.truth_table", {"expression": "(p -> q) <-> (!q -> !p)"}),
    ("number_theory.is_prime", {"value": 97}),
    ("number_theory.is_prime", {"value": 997}),
    ("number_theory.is_prime", {"value": 999}),
    ("number_theory.factorize", {"value": 360}),
    ("number_theory.factorize", {"value": 1}),
    ("proof.verify_identity", {"left": "(x**2-1)/(x-1)", "right": "x+1"}),
    ("proof.verify_identity", {"left": "x**2+1", "right": "x+1"}),
    ("statistics.correlation", {"x": [1, 2, 3], "y": [2, 4, 6]}),
    ("statistics.covariance", {"x": [1, 2, 3], "y": [2, 4, 6]}),
    ("statistics.linear_regression", {"x": [1, 2, 3], "y": [2, 4, 6]}),
]

@pytest.mark.parametrize("operation,data", CASES)
def test_batch10_operations_verify(operation, data):
    output = solve_math_request({"operation": operation, "data": data})
    assert output.get("status") == "solved", output
    verdict = verify_math_result(operation, data, output)
    assert verdict.status == "pass", verdict.to_dict()

MUTATIONS = [
    ("calculus.limit", {"expression": "sin(x)/x", "variable": "x", "point": "0"}, "limit", "99"),
    ("logic.truth_table", {"expression": "p | !p"}, "tautology", False),
    ("number_theory.is_prime", {"value": 997}, "is_prime", False),
    ("number_theory.factorize", {"value": 360}, "factors", [{"prime": 2, "exponent": 1}]),
    ("proof.verify_identity", {"left": "x**2", "right": "x*x"}, "verified", False),
    ("statistics.covariance", {"x": [1, 2, 3], "y": [2, 4, 6]}, "exact", "999"),
    ("statistics.linear_regression", {"x": [1, 2, 3], "y": [2, 4, 6]}, "slope", "999"),
    ("differential_equations.solve_linear_ode", ODE_DATA, "solution", "Eq(y(x), 0)"),
]

@pytest.mark.parametrize("operation,data,field,bad_value", MUTATIONS)
def test_batch10_rejects_tampered_results(operation, data, field, bad_value):
    output = solve_math_request({"operation": operation, "data": data})
    assert output.get("status") == "solved", output
    output["result"][field] = bad_value
    verdict = verify_math_result(operation, data, output)
    assert verdict.status == "fail", verdict.to_dict()
