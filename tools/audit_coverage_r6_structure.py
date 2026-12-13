#!/usr/bin/env python3
"""Read-only structural audit of the non-atomization R6 coverage classes.

This does NOT count skipped algebraic atoms and does NOT adjudicate curator labels.
It checks that the 70 R6 precedence classes are structurally compatible with
source problem parseability, the independently replayed first barrier, and the
record's declared role/input metadata. All source labels remain unchanged.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.independent_v12_oracle import (
    independent_first_step_barrier,
    independent_solution_label,
    normalize_fixture_record,
)

NOT_ASSESSABLE_REASONS = {
    "unsupported_power", "unsupported_root", "unsupported_absolute_value",
    "unsupported_function", "unsupported_variable", "unsupported_operator",
    "nonlinear_equation", "nonlinear_product", "variable_denominator",
    "unsupported_scope", "division_by_zero", "invalid_numeric_literal",
    "unbalanced_parentheses", "missing_operand",
}
AMBIGUOUS_REASONS = {
    "unknown_character", "ambiguous_decimal_separator", "whitespace_token_boundary",
    "unsupported_adjacency", "ambiguous_implicit_product_after_division",
    "ambiguous_variable_product", "line_role_undefined", "answer_line_form_undefined",
    "substitution_pattern_unrecognized", "answer_statement_not_terminal",
    "ocr_unconfirmed_input", "line_role_structure_mismatch",
}


def _record_id(record: dict[str, Any]) -> str:
    return str(record.get("test_id", record.get("sample_id", "UNKNOWN_ID")))


def _first_error(record: dict[str, Any]) -> int | None:
    return record.get("expected_first_error_step", record.get("first_error_step"))


def infer_r6_class(record: dict[str, Any]) -> tuple[str, str]:
    """Infer the R6 category from independent structural evidence, not coverage field."""
    problem, steps, mode = normalize_fixture_record(record)
    status = record.get("expected_status")
    reason = record.get("expected_abstain_reason")
    source_set = independent_solution_label(problem, mode)
    barrier = independent_first_step_barrier(problem, steps, mode)

    # R6 level 0: a missing original problem wins over every lower class.
    if not isinstance(problem, str) or not problem.strip():
        return "missing_context", "original problem absent"

    # R6 not_assessable: malformed/out-of-scope source, or a displayed trace
    # structurally incompatible with its declared role (TASK008-M05).
    if reason in NOT_ASSESSABLE_REASONS and source_set is None:
        return "not_assessable", "source problem not independently parseable/in scope"
    if (
        reason == "line_role_structure_mismatch"
        and status == "abstain_parse_failure"
        and barrier.status == "abstain_parse_failure"
        and barrier.detail == "line_role_structure_mismatch"
    ):
        return "not_assessable", "displayed line incompatible with declared role"

    # R6 ambiguous: unresolved input/role/form interpretation. A definite
    # earlier error may control runtime status while coverage remains ambiguous.
    if mode == "ocr_unconfirmed":
        return "ambiguous", "input is explicitly unconfirmed OCR"
    if reason in AMBIGUOUS_REASONS:
        return "ambiguous", f"source ambiguity reason: {reason}"
    first_error = _first_error(record)
    if first_error is not None:
        later_steps = steps[int(first_error):]
        if any(role == "unknown" for _, role in later_steps):
            return "ambiguous", "later unknown-role line remains after definite first error"

    # R6 incomplete: source is assessable, no earlier barrier is established,
    # but the visible trace does not provide a terminal result.
    if (
        status == "incomplete_no_visible_error"
        and source_set is not None
        and first_error is None
        and barrier.kind == "none"
        and record.get("expected_answer_check") == "not_available"
    ):
        return "incomplete", "parseable visible prefix without terminal result"

    return "atomization", "R6 falls through to expanded/compressed atom-count assessment"


def audit_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    mismatches: list[dict[str, Any]] = []
    matched = 0
    non_atomization = 0
    for record in records:
        expected = record.get("expected_evidence_coverage")
        inferred, basis = infer_r6_class(record)
        counts[inferred] = counts.get(inferred, 0) + 1
        compatible = (expected == inferred) if inferred != "atomization" else expected in {"expanded", "compressed"}
        if inferred != "atomization":
            non_atomization += 1
        if compatible:
            matched += 1
        else:
            mismatches.append({
                "id": _record_id(record), "source_coverage": expected,
                "inferred_r6_class": inferred, "basis": basis,
                "source_status": record.get("expected_status"),
                "source_abstain_reason": record.get("expected_abstain_reason"),
            })
    return {
        "method": "read-only R6 structural precedence audit using separate Fraction parser/first-barrier oracle plus source role metadata",
        "records_checked": len(records),
        "non_atomization_records_checked": non_atomization,
        "matched_source_r6_labels": matched,
        "mismatches": len(mismatches),
        "class_counts": counts,
        "status": "PASS" if not mismatches else "FAIL",
        "scope_warning": "This checks R6 class/metadata consistency only. It does not recompute R1-R5 atom counts, establish human adjudication, change labels, or assess D:USR-003.",
        "mismatch_details": mismatches,
        "source_labels_modified": False,
    }


def load_records(dataset_path: Path, vectors_path: Path) -> list[dict[str, Any]]:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    vectors = json.loads(vectors_path.read_text(encoding="utf-8"))
    return list(dataset.get("examples", [])) + list(vectors.get("cases", []))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("tests/fixtures/task010/Dataset_v0.3.3-R1.json"))
    parser.add_argument("--vectors", type=Path, default=Path("tests/fixtures/task010/Vectors_v0.1.6-R1.json"))
    parser.add_argument("--out", type=Path, default=Path("reports/COVERAGE_R6_STRUCTURAL_CONSISTENCY_v1.0.json"))
    args = parser.parse_args()
    result = audit_records(load_records(args.dataset, args.vectors))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("records_checked", "non_atomization_records_checked", "matched_source_r6_labels", "mismatches", "class_counts", "status")}, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
