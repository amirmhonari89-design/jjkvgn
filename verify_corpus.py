#!/usr/bin/env python3
"""Strict fixture verifier for Fahmyar's frozen TASK-010 R1 corpus.

This is a development/test utility. Expected labels are read-only oracles and are
never imported by the runtime API or returned to users.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from fahmyar_core import __version__
from fahmyar_core.engine import analyze_fixture_record
from fahmyar_core.symbolic import canonical_rational
from tools.independent_v12_oracle import independent_solution_label, verify_independent_first_error
from fahmyar_core.validator import validate_runtime_output

FIELD_MAP = {
    "expected_status": "status",
    "expected_first_error_step": "first_error_step",
    "expected_abstain_step": "abstain_step",
    "expected_abstain_reason": "abstain_reason",
    "expected_error_type": "error_type",
    "expected_answer_check": "answer_check",
    "expected_process_assessment": "process_assessment",
}


def expected_candidate_projection(record: dict[str, Any], got: dict[str, Any]) -> dict[str, Any]:
    scalar = got.get("answer_candidate")
    set_claim = got.get("answer_candidate_solution_set")
    return {
        "expected_candidate_answer": scalar.get("value") if scalar else None,
        "expected_candidate_source": got.get("answer_candidate_source"),
        "expected_candidate_step": scalar.get("source_step") if scalar else None,
        "expected_candidate_answers": got.get("answer_candidates"),
        "expected_candidate_solution_set": set_claim.get("solution_set") if set_claim else None,
        "expected_candidate_solution_set_source": set_claim.get("source_kind") if set_claim else None,
        "expected_candidate_solution_set_step": set_claim.get("source_step") if set_claim else None,
        "expected_candidate_solution_sets": got.get("answer_candidate_solution_sets"),
    }


def source_solution(record: dict[str, Any]) -> str | None:
    """Independent exact oracle; intentionally separate from production parsing."""
    return independent_solution_label(
        record.get("problem", record.get("equation")),
        record.get("input_mode", "typed"),
    )


def expected_steps_and_roles(record: dict[str, Any], is_vector: bool) -> tuple[list[Any], dict[str, str]]:
    if is_vector:
        return list(record.get("steps", [])), {str(k): v for k, v in record.get("line_roles", {}).items()}
    raw_steps = list(record.get("student_steps", []))
    return raw_steps, {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--vectors", required=True)
    ap.add_argument("--schema", default="schemas/runtime_output_v1.json")
    ap.add_argument("--out", default="reports/corpus_verification.json")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent
    dataset = json.loads(Path(args.dataset).read_text(encoding="utf-8"))
    vectors = json.loads(Path(args.vectors).read_text(encoding="utf-8"))
    schema_path = Path(args.schema)
    if not schema_path.is_absolute():
        schema_path = root / schema_path
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    schema_validator = Draft202012Validator(schema)

    rows: list[tuple[str, dict[str, Any], dict[str, Any], bool]] = []
    for record in dataset["examples"]:
        rows.append((f"D:{record['sample_id']}", record, analyze_fixture_record(record, is_vector=False), False))
    for record in vectors["cases"]:
        rows.append((f"V:{record['test_id']}", record, analyze_fixture_record(record, is_vector=True), True))

    mismatches: list[dict[str, Any]] = []
    schema_errors: list[dict[str, Any]] = []
    semantic_issues: list[dict[str, Any]] = []
    comparison_count = 0

    # Fixture-only V12: a second, separately implemented parser/replayer checks
    # expected_first_error_step. It must not import production parser/engine code.
    independent_first_error = verify_independent_first_error([record for _, record, _, _ in rows])

    for record_id, record, got, is_vector in rows:
        for expected_key, actual_key in FIELD_MAP.items():
            if expected_key not in record:
                continue
            comparison_count += 1
            expected, actual = record[expected_key], got.get(actual_key)
            if expected != actual:
                mismatches.append({"id": record_id, "field": actual_key, "expected": expected, "actual": actual})

        for expected_key, actual in expected_candidate_projection(record, got).items():
            if expected_key not in record:
                continue
            comparison_count += 1
            expected = record[expected_key]
            if expected != actual:
                mismatches.append({"id": record_id, "field": expected_key, "expected": expected, "actual": actual})

        for err in schema_validator.iter_errors(got):
            schema_errors.append({"id": record_id, "path": list(err.path), "message": err.message})

        # Input/output semantic contract V1-V11 (independent of the expected-label comparison).
        raw_steps, role_map = expected_steps_and_roles(record, is_vector)
        problem_input = record.get("problem", record.get("equation"))
        for issue in validate_runtime_output(got, problem_input, raw_steps, record.get("input_mode", "typed"), role_map):
            semantic_issues.append({"id": record_id, "rule": issue.rule, "message": issue.message})

        # Fixture-only V12: recompute the original source solution independently.
        nsteps = len(raw_steps)
        occurrences = list(got.get("answer_candidates", [])) + list(got.get("answer_candidate_solution_sets", []))
        if got.get("answer_candidate"):
            occurrences.append(got["answer_candidate"])
        if got.get("answer_candidate_solution_set"):
            occurrences.append(got["answer_candidate_solution_set"])
        for occurrence in occurrences:
            step_no = occurrence.get("source_step")
            if not isinstance(step_no, int) or not (1 <= step_no <= nsteps):
                semantic_issues.append({"id": record_id, "rule": "V1_INDEX_BOUNDS", "value": step_no, "steps": nsteps})
            elif "source_role" in occurrence:
                if is_vector:
                    declared = role_map.get(str(step_no), "unknown")
                else:
                    step = raw_steps[step_no - 1]
                    declared = step.get("line_role", "unknown") if isinstance(step, dict) else "unknown"
                if declared != occurrence.get("source_role"):
                    semantic_issues.append({"id": record_id, "rule": "V3_ROLE_KIND_COMPATIBILITY", "declared": declared, "actual": occurrence.get("source_role")})
            if "value" in occurrence:
                try:
                    q = Fraction(occurrence["value"])
                    if canonical_rational(q) != occurrence["value"]:
                        raise ValueError("not reduced canonical rational")
                except Exception as exc:
                    semantic_issues.append({"id": record_id, "rule": "V4_CANONICAL_RATIONAL", "value": occurrence.get("value"), "detail": str(exc)})

        # V12 fixture-side: recompute the original source solution independently.
        if "expected_solution_set" in record:
            actual_solution = source_solution(record)
            expected_solution = record["expected_solution_set"]
            if expected_solution != actual_solution:
                semantic_issues.append({"id": record_id, "rule": "V12_SOURCE_SOLUTION_SET", "expected": expected_solution, "actual": actual_solution})

        # V9/V10 contextual constraints.
        src_solution = source_solution(record)
        if got.get("answer_candidate_source") == "conflicting_candidates":
            values = {item.get("value") for item in got.get("answer_candidates", [])}
            if not (src_solution == "EMPTY" or (src_solution or "").startswith("UNIQUE(")) or len(values) < 2 or got["status"] != "incorrect" or got.get("error_type") != "substitution_check_failure":
                semantic_issues.append({"id": record_id, "rule": "V9_CONFLICT_CONTEXT"})
        if got.get("answer_candidate_source") == "membership_witnesses_only":
            values = {item.get("value") for item in got.get("answer_candidates", [])}
            roles = {item.get("source_role") for item in got.get("answer_candidates", [])}
            if src_solution != "ALL_REAL" or len(values) < 2 or roles != {"substitution_check"} or got["status"] != "correct":
                semantic_issues.append({"id": record_id, "rule": "V10_MEMBERSHIP_CONTEXT"})

        # V11: OCR-unconfirmed input cannot yield any candidate.
        if record.get("input_mode", "typed") == "ocr_unconfirmed":
            if got.get("answer_candidate") is not None or got.get("answer_candidates") or got.get("answer_candidate_solution_set") is not None or got.get("answer_candidate_solution_sets"):
                semantic_issues.append({"id": record_id, "rule": "V11_OCR_EXTRACTION_GATING"})

    report = {
        "runtime_version": __version__,
        "scope_version": "linear_equations_1var_v0.2.4",
        "dataset_count": len(dataset["examples"]),
        "vector_count": len(vectors["cases"]),
        "total_count": len(rows),
        "field_comparisons": comparison_count,
        "field_mismatch_count": len(mismatches),
        "runtime_schema": {"schema_id": schema.get("$id"), "validated_records": len(rows), "errors": len(schema_errors)},
        "semantic_checks": {"rules_executed": ["V1", "V2", "V3", "V4", "V5", "V6", "V7", "V8", "V9", "V10", "V11"], "issues": len(semantic_issues)},
        "v12_independent_source_solution_oracle": {
            "method": "separate recursive-descent affine parser + Fraction arithmetic; no production parser imports; no eval/exec",
            "checked_records": len(rows),
            "matches": len(rows) - len([x for x in semantic_issues if x.get("rule") == "V12_SOURCE_SOLUTION_SET"]),
            "mismatches": len([x for x in semantic_issues if x.get("rule") == "V12_SOURCE_SOLUTION_SET"]),
            "status": "PASS" if not [x for x in semantic_issues if x.get("rule") == "V12_SOURCE_SOLUTION_SET"] else "FAIL",
        },
        "v12_independent_first_error_oracle": independent_first_error,
        "status_expected": dict(Counter(record["expected_status"] for _, record, _, _ in rows)),
        "status_actual": dict(Counter(got["status"] for _, _, got, _ in rows)),
        "field_mismatches": mismatches,
        "schema_errors": schema_errors,
        "semantic_issues": semantic_issues,
        "scope_warning": "Regression-only frozen seed corpus; not blind, representative, external, classroom, or competition performance evidence. The V12 source-solution and expected_first_error_step components now use a separate exact parser/replayer. The coverage-rubric check is not claimed as independently recomputed. evidence_coverage is curator metadata, not runtime output. Human adjudication and blind generalization remain NOT_RUN.",
    }
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = root / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summary = {k: v for k, v in report.items() if k not in {"field_mismatches", "schema_errors", "semantic_issues"}}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Detailed report: {out_path}")
    return 0 if not mismatches and not schema_errors and not semantic_issues and independent_first_error["mismatches"] == 0 and independent_first_error["unresolved_records"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
