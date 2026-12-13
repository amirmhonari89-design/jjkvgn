from fastapi.testclient import TestClient

from fahmyar_core.math_result_policy import (
    assess_math_result,
    build_tool_result,
)


def test_verified_result_is_allowed():
    output = {"status": "solved", "result": {"exact": "5"}}
    decision = assess_math_result(output, {"status": "pass"})

    assert decision.answer_allowed is True
    assert decision.pipeline_status == "verified"


def test_unknown_verification_blocks_answer():
    output = {"status": "solved", "result": {"exact": "12345"}}
    decision = assess_math_result(output, {"status": "unknown"})

    assert decision.answer_allowed is False
    assert decision.pipeline_status == "verification_unknown"


def test_failed_verification_blocks_answer():
    output = {"status": "solved", "result": {"exact": "12345"}}
    decision = assess_math_result(output, {"status": "fail"})

    assert decision.answer_allowed is False
    assert decision.pipeline_status == "verification_failed"


def test_solver_failure_blocks_answer():
    output = {"status": "invalid_input", "code": "invalid"}
    decision = assess_math_result(output, {"status": "pass"})

    assert decision.answer_allowed is False
    assert decision.pipeline_status == "solver_not_solved"


def test_unverified_candidate_is_removed_from_model_tool_result():
    output = {
        "status": "solved",
        "operation": "demo.operation",
        "domain": "demo",
        "result": {"exact": "SECRET_CANDIDATE"},
        "limitations": [],
    }

    result = build_tool_result(
        "demo.operation",
        output,
        {"status": "unknown", "verifier_id": "test-verifier"},
    )

    assert result["status"] == "unverified"
    assert "result" not in result["solver"]
    assert result["answer_policy"]["answer_allowed"] is False
    assert "SECRET_CANDIDATE" not in str(result)


def test_failed_candidate_is_removed_from_model_tool_result():
    output = {
        "status": "solved",
        "operation": "demo.operation",
        "result": {"exact": "BAD_CANDIDATE"},
        "limitations": [],
    }

    result = build_tool_result(
        "demo.operation",
        output,
        {"status": "fail"},
    )

    assert result["status"] == "not_verified"
    assert "result" not in result["solver"]
    assert "BAD_CANDIDATE" not in str(result)


def test_structured_api_separates_candidate_from_verified_answer():
    from fahmyar_core.api import app

    client = TestClient(app)

    response = client.post(
        "/api/math/solve",
        json={
            "operation": "algebra.polynomial.solve",
            "data": {"equation": "x^2-5x+6=0"},
        },
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["status"] == "solved"
    assert payload["verification"]["status"] == "pass"
    assert payload["answer"] == payload["result"]
    assert payload["answer_policy"]["answer_allowed"] is True
    assert payload["result_semantics"] == "verified_answer"

    # Preserve the legacy raw-computation field and publish it only after the
    # new independent polynomial-root verifier passes.
    assert payload["result"]["roots"] == ["2", "3"]
