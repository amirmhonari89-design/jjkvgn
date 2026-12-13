"""Central policy for computed results and verified answers."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class MathResultDecision:
    pipeline_status: str
    tool_status: str
    verification_status: str
    answer_allowed: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def verification_payload(verification: Any) -> dict[str, Any]:
    if isinstance(verification, dict):
        return dict(verification)

    method = getattr(verification, "to_dict", None)
    if callable(method):
        value = method()
        if isinstance(value, dict):
            return value

    result = {
        "status": getattr(verification, "status", "unknown"),
    }

    for field in ("verifier_id", "checks", "reasons", "evidence"):
        value = getattr(verification, field, None)
        if value is not None:
            result[field] = value

    return result


def assess_math_result(
    solver_output: dict[str, Any],
    verification: Any,
) -> MathResultDecision:
    verdict = verification_payload(verification)
    verification_status = str(verdict.get("status", "unknown"))

    if not isinstance(solver_output, dict):
        return MathResultDecision(
            "solver_not_solved", "not_verified",
            verification_status, False, "invalid_solver_output",
        )

    if solver_output.get("status") != "solved":
        return MathResultDecision(
            "solver_not_solved", "not_verified",
            verification_status, False, "solver_did_not_solve",
        )

    if not isinstance(solver_output.get("result"), dict):
        return MathResultDecision(
            "verification_failed", "not_verified",
            verification_status, False, "solver_result_missing",
        )

    if verification_status == "pass":
        return MathResultDecision(
            "verified", "verified", "pass",
            True, "independent_verification_passed",
        )

    if verification_status == "fail":
        return MathResultDecision(
            "verification_failed", "not_verified", "fail",
            False, "independent_verification_failed",
        )

    return MathResultDecision(
        "verification_unknown", "unverified",
        verification_status, False, "independent_verification_unavailable",
    )


def build_tool_result(
    operation: str,
    solver_output: dict[str, Any],
    verification: Any,
) -> dict[str, Any]:
    verdict = verification_payload(verification)
    decision = assess_math_result(solver_output, verdict)

    compact_output = {
        key: solver_output[key]
        for key in (
            "operation", "domain", "status", "result",
            "limitations", "code", "message",
        )
        if key in solver_output
    }

    if not decision.answer_allowed:
        compact_output.pop("result", None)

    response = {
        "status": decision.tool_status,
        "operation": operation,
        "solver": compact_output,
        "verification": verdict,
        "answer_policy": decision.to_dict(),
    }

    if decision.tool_status == "unverified":
        response["notice"] = "An independently verified answer is unavailable."

    return response


def build_api_policy_fields(
    solver_output: dict[str, Any],
    verification: Any,
) -> dict[str, Any]:
    """Preserve legacy computation output and add an approved-answer field."""
    verdict = verification_payload(verification)
    decision = assess_math_result(solver_output, verdict)

    if decision.answer_allowed:
        semantics = "verified_answer"
        answer = solver_output.get("result")
    elif decision.tool_status == "unverified":
        semantics = "unverified_computation"
        answer = None
    elif solver_output.get("status") == "solved":
        semantics = "verification_failed_computation"
        answer = None
    else:
        semantics = "no_computation"
        answer = None

    return {
        "verification": verdict,
        "answer_policy": decision.to_dict(),
        "answer": answer,
        "result_semantics": semantics,
    }
