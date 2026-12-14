from __future__ import annotations

import json

from hypothesis import given, settings, strategies as st

from fahmyar_core.persian_word_problems import parse_persian_word_problem


@given(source=st.text(max_size=500))
@settings(max_examples=300, deadline=None)
def test_persian_parser_fuzz_never_executes_or_echoes_source(source: str) -> None:
    result = parse_persian_word_problem(source)

    assert isinstance(result, dict)
    assert result.get("status") in {
        "candidate_ready",
        "clarification_required",
        "not_interpreted",
        "parser_internal_validation_failed",
    }
    assert result.get("execution_performed") is not True
    assert result.get("persistence") in {None, "disabled"}

    ir = result.get("ir")
    if result.get("status") == "candidate_ready":
        assert isinstance(ir, dict)
        assert ir.get("raw_text_present") is False
        serialized_ir = json.dumps(ir, ensure_ascii=False)
        assert source not in serialized_ir
        assert result.get("provider") == "none"


@given(source=st.text(min_size=501, max_size=1000))
@settings(max_examples=60, deadline=None)
def test_parser_rejects_overlong_source_without_echo(source: str) -> None:
    result = parse_persian_word_problem(source)

    assert result["status"] == "not_interpreted"
    assert result["reason"] == "source_out_of_bounds"
    assert source not in json.dumps(result, ensure_ascii=False)
