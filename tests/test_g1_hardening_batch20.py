from __future__ import annotations

import pytest

from fahmyar_core.math_isolation import MathIsolationTimeout, execute_isolated_math_request
from fahmyar_core.math_workbench import solve_math_request
from fahmyar_core.verification import verify_math_result


def test_repeated_quadratic_root_carries_zero_discriminant_and_verifies():
    data = {"equation": "x^2=0"}
    output = solve_math_request({"operation": "algebra.polynomial.solve", "data": data})
    assert output["result"]["roots"] == ["0"]
    assert output["result"]["discriminant"] == "0"
    assert verify_math_result("algebra.polynomial.solve", data, output).status == "pass"


def test_rational_polynomial_coefficients_are_not_misclassified_as_domain_restricted():
    derivative_data = {"expression": "sin(x)^2 + x^7/3", "variable": "x", "order": 4}
    derivative = solve_math_request({"operation": "calculus.derivative", "data": derivative_data})
    assert derivative["status"] == "solved"
    assert verify_math_result("calculus.derivative", derivative_data, derivative).status == "pass"

    integral_data = {"expression": "x^8/7 - 3*x^2 + 5", "variable": "x"}
    integral = solve_math_request({"operation": "calculus.integral", "data": integral_data})
    assert integral["status"] == "solved"
    assert verify_math_result("calculus.integral", integral_data, integral).status == "pass"

    definite_data = {"expression": "x^4 + 1/3*x^2", "variable": "x", "lower": "1/2", "upper": "5/2"}
    definite = solve_math_request({"operation": "calculus.integral", "data": definite_data})
    assert definite["status"] == "solved"
    assert verify_math_result("calculus.integral", definite_data, definite).status == "pass"


def test_rational_domain_verifier_accepts_removed_redundant_singularity_on_original_domain():
    data = {"expression": "(x^2-4)/(x^2-3*x+2)"}
    output = solve_math_request({"operation": "symbolic.cancel", "data": data})
    verification = verify_math_result("symbolic.cancel", data, output)
    assert verification.status == "pass", verification.to_dict()
    assert output["result"]["domain_constraints"] == ["(x - 2)*(x - 1) != 0"]


def test_rational_domain_verifier_rejects_new_exclusion_even_when_residual_is_zero():
    data = {"expression": "(x^2-1)/(x-1)"}
    output = solve_math_request({"operation": "symbolic.cancel", "data": data})
    tampered = {
        **output,
        "result": {
            **output["result"],
            "exact": "(x+1)*(x+2)/(x+2)",
        },
    }
    verification = verify_math_result("symbolic.cancel", data, tampered)
    assert verification.status == "fail"
    assert "candidate_introduces_new_domain_exclusions" in verification.reasons


def test_equation_with_rational_constant_denominator_remains_verifiable():
    data = {"equation": "x/2=3", "variable": "x"}
    output = solve_math_request({"operation": "school.solve_equation", "data": data})
    assert output["status"] == "solved"
    verification = verify_math_result("school.solve_equation", data, output)
    assert verification.status == "pass", verification.to_dict()


@pytest.mark.parametrize("a,b,c", [
    (1, 0, -2), (1, 0, 2), (1, 0, 0), (2, -3, 0),
    (3, 1, -1), (2, 1, 3), (4, -4, 1), (3, 2, -1),
    (2, 3, 5), (5, -4, 1), (7, 2, 4), (1, -6, 9),
    (1, 2, 1), (2, 5, 7), (4, 0, -1), (1, 0, -1),
    (6, -5, 1), (8, 4, 3),
])
def test_quadratic_verifier_property_matrix(a, b, c):
    data = {"equation": f"{a}*x^2+({b})*x+({c})=0"}
    output = solve_math_request({"operation": "algebra.polynomial.solve", "data": data})
    verification = verify_math_result("algebra.polynomial.solve", data, output)
    assert output["status"] == "solved"
    assert verification.status == "pass", (data, output, verification.to_dict())


def test_worker_wall_timeout_fails_closed(monkeypatch):
    import fahmyar_core.math_isolation as isolation

    class FakeConnection:
        def __init__(self):
            self.closed = False
            self.sent = False
        def send_bytes(self, _payload):
            self.sent = True
        def poll(self, _timeout):
            return False
        def close(self):
            self.closed = True

    class FakeProcess:
        def __init__(self, **_kwargs):
            self.alive = True
            self.terminated = False
            self.closed = False
        def start(self):
            pass
        def terminate(self):
            self.terminated = True
            self.alive = False
        def join(self, timeout=None):
            pass
        def is_alive(self):
            return self.alive
        @property
        def exitcode(self):
            return -15 if self.terminated else None
        def close(self):
            self.closed = True

    class FakeContext:
        def __init__(self):
            self.parent = FakeConnection()
            self.child = FakeConnection()
            self.process = None
        def Pipe(self, duplex=True):
            assert duplex is True
            return self.parent, self.child
        def Process(self, target, args, daemon):
            assert callable(target) and daemon is True
            self.process = FakeProcess(target=target, args=args, daemon=daemon)
            return self.process

    context = FakeContext()
    monkeypatch.setattr(isolation, "WORKER_TIMEOUT_SECONDS", 0.001)
    monkeypatch.setattr(isolation.multiprocessing, "get_context", lambda _method: context)
    with pytest.raises(MathIsolationTimeout):
        execute_isolated_math_request({
            "operation": "calculus.derivative",
            "data": {"expression": "exp(x)*sin(x)", "variable": "x", "order": 8},
        })
    assert context.process.terminated is True
    assert context.process.closed is True
    assert context.parent.closed is True
    assert context.child.closed is True
