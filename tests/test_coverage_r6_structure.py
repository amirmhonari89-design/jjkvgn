import json
from copy import deepcopy
from pathlib import Path

import pytest

from tools.audit_coverage_r6_structure import audit_records, infer_r6_class

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "task010"


def _all_records():
    dataset = json.loads((FIXTURES / "Dataset_v0.3.3-R1.json").read_text(encoding="utf-8"))
    vectors = json.loads((FIXTURES / "Vectors_v0.1.6-R1.json").read_text(encoding="utf-8"))
    return dataset["examples"] + vectors["cases"]


def _get(records, test_id):
    return next(r for r in records if r.get("test_id", r.get("sample_id")) == test_id)


def test_r6_structural_audit_matches_all_70_non_atomization_annotations():
    report = audit_records(_all_records())
    assert report["records_checked"] == 181
    assert report["non_atomization_records_checked"] == 70
    assert report["matched_source_r6_labels"] == 181
    assert report["mismatches"] == 0
    assert report["class_counts"] == {
        "atomization": 111,
        "ambiguous": 37,
        "incomplete": 6,
        "not_assessable": 25,
        "missing_context": 2,
    }
    assert report["status"] == "PASS"
    assert report["source_labels_modified"] is False


def test_task008_m05_is_not_assessable_due_to_role_structure_not_bad_source():
    record = _get(_all_records(), "TASK008-M05")
    inferred, basis = infer_r6_class(record)
    assert inferred == "not_assessable"
    assert "declared role" in basis


def test_task008_m24_ambiguity_survives_prior_definite_error_for_coverage():
    record = _get(_all_records(), "TASK008-M24")
    inferred, basis = infer_r6_class(record)
    assert record["expected_status"] == "incorrect"
    assert record["expected_first_error_step"] == 1
    assert inferred == "ambiguous"
    assert "after definite first error" in basis


@pytest.mark.parametrize(
    "record_id,wrong_label",
    [
        ("AB-001", "ambiguous"),
        ("TASK008-M05", "expanded"),
        ("AB-003", "compressed"),
        ("TASK008-M24", "incomplete"),
    ],
)
def test_r6_audit_detects_mutated_source_coverage_labels(record_id, wrong_label):
    records = deepcopy(_all_records())
    target = _get(records, record_id)
    target["expected_evidence_coverage"] = wrong_label
    report = audit_records(records)
    assert report["status"] == "FAIL"
    assert report["mismatches"] >= 1
    assert any(item["id"] == record_id for item in report["mismatch_details"])


def test_missing_context_wins_over_lower_priority_conflicts():
    record = {
        "test_id": "R6-MUTATION-MISSING-WINS",
        "problem": None,
        "steps": ["x+=0"],
        "line_roles": {"1": "equation"},
        "input_mode": "ocr_unconfirmed",
        "expected_status": "abstain_missing_context",
        "expected_abstain_reason": "missing_context",
        "expected_evidence_coverage": "missing_context",
    }
    inferred, basis = infer_r6_class(record)
    assert inferred == "missing_context"
    assert basis == "original problem absent"
