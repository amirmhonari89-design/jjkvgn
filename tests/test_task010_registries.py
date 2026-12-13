"""Executable TASK-010 validator-only registries and fixture metadata contracts.

The registries below are reproduced from the uploaded TASK-010 source parts.
They are not corpus records and do not change corpus counts or labels.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from fahmyar_core.engine import analyze
from fahmyar_core.validator import validate_runtime_output

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "task010"
SCHEMAS = ROOT / "schemas" / "fixture_metadata"
DATASET = json.loads((FIXTURES / "Dataset_v0.3.3-R1.json").read_text(encoding="utf-8"))
VECTORS = json.loads((FIXTURES / "Vectors_v0.1.6-R1.json").read_text(encoding="utf-8"))
HISTORY_SCHEMA = json.loads((SCHEMAS / "annotation_review_history_v1.2.schema.json").read_text(encoding="utf-8"))
RECORD_SCHEMA = json.loads((SCHEMAS / "record_source_provenance.v1.schema.json").read_text(encoding="utf-8"))
ARTIFACT_SCHEMA = json.loads((SCHEMAS / "artifact_source_provenance.v1.schema.json").read_text(encoding="utf-8"))


def vector(test_id: str) -> dict:
    return next(item for item in VECTORS["cases"] if item["test_id"] == test_id)


def dataset_record(sample_id: str) -> dict:
    return next(item for item in DATASET["examples"] if item["sample_id"] == sample_id)


def as_engine_input(record: dict) -> tuple[str, list[dict], str]:
    steps = [
        {"expression": value, "line_role": record.get("line_roles", {}).get(str(i), "unknown")}
        for i, value in enumerate(record.get("steps", []), 1)
    ]
    return record["problem"], steps, record.get("input_mode", "typed")


def schema_accepts(schema: dict, instance: object) -> bool:
    return not list(Draft202012Validator(schema).iter_errors(instance))


# V6-CASE-01..04: the positive cases use source corpus inputs; negatives mutate output status.
def test_v6_case_01_and_03_equation_role_mismatch_pairing():
    record = vector("TASK008-M05")
    equation, steps, input_mode = as_engine_input(record)
    output = analyze(equation, steps, input_mode=input_mode)
    assert output["status"] == "abstain_parse_failure"
    assert output["abstain_reason"] == "line_role_structure_mismatch"
    assert output["abstain_step"] == 1
    assert output["answer_check"] == "not_available"
    assert output["process_assessment"] == "not_verifiable"
    assert output["answer_candidate"] is None and output["answer_candidates"] == []
    assert validate_runtime_output(output, equation, steps, input_mode) == []

    mutated = deepcopy(output)
    mutated["status"] = "abstain_ambiguous_input"
    assert schema_accepts(json.loads((ROOT / "schemas" / "runtime_output_v1.json").read_text()), mutated)
    issues = validate_runtime_output(mutated, equation, steps, input_mode)
    assert any(issue.rule == "V6_ROLE_CONTEXT" for issue in issues)


def test_v6_case_02_and_04_arithmetic_role_mismatch_pairing():
    record = vector("TASK008-M02")
    equation, steps, input_mode = as_engine_input(record)
    output = analyze(equation, steps, input_mode=input_mode)
    assert output["status"] == "abstain_ambiguous_input"
    assert output["abstain_reason"] == "line_role_structure_mismatch"
    assert output["abstain_step"] == 1
    assert output["answer_check"] == "not_available"
    assert output["process_assessment"] == "not_verifiable"
    assert output["answer_candidate"] is None and output["answer_candidates"] == []
    assert validate_runtime_output(output, equation, steps, input_mode) == []

    mutated = deepcopy(output)
    mutated["status"] = "abstain_parse_failure"
    assert schema_accepts(json.loads((ROOT / "schemas" / "runtime_output_v1.json").read_text()), mutated)
    issues = validate_runtime_output(mutated, equation, steps, input_mode)
    assert any(issue.rule == "V6_ROLE_CONTEXT" for issue in issues)


# AB-CASE-01..08: terminal-position and extraction rules, beyond the 181-record corpus.
@pytest.mark.parametrize(
    "test_id,expected_status,expected_answer_check,expected_candidate,expected_reason",
    [
        ("ROLE-001", "abstain_ambiguous_input", "not_verifiable", None, "line_role_undefined"),
        ("ROLE-016", "abstain_ambiguous_input", "not_verifiable", None, "answer_line_form_undefined"),
        ("TASK008-M27", "correct", "correct", "11", None),
        ("TASK010-M11", "correct", "correct", "11", None),
        ("TASK009-M05", "abstain_ambiguous_input", "incorrect", "8", "answer_statement_not_terminal"),
        ("TASK009-M03", "incomplete_no_visible_error", "not_available", None, None),
    ],
    ids=["AB-01", "AB-02", "AB-03a", "AB-03b", "AB-07", "AB-08"],
)
def test_ab_registry_reused_corpus_cases(test_id, expected_status, expected_answer_check, expected_candidate, expected_reason):
    record = vector(test_id)
    equation, steps, input_mode = as_engine_input(record)
    output = analyze(equation, steps, input_mode=input_mode)
    assert output["status"] == expected_status
    assert output["answer_check"] == expected_answer_check
    actual_candidate = output["answer_candidate"]["value"] if output["answer_candidate"] else None
    assert actual_candidate == expected_candidate
    assert output["abstain_reason"] == expected_reason
    assert validate_runtime_output(output, equation, steps, input_mode) == []


@pytest.mark.parametrize(
    "equation,raw_steps,expected_status,expected_reason,expected_answer_check,expected_process",
    [
        ("3(x-4)=21", ["1=1", "3x-12=21"], "abstain_ambiguous_input", "line_role_undefined", "not_available", "not_verifiable"),
        ("3(x-4)=21", ["x=11", "3x=33"], "incomplete_no_visible_error", None, "not_available", "partially_verified"),
        ("x=3", ["x+2=5"], "incomplete_no_visible_error", None, "not_available", "partially_verified"),
    ],
    ids=["AB-04", "AB-05", "AB-06"],
)
def test_ab_registry_nonterminal_and_whole_side_regressions(
    equation, raw_steps, expected_status, expected_reason, expected_answer_check, expected_process
):
    steps = [{"expression": item, "line_role": "unknown" if i == 0 else "equation"} for i, item in enumerate(raw_steps)]
    output = analyze(equation, steps)
    assert output["status"] == expected_status
    assert output["abstain_reason"] == expected_reason
    assert output["answer_check"] == expected_answer_check
    assert output["process_assessment"] == expected_process
    assert output["answer_candidate"] is None
    assert output["answer_candidates"] == []
    assert validate_runtime_output(output, equation, steps) == []


# HIST-CASE-01..09: exact metadata schema and regressions.
def test_hist_case_01_and_02_shipped_user_histories_are_valid():
    for sample_id in ("USR-001", "USR-003"):
        history = dataset_record(sample_id)["annotation_review_history"]
        assert schema_accepts(HISTORY_SCHEMA, history)


def test_hist_case_03_hypothetical_adjudication_path_is_valid():
    history = [
        {"rubric_version": "rubric_v1", "event": "original_provisional_annotation", "review_status": "single_curator_provisional"},
        {"rubric_version": "rubric_v2_1", "event": "TASK-010_re_review", "date": "2026-11-28", "outcome": "expanded_label_confirmed", "adjudication_status": "not_independently_adjudicated"},
        {"rubric_version": "rubric_v2_1", "event": "human_adjudication_applied", "date": "2026-11-29", "outcome": "label_changed", "adjudication_status": "adjudicated"},
    ]
    assert schema_accepts(HISTORY_SCHEMA, history)


@pytest.mark.parametrize("mutation", ["rubric", "missing_review_status", "extra_curator", "missing_date", "event_rubric_mismatch", "wrong_first_review_status"], ids=["HIST-04", "HIST-05", "HIST-06", "HIST-07", "HIST-08", "HIST-09"])
def test_hist_invalid_cases_are_rejected(mutation):
    history = [
        {"rubric_version": "rubric_v1", "event": "original_provisional_annotation", "review_status": "single_curator_provisional"},
        {"rubric_version": "rubric_v2_1", "event": "TASK-010_re_review", "date": "2026-11-28", "outcome": "expanded_label_confirmed", "adjudication_status": "not_independently_adjudicated"},
    ]
    if mutation == "rubric":
        history[0]["rubric_version"] = "rubric_v2_1"
    elif mutation == "missing_review_status":
        history[0].pop("review_status")
    elif mutation == "extra_curator":
        history[0]["curator"] = "unknown"
    elif mutation == "missing_date":
        history[1].pop("date")
    elif mutation == "event_rubric_mismatch":
        history[1].update(event="original_provisional_annotation", rubric_version="rubric_v2")
    elif mutation == "wrong_first_review_status":
        history[0]["review_status"] = "dual_annotator_adjudicated"
    assert not schema_accepts(HISTORY_SCHEMA, history)


# M-6 metadata semantics: exactly one original annotation and it must be first.
def test_user_history_m6_invariant_preserves_usr003_pending_human_status():
    for sample_id in ("USR-001", "USR-002", "USR-003"):
        record = dataset_record(sample_id)
        history = record["annotation_review_history"]
        originals = [i for i, entry in enumerate(history) if entry.get("event") == "original_provisional_annotation"]
        assert originals == [0]
    usr003 = dataset_record("USR-003")
    assert usr003["expected_evidence_coverage"] == "expanded"
    assert usr003["annotation_review_history"][-1]["adjudication_status"] == "pending_human_adjudication"
    assert usr003["annotation_review_history"][-1]["proposal_id"] == "PROPOSED-USR-003-ANN-01"


# PROV-CASE-01..06 and M-P1..P5.
def test_record_provenance_schema_accepts_all_181_shipped_records():
    validator = Draft202012Validator(RECORD_SCHEMA)
    errors = []
    for collection in (DATASET["examples"], VECTORS["cases"]):
        for record in collection:
            for error in validator.iter_errors(record["source_provenance"]):
                errors.append((record.get("sample_id", record.get("test_id")), error.message))
    assert errors == []


def test_prov_case_01_and_02_valid_representatives():
    assert schema_accepts(RECORD_SCHEMA, deepcopy(vector("TASK009-M03")["source_provenance"]))
    assert schema_accepts(RECORD_SCHEMA, deepcopy(vector("TASK010-M17")["source_provenance"]))


@pytest.mark.parametrize("mutation", ["remove_migration", "add_migration_same_parent", "extra_key", "false_verified_hash"], ids=["PROV-03", "PROV-04", "PROV-05", "PROV-06"])
def test_prov_invalid_cases_are_rejected(mutation):
    if mutation == "remove_migration":
        provenance = deepcopy(vector("TASK009-M03")["source_provenance"])
        provenance.pop("migration_parent_bundle")
    elif mutation == "add_migration_same_parent":
        provenance = deepcopy(vector("TASK010-M17")["source_provenance"])
        provenance["migration_parent_bundle"] = provenance["parent_bundle"]
    elif mutation == "extra_key":
        provenance = deepcopy(vector("TASK010-M17")["source_provenance"])
        provenance["curator"] = "unknown"
    else:
        provenance = deepcopy(vector("TASK010-M17")["source_provenance"])
        provenance["record_sha256"] = None
        provenance["hash_status"] = "VERIFIED_by_canonical_recomputation"
    assert not schema_accepts(RECORD_SCHEMA, provenance)


def test_m_p1_m_p4_historical_migration_lineage_and_hash_truthfulness():
    records = DATASET["examples"] + VECTORS["cases"]
    for record in records:
        p = record["source_provenance"]
        assert p["record_sha256"] is None
        assert p["hash_status"] == "NOT_RUN_pending_canonical_recomputation"
    historical = [r["source_provenance"] for r in VECTORS["cases"] if r["source_provenance"]["test_id"].startswith("TASK009-")]
    assert len(historical) == 27
    assert all(p["parent_bundle"] == "FAHMYAR_TASK008_SOURCE_BUNDLE_v1_1.txt" for p in historical)
    assert all(p["migration_parent_bundle"] == "FAHMYAR_TASK009_SOURCE_BUNDLE_v1_0.txt" for p in historical)


def test_artifact_provenance_schema_accepts_both_shipped_headers():
    validator = Draft202012Validator(ARTIFACT_SCHEMA)
    assert list(validator.iter_errors(DATASET["source_provenance"])) == []
    assert list(validator.iter_errors(VECTORS["source_provenance"])) == []


def test_v1_rejects_out_of_range_indices_and_boolean_source_step():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    equation = "x=2"
    steps = [{"expression": "1=1", "line_role": "unknown"}]
    output = analyze(equation, steps)
    bad_abstain = deepcopy(output)
    bad_abstain["abstain_step"] = 0
    issues = validate_runtime_output(bad_abstain, equation, steps)
    assert any(issue.rule == "V1_INDEX_BOUNDS" for issue in issues)

    bad_first_error = deepcopy(output)
    bad_first_error["first_error_step"] = True
    issues = validate_runtime_output(bad_first_error, equation, steps)
    assert any(issue.rule == "V1_INDEX_BOUNDS" for issue in issues)

    candidate_steps = [{"expression": "x=2", "line_role": "answer_statement"}]
    candidate_output = analyze(equation, candidate_steps)
    candidate_output["answer_candidate"]["source_step"] = True
    candidate_output["answer_candidates"][0]["source_step"] = True
    issues = validate_runtime_output(candidate_output, equation, candidate_steps)
    assert any(issue.rule == "V1_INDEX_BOUNDS" for issue in issues)


def test_v6_replay_rejects_a_later_error_that_overwrites_the_first_error():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    equation = "3(x-4)=21"
    steps = [
        {"expression": "3x-4=21", "line_role": "equation"},
        {"expression": "3x=25", "line_role": "equation"},
    ]
    output = analyze(equation, steps)
    assert output["status"] == "incorrect" and output["first_error_step"] == 1

    mutated = deepcopy(output)
    mutated["first_error_step"] = 2
    issues = validate_runtime_output(mutated, equation, steps)
    assert any(issue.rule == "V6_PRECEDENCE_COHERENCE" for issue in issues)


def test_v6_replay_rejects_later_abstention_after_an_earlier_definite_error():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    equation = "3(x-4)=21"
    steps = [
        {"expression": "3x-4=21", "line_role": "equation"},
        {"expression": "?x=1", "line_role": "equation"},
    ]
    output = analyze(equation, steps)
    assert output["status"] == "incorrect" and output["first_error_step"] == 1

    mutated = deepcopy(output)
    mutated.update(status="abstain_ambiguous_input", first_error_step=None,
                   abstain_step=2, abstain_reason="unknown_character", error_type=None)
    issues = validate_runtime_output(mutated, equation, steps)
    assert any(issue.rule == "V6_PRECEDENCE_COHERENCE" for issue in issues)


def test_m_p2_provenance_metadata_is_excluded_from_future_record_preimage():
    record = deepcopy(vector("TASK010-M17"))
    original_payload = {key: value for key, value in record.items() if key != "source_provenance"}
    before = json.dumps(original_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    record["source_provenance"]["origin"] = "changed metadata only"
    record["source_provenance"]["hash_status"] = "NOT_RUN_pending_canonical_recomputation"
    after_payload = {key: value for key, value in record.items() if key != "source_provenance"}
    after = json.dumps(after_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assert before == after


@pytest.mark.parametrize("role", ["equation", "arithmetic_check", "substitution_check", "answer_statement", "unknown"])
def test_empty_step_uses_closed_parse_failure_pair(role):
    from jsonschema import Draft202012Validator
    from fahmyar_core.validator import validate_runtime_output

    equation = "x=1"
    steps = [{"expression": "", "line_role": role}]
    output = analyze(equation, steps)
    runtime_schema = json.loads((ROOT / "schemas" / "runtime_output_v1.json").read_text(encoding="utf-8"))
    assert output["status"] == "abstain_parse_failure"
    assert output["abstain_reason"] == "malformed_syntax"
    assert output["abstain_step"] == 1
    assert list(Draft202012Validator(runtime_schema).iter_errors(output)) == []
    assert validate_runtime_output(output, equation, steps) == []


def test_v8_rejects_correct_status_without_terminal_or_valid_substitution_completion():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    equation = "2x=22"
    steps = [{"expression": "2x=22", "line_role": "unknown"}]
    output = analyze(equation, steps)
    assert output["status"] == "incomplete_no_visible_error"
    mutated = deepcopy(output)
    mutated["status"] = "correct"
    mutated["process_assessment"] = "visible_steps_verified"
    issues = validate_runtime_output(mutated, equation, steps)
    assert any(issue.rule == "V8_PROCESS_PREFIX_RULE" for issue in issues)


def test_v9_accepts_conflict_for_unique_source_when_one_substitution_fails():
    equation = "3(x-4)=21"
    steps = [
        {"expression": "3(10-4)=21", "line_role": "substitution_check"},
        {"expression": "3(11-4)=21", "line_role": "substitution_check"},
    ]
    output = analyze(equation, steps)
    assert output["status"] == "incorrect"
    assert output["first_error_step"] == 1
    assert output["error_type"] == "substitution_check_failure"
    assert output["answer_candidate_source"] == "conflicting_candidates"
    assert output["answer_candidate"] is None
    assert output["answer_check"] == "not_verifiable"
    assert validate_runtime_output(output, equation, steps) == []


def test_v9_rejects_conflict_label_when_every_witness_is_valid():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    equation = "3(x-4)=21"
    steps = [
        {"expression": "3(11-4)=21", "line_role": "substitution_check"},
        {"expression": "3(11-4)=21", "line_role": "substitution_check"},
    ]
    output = analyze(equation, steps)
    mutated = deepcopy(output)
    mutated["answer_candidates"][1]["value"] = "10"
    mutated["answer_candidate_source"] = "conflicting_candidates"
    mutated["answer_candidate"] = None
    mutated["answer_check"] = "not_verifiable"
    issues = validate_runtime_output(mutated, equation, steps)
    assert any(issue.rule == "V9_CONFLICT_CONTEXT" for issue in issues)


def test_v10_rejects_membership_only_claim_with_invalid_witness():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    equation = "2(x+1)=2x+2"
    steps = [
        {"expression": "2(5+1)=2*5+2", "line_role": "substitution_check"},
        {"expression": "2(7+1)=2*7+3", "line_role": "substitution_check"},
    ]
    output = analyze(equation, steps)
    mutated = deepcopy(output)
    mutated["answer_candidate_source"] = "membership_witnesses_only"
    mutated["status"] = "correct"
    issues = validate_runtime_output(mutated, equation, steps)
    assert any(issue.rule == "V10_MEMBERSHIP_CONTEXT" for issue in issues)


def test_v6_rejects_non_abstention_with_abstention_metadata():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    equation = "x=1"
    steps = [{"expression": "x=1", "line_role": "answer_statement"}]
    output = analyze(equation, steps)
    mutated = deepcopy(output)
    mutated["abstain_reason"] = "unknown_character"
    mutated["abstain_step"] = 1
    issues = validate_runtime_output(mutated, equation, steps)
    assert any(issue.rule == "V6_STATUS_REASON_PAIR" for issue in issues)


def test_v6_rejects_abstention_without_reason():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    equation = "x=1"
    steps = [{"expression": "x?=1", "line_role": "equation"}]
    output = analyze(equation, steps)
    mutated = deepcopy(output)
    mutated["abstain_reason"] = None
    issues = validate_runtime_output(mutated, equation, steps)
    assert any(issue.rule == "V6_STATUS_REASON_PAIR" for issue in issues)
