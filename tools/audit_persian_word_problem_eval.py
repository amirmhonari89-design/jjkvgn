"""Deterministic audit of bounded Persian word-problem grammar on fixed splits.

The command emits only aggregate counts, case IDs and statuses; it never
echoes synthetic prompt text into the audit report.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fahmyar_core.persian_word_problems import PARSER_VERSION, parse_persian_word_problem

FIXTURES = ROOT / "tests" / "fixtures" / "persian_word_problems"


def evaluate_split(split: str) -> dict[str, Any]:
    path = FIXTURES / f"{split}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "fahmyar.persian_word_problem_eval":
        raise ValueError(f"{split}:unsupported_fixture_schema")
    if data.get("split") != split or data.get("synthetic_only") is not True:
        raise ValueError(f"{split}:fixture_metadata_invalid")
    if split == "holdout" and data.get("sealed_for_evaluation_only") is not True:
        raise ValueError("holdout_fixture_must_be_evaluation_only")

    seen: set[str] = set()
    mismatches: list[dict[str, str]] = []
    statuses: dict[str, int] = {}
    templates: dict[str, int] = {}
    privacy_violations: list[str] = []

    for case in data.get("cases", []):
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id or case_id in seen:
            raise ValueError(f"{split}:invalid_or_duplicate_case_id")
        seen.add(case_id)
        source = case.get("text")
        if not isinstance(source, str) or not source:
            raise ValueError(f"{split}:{case_id}:missing_source")
        result = parse_persian_word_problem(source)
        status = str(result.get("status", "missing_status"))
        statuses[status] = statuses.get(status, 0) + 1
        template = result.get("matched_template")
        if template:
            templates[str(template)] = templates.get(str(template), 0) + 1

        if status != case.get("expected_status") or template != case.get("template"):
            mismatches.append({
                "case_id": case_id,
                "expected_status": str(case.get("expected_status")),
                "actual_status": status,
                "expected_template": str(case.get("template")),
                "actual_template": str(template),
            })
        if status == "candidate_ready":
            ir = result.get("ir")
            if (
                not isinstance(ir, dict)
                or ir.get("raw_text_present") is not False
                or result.get("execution_performed") is not False
                or result.get("persistence") != "disabled"
                or source in json.dumps(ir, ensure_ascii=False)
            ):
                privacy_violations.append(case_id)

    count = len(seen)
    correct = count - len(mismatches)
    expected_candidates = sum(1 for case in data.get("cases", []) if case.get("expected_status") == "candidate_ready")
    predicted_candidates = statuses.get("candidate_ready", 0)
    true_positive_candidates = sum(
        1 for case in data.get("cases", [])
        if case.get("expected_status") == "candidate_ready"
        and parse_persian_word_problem(case["text"]).get("status") == "candidate_ready"
        and parse_persian_word_problem(case["text"]).get("matched_template") == case.get("template")
    )
    return {
        "case_count": count,
        "correct_count": correct,
        "accuracy": correct / count if count else 0.0,
        "candidate_precision_template_match": true_positive_candidates / predicted_candidates if predicted_candidates else 0.0,
        "candidate_recall_template_match": true_positive_candidates / expected_candidates if expected_candidates else 0.0,
        "candidate_rate": predicted_candidates / count if count else 0.0,
        "abstain_rate": (statuses.get("not_interpreted", 0) + statuses.get("clarification_required", 0)) / count if count else 0.0,
        "clarification_rate": statuses.get("clarification_required", 0) / count if count else 0.0,
        "metric_scope": "synthetic_exact_status_and_template_labels_only",
        "statuses": dict(sorted(statuses.items())),
        "templates": dict(sorted(templates.items())),
        "mismatches": mismatches,
        "privacy_violations": sorted(privacy_violations),
    }


def build_report() -> dict[str, Any]:
    development = evaluate_split("development")
    holdout = evaluate_split("holdout")
    total = development["case_count"] + holdout["case_count"]
    correct = development["correct_count"] + holdout["correct_count"]
    passed = (
        not development["mismatches"]
        and not holdout["mismatches"]
        and not development["privacy_violations"]
        and not holdout["privacy_violations"]
    )
    return {
        "schema": "fahmyar.persian_word_problem_eval_report",
        "version": "1.0.0",
        "parser_version": PARSER_VERSION,
        "synthetic_only": True,
        "development": development,
        "holdout": {
            **holdout,
            "custodian_independent": False,
            "blind_external_evaluation": False,
        },
        "total_case_count": total,
        "total_correct_count": correct,
        "overall_accuracy": correct / total if total else 0.0,
        "privacy_and_non_execution_status": (
            "PASS" if not development["privacy_violations"] and not holdout["privacy_violations"] else "FAIL"
        ),
        "status": "PASS_WITHIN_SYNTHETIC_BOUNDED_SCOPE" if passed else "FAIL",
        "non_claims": [
            "does not measure open-domain Persian understanding",
            "does not measure multi-operation decomposition",
            "does not demonstrate solver correctness or execution",
            "holdout is separated from development but has no external custodian",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="return nonzero unless every fixed case passes")
    args = parser.parse_args()
    report = build_report()
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS_WITHIN_SYNTHETIC_BOUNDED_SCOPE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
