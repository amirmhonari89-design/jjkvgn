from __future__ import annotations
from copy import deepcopy

from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result

OPERATION = "differential_equations.solve_linear_ode"
IVP = {
    "independent": "x", "dependent": "y", "rhs": "x",
    "terms": [{"order": 2, "coefficient": "1"}, {"order": 0, "coefficient": "1"}],
    "initial_conditions": [
        {"order": 0, "point": "0", "value": "1"},
        {"order": 1, "point": "0", "value": "0"},
    ],
}


def solve(data):
    output = solve_math_request({"operation": OPERATION, "data": data})
    assert output["status"] == "solved", output
    return output


def test_complete_regular_ode_initial_value_problem_passes_independent_verifier():
    result = solve(IVP)
    verdict = verify_math_result(OPERATION, IVP, result)
    assert verdict.status == "pass"
    assert "initial_value_substitution" in verdict.checks
    assert verdict.evidence["initial_values_match"] is True
    assert verdict.evidence["no_arbitrary_constants"] is True


def test_tampered_ode_initial_value_solution_fails_verification():
    result = deepcopy(solve(IVP))
    result["result"]["solution"] = "Eq(y(x), x + cos(x))"
    verdict = verify_math_result(OPERATION, IVP, result)
    assert verdict.status == "fail"
    assert "ode_initial_value_solution_or_condition_mismatch" in verdict.reasons


def test_partial_ode_initial_conditions_remain_unknown():
    data = deepcopy(IVP)
    data["initial_conditions"] = [{"order": 0, "point": "0", "value": "1"}]
    verdict = verify_math_result(OPERATION, data, solve(data))
    assert verdict.status == "unknown"
    assert "complete_initial_condition_set_required" in verdict.reasons


def test_mixed_ode_initial_points_remain_unknown():
    data = deepcopy(IVP)
    data["initial_conditions"][1]["point"] = "1"
    verdict = verify_math_result(OPERATION, data, solve(data))
    assert verdict.status == "unknown"
    assert "initial_conditions_must_share_one_point" in verdict.reasons


def test_singular_leading_coefficient_at_initial_point_remains_unknown():
    import sympy as sp
    data = {
        "independent": "x", "dependent": "y", "rhs": "0",
        "terms": [{"order": 2, "coefficient": "x"}, {"order": 0, "coefficient": "1"}],
        "initial_conditions": [
            {"order": 0, "point": "0", "value": "0"},
            {"order": 1, "point": "0", "value": "0"},
        ],
    }
    x = sp.Symbol("x", real=True)
    y = sp.Function("y")(x)
    equation = sp.Eq(x * sp.diff(y, x, 2) + y, 0)
    synthetic_solver_output = {
        "status": "solved",
        "result": {
            "equation": sp.sstr(equation),
            "solution": "Eq(y(x), 0)",
            "verified_by_substitution": True,
            "order": 2,
            "constants_are_arbitrary_when_unconstrained": False,
        },
    }
    verdict = verify_math_result(OPERATION, data, synthetic_solver_output)
    assert verdict.status == "unknown"
    assert "ode_leading_coefficient_not_regular_at_initial_point" in verdict.reasons
