from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import threading

import pytest

from fahmyar_core.math_isolation import (
    MAX_WORKER_INPUT_BYTES,
    MathIsolationBusy,
    MathIsolationInputError,
    execute_isolated_math_request,
)
from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result


UNKNOWN_FIXTURES = {
    "algebra.polynomial.solve": {"equation": "x^2-2=0"},
    "calculus.derivative": {"expression": "exp(x)*sin(x)", "variable": "x", "order": 2},
    "calculus.integral": {"expression": "exp(-x^2)", "variable": "x"},
    "school.solve_equation": {"equation": "sin(x)=0", "variable": "x"},
    "symbolic.cancel": {"expression": "(x^2-1)/(x-1)"},
    "symbolic.simplify": {"expression": "(x^2-1)/(x-1)"},
}


def _solve_and_verify(operation, data):
    output = solve_math_request({"operation": operation, "data": data})
    return output, verify_math_result(operation, data, output)


@pytest.mark.parametrize("operation,data", UNKNOWN_FIXTURES.items())
def test_batch19_closes_each_prior_catalog_unknown(operation, data):
    output, verification = _solve_and_verify(operation, data)
    assert output["status"] == "solved"
    assert verification.status == "pass", verification.to_dict()


def test_polynomial_verifier_handles_irrational_and_complex_roots():
    for equation in ("x^2-2=0", "x^2+1=0", "x^2-4=0", "2x-1=0"):
        data = {"equation": equation}
        output, verification = _solve_and_verify("algebra.polynomial.solve", data)
        assert verification.status == "pass", (equation, output, verification.to_dict())


def test_polynomial_verifier_rejects_tampered_root_and_approximation():
    data = {"equation": "x^2-2=0"}
    output = solve_math_request({"operation": "algebra.polynomial.solve", "data": data})
    bad_root = {**output, "result": {**output["result"], "roots": ["1", "2"]}}
    assert verify_math_result("algebra.polynomial.solve", data, bad_root).status == "fail"
    bad_approx = {**output, "result": {**output["result"], "approximate_roots": ["9", "10"]}}
    assert verify_math_result("algebra.polynomial.solve", data, bad_approx).status == "fail"


def test_infinite_equation_set_verifier_rejects_tampered_canonical_set():
    data = {"equation": "sin(x)=0", "variable": "x"}
    output = solve_math_request({"operation": "school.solve_equation", "data": data})
    tampered = {**output, "result": {**output["result"], "solution_set": "Reals"}}
    assert verify_math_result("school.solve_equation", data, tampered).status == "fail"


def test_derivative_verifier_checks_transcendental_output_and_tampering():
    data = {"expression": "exp(x)*sin(x)", "variable": "x", "order": 2}
    output = solve_math_request({"operation": "calculus.derivative", "data": data})
    assert verify_math_result("calculus.derivative", data, output).status == "pass"
    tampered = {**output, "result": {**output["result"], "exact": "exp(x)*sin(x)"}}
    assert verify_math_result("calculus.derivative", data, tampered).status == "fail"


def test_antiderivative_verifier_checks_erf_and_keeps_incomplete_unknown():
    data = {"expression": "exp(-x^2)", "variable": "x"}
    output = solve_math_request({"operation": "calculus.integral", "data": data})
    assert verify_math_result("calculus.integral", data, output).status == "pass"
    incomplete = {**output, "result": {**output["result"], "evaluation_complete": False}}
    assert verify_math_result("calculus.integral", data, incomplete).status == "unknown"
    tampered = {**output, "result": {**output["result"], "exact": "x"}}
    assert verify_math_result("calculus.integral", data, tampered).status == "fail"


def test_rational_symbolic_verifier_preserves_original_domain_exclusions():
    data = {"expression": "(x^2-1)/(x-1)"}
    output = solve_math_request({"operation": "symbolic.cancel", "data": data})
    assert output["result"]["domain_constraints"] == ["x - 1 != 0"]
    assert verify_math_result("symbolic.cancel", data, output).status == "pass"
    tampered = {**output, "result": {**output["result"], "domain_constraints": []}}
    assert verify_math_result("symbolic.cancel", data, tampered).status == "fail"


def test_rational_symbolic_verifier_rejects_wrong_equivalent_candidate():
    data = {"expression": "(x^2-1)/(x-1)"}
    output = solve_math_request({"operation": "symbolic.simplify", "data": data})
    tampered = {**output, "result": {**output["result"], "exact": "x + 2"}}
    assert verify_math_result("symbolic.simplify", data, tampered).status == "fail"


def test_worker_runs_solver_and_verifier_under_hard_resource_limits():
    solver, verification, controls = execute_isolated_math_request({
        "operation": "calculus.integral",
        "data": {"expression": "exp(-x^2)", "variable": "x"},
    })
    assert solver["status"] == "solved"
    assert verification["status"] == "pass"
    assert verification["verifier_id"].startswith("sympy-antiderivative")
    assert controls["memory_enforced"] is True
    assert controls["cpu_seconds"] == 8
    assert 0 < controls["peak_rss_bytes"] <= 768 * 1024 * 1024
    assert 0 <= controls["cpu_used_seconds"] < 8


def test_worker_rejects_oversized_input_before_launch():
    with pytest.raises(MathIsolationInputError):
        execute_isolated_math_request({"operation": "x" * 100, "data": {"payload": "a" * MAX_WORKER_INPUT_BYTES}})


def test_multiple_simultaneous_requests_are_bounded_and_results_are_consistent():
    barrier = threading.Barrier(3)
    requests = [
        {"operation": "calculus.derivative", "data": {"expression": f"exp(x)*sin({i+1}*x)", "variable": "x", "order": 2}}
        for i in range(3)
    ]

    def run(payload):
        barrier.wait(timeout=5)
        try:
            solver, verification, _controls = execute_isolated_math_request(payload)
            return (solver.get("status"), verification.get("status"))
        except MathIsolationBusy:
            return ("busy", "not_run")

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(run, requests))
    assert all(item in {("solved", "pass"), ("busy", "not_run")} for item in results)
    assert any(item == ("solved", "pass") for item in results)


def test_derivative_verifier_supports_engine_maximum_order_eight():
    data = {"expression": "exp(x)*sin(x)", "variable": "x", "order": 8}
    output, verification = _solve_and_verify("calculus.derivative", data)
    assert output["status"] == "solved"
    assert verification.status == "pass", verification.to_dict()


def test_definite_polynomial_integral_is_verified_and_tampering_fails():
    data = {"expression": "x^4+2*x^2+1", "variable": "x", "lower": "-2", "upper": "3"}
    output, verification = _solve_and_verify("calculus.integral", data)
    assert output["status"] == "solved"
    assert output["result"]["exact"] == "250/3"
    assert verification.status == "pass", verification.to_dict()
    tampered = {**output, "result": {**output["result"], "exact": "83"}}
    assert verify_math_result("calculus.integral", data, tampered).status == "fail"


def test_non_polynomial_definite_integral_remains_unknown_when_not_in_verified_scope():
    data = {"expression": "exp(-x^2)", "variable": "x", "lower": "0", "upper": "1"}
    output, verification = _solve_and_verify("calculus.integral", data)
    assert output["status"] == "solved"
    assert verification.status == "unknown"


def test_symbolic_parser_accepts_upper_bound_complexity_and_rejects_overflow():
    from fahmyar_core.advanced_math import AdvancedMathError, SafeSymbolicParser

    within_limit = "+".join(["x"] * 75)
    parsed = SafeSymbolicParser(within_limit).parse()
    assert str(parsed) == "75*x"

    over_token_limit = "+".join(["x"] * 76)
    with pytest.raises(AdvancedMathError) as exc:
        SafeSymbolicParser(over_token_limit)
    assert exc.value.code == "too_many_tokens"

    with pytest.raises(AdvancedMathError) as exc:
        SafeSymbolicParser("a+b+c+d+f").parse()
    assert exc.value.code == "too_many_variables"

    with pytest.raises(AdvancedMathError) as exc:
        SafeSymbolicParser("x" * 421)
    assert exc.value.code == "expression_too_long"


def test_isolation_exports_measured_worker_interval():
    solver, verification, controls = execute_isolated_math_request({
        "operation": "algebra.polynomial.solve",
        "data": {"equation": "x^2-2=0"},
    })
    assert solver["status"] == "solved"
    assert verification["status"] == "pass"
    assert controls["worker_started_monotonic"] < controls["worker_finished_monotonic"]
    assert controls["worker_duration_seconds"] > 0


def test_two_worker_requests_overlap_and_third_request_is_bounded():
    barrier = threading.Barrier(3)
    requests = [
        {"operation": "calculus.integral", "data": {"expression": "exp(-x^2)", "variable": "x"}},
        {"operation": "calculus.derivative", "data": {"expression": "exp(x)*sin(x)", "variable": "x", "order": 8}},
        {"operation": "algebra.polynomial.solve", "data": {"equation": "x^2-2=0"}},
    ]

    def run(payload):
        barrier.wait(timeout=5)
        try:
            _solver, verification, controls = execute_isolated_math_request(payload)
            return verification["status"], controls
        except MathIsolationBusy:
            return "busy", None

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(run, requests))

    accepted = [(status, controls) for status, controls in results if controls is not None]
    assert len(accepted) <= 2
    assert len(accepted) >= 1
    assert all(status in {"pass", "unknown"} for status, _ in accepted)
    intervals = [controls for _, controls in accepted]
    if len(intervals) == 2:
        a, b = intervals
        assert max(a["worker_started_monotonic"], b["worker_started_monotonic"]) < min(
            a["worker_finished_monotonic"], b["worker_finished_monotonic"]
        )
    assert sum(status == "busy" for status, _ in results) >= 1

