from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.audit_blind_split import audit_split, load_cases

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures" / "blind_split"


def test_synthetic_blind_split_fixture_is_structurally_disjoint(tmp_path):
    dev, dev_hash = load_cases(FIXTURES / "development.json")
    hold, hold_hash = load_cases(FIXTURES / "holdout.json")
    report = audit_split(dev, hold, dev_hash, hold_hash)
    assert report["status"] == "PASS_STRUCTURE_ONLY"
    assert report["blindness_status"] == "NOT_VERIFIABLE_FROM_FILES"
    assert report["independent_custody_status"] == "NOT_RUN"
    assert report["overlaps"] == {"case_ids": [], "template_families": [], "canonical_inputs": []}


def test_split_audit_fails_when_template_family_leaks():
    dev, dev_hash = load_cases(FIXTURES / "development.json")
    hold, hold_hash = load_cases(FIXTURES / "holdout.json")
    hold[0]["template_family_id"] = dev[0]["template_family_id"]
    report = audit_split(dev, hold, dev_hash, hold_hash)
    assert report["status"] == "FAIL"
    assert report["overlaps"]["template_families"]


def test_split_audit_rejects_non_synthetic_data(tmp_path):
    path = tmp_path / "private.json"
    path.write_text(json.dumps({"cases": [{
        "case_id": "p1", "template_family_id": "family1", "source_class": "user_submitted",
        "input": {"x": "redacted"}, "expected": {"y": "redacted"},
    }]}), encoding="utf-8")
    with pytest.raises(ValueError, match="only synthetic"):
        load_cases(path)


def test_split_audit_rejects_duplicate_case_ids(tmp_path):
    path = tmp_path / "duplicate.json"
    path.write_text(json.dumps({"cases": [
        {"case_id": "same", "template_family_id": "f1", "source_class": "synthetic", "input": 1, "expected": 1},
        {"case_id": "same", "template_family_id": "f2", "source_class": "synthetic", "input": 2, "expected": 2},
    ]}), encoding="utf-8")
    cases, h = load_cases(path)
    report = audit_split(cases, [], h, "0" * 64)
    assert report["status"] == "FAIL"
    assert report["duplicate_records"]["case_ids"]["development"] is True


def test_split_audit_rejects_unrecognized_fields_and_large_case_payload(tmp_path):
    path = tmp_path / "extra.json"
    path.write_text(json.dumps({"cases": [{
        "case_id": "a", "template_family_id": "f", "source_class": "synthetic",
        "input": {"x": 1}, "expected": {"y": 1}, "student_name": "not-allowed",
    }]}), encoding="utf-8")
    with pytest.raises(ValueError, match="strict schema"):
        load_cases(path)
