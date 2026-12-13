"""Independent TASK-010 V12 fixture oracle tests; separate from product parser."""
from __future__ import annotations

import json
from pathlib import Path

from tools.independent_v12_oracle import independent_solution_label

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "task010"


def _records():
    dataset = json.loads((FIXTURES / "Dataset_v0.3.3-R1.json").read_text(encoding="utf-8"))
    vectors = json.loads((FIXTURES / "Vectors_v0.1.6-R1.json").read_text(encoding="utf-8"))
    return dataset["examples"] + vectors["cases"]


def test_independent_source_solution_oracle_matches_all_181_records():
    records = _records()
    mismatches = []
    for record in records:
        actual = independent_solution_label(
            record.get("problem", record.get("equation")),
            record.get("input_mode", "typed"),
        )
        expected = record.get("expected_solution_set")
        if actual != expected:
            mismatches.append((record.get("sample_id", record.get("test_id")), expected, actual))
    assert len(records) == 181
    assert not mismatches


def test_independent_oracle_distinguishes_all_real_empty_and_unique():
    assert independent_solution_label("2(x+1)=2x+2") == "ALL_REAL"
    assert independent_solution_label("2(x+1)=2x+5") == "EMPTY"
    assert independent_solution_label("3(x-4)=21") == "UNIQUE(11)"
    assert independent_solution_label("x+1=2x=3") == "EMPTY"


def test_independent_oracle_matches_contract_number_and_glyph_forms():
    assert independent_solution_label("٣x+٦=١٥") == "UNIQUE(3)"
    assert independent_solution_label("۰٫۵x+3=5") == "UNIQUE(4)"
    assert independent_solution_label("x÷2=3") == "UNIQUE(6)"
    assert independent_solution_label("3 x=12") == "UNIQUE(4)"
    assert independent_solution_label("3--x=6") == "UNIQUE(3)"
    assert independent_solution_label("(1/2)x=3") == "UNIQUE(6)"


def test_independent_oracle_fails_closed_on_unsupported_or_ambiguous_forms():
    for expression in (
        "x^2=9", "1/x=2", "3(x-4=21", "x/0=1", "1/2x=3",
        "2/3x=1", "2/(x+1)=3", "x*x=4", "1,5x=3", "X=2",
    ):
        assert independent_solution_label(expression) is None, expression
    assert independent_solution_label("2x+3=7", "ocr_unconfirmed") is None


def test_oracle_has_no_production_parser_or_dynamic_evaluation_dependency():
    source = (ROOT / "tools" / "independent_v12_oracle.py").read_text(encoding="utf-8")
    assert "fahmyar_core.symbolic" not in source
    assert "eval(" not in source
    assert "exec(" not in source
