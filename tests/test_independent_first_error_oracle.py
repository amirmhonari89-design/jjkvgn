import ast
import json
from pathlib import Path

import pytest

from tools.independent_v12_oracle import (
    IndependentBarrier,
    independent_first_step_barrier,
    normalize_fixture_record,
    verify_independent_first_error,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "task010"


def _all_records():
    dataset = json.loads((FIXTURES / "Dataset_v0.3.3-R1.json").read_text(encoding="utf-8"))
    vectors = json.loads((FIXTURES / "Vectors_v0.1.6-R1.json").read_text(encoding="utf-8"))
    return dataset["examples"] + vectors["cases"]


def test_independent_first_error_matches_all_181_source_records():
    result = verify_independent_first_error(_all_records())
    assert result["checked_records"] == 181
    assert result["definite_errors_reproduced"] == 37
    assert result["assessed_records"] == 181
    assert result["matched"] == 181
    assert result["mismatches"] == 0
    assert result["unresolved_records"] == 0
    assert result["status"] == "PASS"


def test_first_definite_error_is_not_overwritten_by_later_bad_syntax():
    result = independent_first_step_barrier(
        "2x=6",
        [("2x=7", "equation"), ("2x=", "equation")],
    )
    assert result.kind == "error"
    assert result.step == 1
    assert result.status == "incorrect"


def test_arithmetic_check_failure_is_classified_at_its_own_step():
    result = independent_first_step_barrier(
        "x+1=5",
        [("2+2=5", "arithmetic_check")],
    )
    assert result == IndependentBarrier("error", 1, "incorrect", "arithmetic_error")


def test_recognized_but_failing_substitution_is_a_definite_error():
    result = independent_first_step_barrier(
        "5(x+2)=35",
        [("5(4+2)=35", "substitution_check")],
    )
    assert result == IndependentBarrier("error", 1, "incorrect", "substitution_check_failure")


def test_unrecognized_or_unsupported_step_abstains_instead_of_guessing():
    result = independent_first_step_barrier(
        "2x=6",
        [("x^2=9", "equation")],
    )
    assert result.kind == "abstain"
    assert result.step == 1


def test_problem_level_ocr_gate_precedes_displayed_errors():
    result = independent_first_step_barrier(
        "2x=6",
        [("2x=7", "equation")],
        input_mode="ocr_unconfirmed",
    )
    assert result.kind == "abstain"
    assert result.step is None
    assert result.detail == "ocr_unconfirmed_input"


def test_valid_trace_has_no_barrier():
    result = independent_first_step_barrier(
        "2x=6",
        [("x=3", "answer_statement")],
    )
    assert result.kind == "none"


def test_mutated_expected_first_error_is_detected():
    record = {
        "test_id": "MUTATION-FIRST-ERROR",
        "problem": "2x=6",
        "steps": ["2x=7"],
        "line_roles": {"1": "equation"},
        "input_mode": "typed",
        "expected_first_error_step": 99,
    }
    result = verify_independent_first_error([record])
    assert result["mismatches"] == 1
    assert result["status"] == "FAIL"


def test_mutating_an_erroring_step_to_a_valid_one_is_detected():
    record = {
        "test_id": "MUTATION-STEP",
        "problem": "2x=6",
        "steps": ["2x=6"],
        "line_roles": {"1": "equation"},
        "input_mode": "typed",
        "expected_first_error_step": 1,
    }
    result = verify_independent_first_error([record])
    assert result["mismatches"] == 1
    assert result["status"] == "FAIL"


def test_oracle_has_no_product_parser_or_dynamic_execution_dependency():
    source = (ROOT / "tools" / "independent_v12_oracle.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imports = []
    calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append(node.module or "")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                calls.append(node.func.id)
            # re.compile is a tokenizer regex constructor, not Python code compilation.
            # The blocked primitive is a direct built-in compile(...) call.
    assert not any(name.startswith("fahmyar_core") for name in imports)
    assert "eval" not in calls
    assert "exec" not in calls
    assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "compile" for node in ast.walk(tree))


def test_source_layer_precedence_matrix_l1_to_l5():
    from fahmyar_core.engine import analyze

    cases = [
        ("L1_before_L2", "?+3.1.2=0", "unknown_character", "abstain_ambiguous_input"),
        ("L1_before_L3", "x?+x^2=0", "unknown_character", "abstain_ambiguous_input"),
        ("L1_before_L4", "x?+=0", "unknown_character", "abstain_ambiguous_input"),
        ("L1_before_L5", "x?+1/0=0", "unknown_character", "abstain_ambiguous_input"),
        ("L2_before_L3", "3.1.2x+x^2=0", "invalid_numeric_literal", "abstain_invalid_expression"),
        ("L2_before_L4", "3.1.2x+=0", "invalid_numeric_literal", "abstain_invalid_expression"),
        ("L2_before_L5", "3.1.2x+1/0=0", "invalid_numeric_literal", "abstain_invalid_expression"),
        ("L3_before_L4", "x^2+=0", "unsupported_power", "abstain_unsupported_scope"),
        ("L3_before_L5", "x^2+1/0=0", "unsupported_power", "abstain_unsupported_scope"),
        ("L4_before_L5", "1/0+=0", "missing_operand", "abstain_parse_failure"),
    ]
    for _name, problem, reason, status in cases:
        output = analyze(problem, [])
        assert output["status"] == status, (_name, output)
        assert output["abstain_reason"] == reason, (_name, output)
        assert output["abstain_step"] is None, (_name, output)


def test_problem_missing_context_l0_precedes_unconfirmed_ocr_l05():
    from fahmyar_core.engine import analyze

    output = analyze(None, [{"expression": "x?+=0", "line_role": "equation"}], input_mode="ocr_unconfirmed")
    assert output["status"] == "abstain_missing_context"
    assert output["abstain_reason"] == "missing_context"
    assert output["abstain_step"] is None


def test_unconfirmed_ocr_l05_precedes_all_displayed_step_failures():
    from fahmyar_core.engine import analyze

    output = analyze("2x=4", [{"expression": "3.1.2x+=0", "line_role": "equation"}], input_mode="ocr_unconfirmed")
    assert output["status"] == "abstain_ambiguous_input"
    assert output["abstain_reason"] == "ocr_unconfirmed_input"
    assert output["abstain_step"] is None


def test_first_definite_error_precedes_later_role_abstention_and_parse_failure():
    from fahmyar_core.engine import analyze

    output = analyze("2x=6", [
        {"expression": "2x=7", "line_role": "equation"},
        {"expression": "x=", "line_role": "answer_statement"},
    ])
    assert output["status"] == "incorrect"
    assert output["first_error_step"] == 1
    assert output["abstain_step"] is None


@pytest.mark.parametrize(
    "case_name,problem,steps,input_mode,expected_status,expected_reason",
    [
        # L0 missing-context barrier must dominate each source-level L1-L5 barrier.
        ("L0_before_L1", None, [{"expression": "?+3=0", "line_role": "equation"}], "typed", "abstain_missing_context", "missing_context"),
        ("L0_before_L2", None, [{"expression": "3.1.2x=0", "line_role": "equation"}], "typed", "abstain_missing_context", "missing_context"),
        ("L0_before_L3", None, [{"expression": "x^2=0", "line_role": "equation"}], "typed", "abstain_missing_context", "missing_context"),
        ("L0_before_L4", None, [{"expression": "x+=0", "line_role": "equation"}], "typed", "abstain_missing_context", "missing_context"),
        ("L0_before_L5", None, [{"expression": "x/0=1", "line_role": "equation"}], "typed", "abstain_missing_context", "missing_context"),
        # L0.5 unconfirmed-OCR barrier must dominate each source-level L1-L5 barrier.
        ("L05_before_L1", "x?+3=0", [], "ocr_unconfirmed", "abstain_ambiguous_input", "ocr_unconfirmed_input"),
        ("L05_before_L2", "3.1.2x=0", [], "ocr_unconfirmed", "abstain_ambiguous_input", "ocr_unconfirmed_input"),
        ("L05_before_L3", "x^2=0", [], "ocr_unconfirmed", "abstain_ambiguous_input", "ocr_unconfirmed_input"),
        ("L05_before_L4", "x+=0", [], "ocr_unconfirmed", "abstain_ambiguous_input", "ocr_unconfirmed_input"),
        ("L05_before_L5", "x/0=1", [], "ocr_unconfirmed", "abstain_ambiguous_input", "ocr_unconfirmed_input"),
    ],
    ids=lambda value: value if isinstance(value, str) else None,
)
def test_all_precedence_pairs_including_l0_and_l05(case_name, problem, steps, input_mode, expected_status, expected_reason):
    from fahmyar_core.engine import analyze

    output = analyze(problem, steps, input_mode=input_mode)
    assert output["status"] == expected_status, (case_name, output)
    assert output["abstain_reason"] == expected_reason, (case_name, output)
    assert output["abstain_step"] is None, (case_name, output)
