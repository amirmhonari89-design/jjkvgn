from __future__ import annotations

from fahmyar_core.trace_explanations import build_verified_execution_explanation


def test_trace_explanation_reports_only_verified_steps_and_provenance():
    trace = [
        {
            "node_id": "first",
            "operation": "arithmetic.evaluate",
            "input_source": "explicit_numeric_expression",
            "solver_status": "SOLVED",
            "verifier_status": "PASS",
            "exact_result": "4",
        },
        {
            "node_id": "second",
            "operation": "arithmetic.evaluate",
            "input_source": "verified_upstream_exact_result",
            "solver_status": "SOLVED",
            "verifier_status": "PASS",
            "exact_result": "4",
        },
    ]

    result = build_verified_execution_explanation(trace, complete=True)

    assert result["status"] == "complete_verified"
    assert result["steps"][1]["input_source"] == "verified_upstream_exact_result"
    assert all(step["status"] == "verified" for step in result["steps"])
    assert result["raw_user_text_included"] is False


def test_trace_explanation_does_not_claim_unverified_or_incomplete_results():
    trace = [
        {
            "node_id": "first",
            "input_source": "explicit_numeric_expression",
            "solver_status": "SOLVED",
            "verifier_status": "UNKNOWN",
        }
    ]

    result = build_verified_execution_explanation(trace, complete=False)

    assert result["status"] == "partial_or_unverified"
    assert result["steps"][0]["status"] == "not_verified"
    assert "exact_result" not in result["steps"][0]


def test_trace_explanation_never_echoes_untrusted_extra_fields():
    secret = "PRIVATE_RAW_PROMPT_SENTINEL"
    result = build_verified_execution_explanation(
        [{
            "node_id": "safe",
            "input_source": "explicit_numeric_expression",
            "solver_status": "SOLVED",
            "verifier_status": "PASS",
            "exact_result": "4",
            "raw_prompt": secret,
            "expression": secret,
        }],
        complete=True,
    )

    assert secret not in str(result)
    assert result["status"] == "complete_verified"
