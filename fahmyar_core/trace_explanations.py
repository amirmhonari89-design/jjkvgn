"""Deterministic Persian explanations derived only from verified execution traces.

This module never receives or renders raw prompts, source expressions, user data,
or unverified solver claims. It explains process evidence, not hidden reasoning.
"""
from __future__ import annotations

from typing import Any

_ALLOWED_INPUT_SOURCES = {
    "explicit_numeric_expression",
    "verified_upstream_exact_result",
}


def build_verified_execution_explanation(
    trace: list[dict[str, Any]], *, complete: bool
) -> dict[str, Any]:
    """Build a bounded explanation only from whitelisted trace fields."""
    if not isinstance(trace, list) or len(trace) > 8:
        return {
            "language": "fa",
            "basis": "verified_execution_trace",
            "status": "unavailable",
            "steps": [],
            "summary": "گزارش مراحل در محدودهٔ مجاز قابل تولید نیست.",
        }

    steps: list[dict[str, Any]] = []
    for index, record in enumerate(trace):
        if not isinstance(record, dict):
            continue
        node_id = record.get("node_id")
        if not isinstance(node_id, str) or len(node_id) > 48:
            continue
        solver_status = record.get("solver_status")
        verifier_status = record.get("verifier_status")
        input_source = record.get("input_source")
        verified = (
            solver_status == "SOLVED"
            and verifier_status == "PASS"
            and isinstance(record.get("exact_result"), str)
            and input_source in _ALLOWED_INPUT_SOURCES
        )
        step: dict[str, Any] = {
            "step": index + 1,
            "node_id": node_id,
            "solver_status": solver_status if solver_status in {"SOLVED", "UNKNOWN", "FAIL"} else "UNKNOWN",
            "verifier_status": verifier_status if verifier_status in {"PASS", "FAIL", "UNKNOWN", "NOT_RUN"} else "UNKNOWN",
            "status": "verified" if verified else "not_verified",
        }
        if verified:
            step["input_source"] = input_source
            step["exact_result"] = record["exact_result"]
            if input_source == "verified_upstream_exact_result":
                step["explanation"] = "این گام فقط از مقدار دقیقِ گام قبلی که verifier آن PASS داده بود استفاده کرد."
            else:
                step["explanation"] = "عبارت عددیِ ساختاریافته اجرا شد و نتیجهٔ دقیق آن با verifier مستقل تأیید شد."
        else:
            step["explanation"] = "این گام تأیید کامل نگرفت؛ مقدار آن به گام بعدی منتقل نشد."
        steps.append(step)

    all_verified = bool(steps) and all(item["status"] == "verified" for item in steps)
    complete_verified = complete and all_verified
    summary = (
        "تمام گام‌های نمایش‌داده‌شده اجرا و به‌طور مستقل تأیید شدند."
        if complete_verified
        else "اجرای گراف کامل و تأییدشده نیست؛ نتایج تأییدنشده به مراحل بعد منتقل نمی‌شوند."
    )
    return {
        "language": "fa",
        "basis": "verified_execution_trace",
        "status": "complete_verified" if complete_verified else "partial_or_unverified",
        "steps": steps,
        "summary": summary,
        "raw_user_text_included": False,
        "reasoning_claim": "deterministic_execution_summary_not_hidden_chain_of_thought",
    }
