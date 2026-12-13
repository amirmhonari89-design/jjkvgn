from fractions import Fraction
import pytest
from fahmyar_core.engine import analyze
from fahmyar_core.symbolic import (
    ParseIssue, canonical_rational, chain_solution, parse_chain, relation_solution,
)


def test_exact_decimal_and_persian_digits():
    assert relation_solution(parse_chain('۰٫۵x+3=5').relations[0]) == ('UNIQUE', Fraction(4))
    assert canonical_rational(Fraction(3, 2)) == '3/2'


def test_chain_intersection_empty():
    assert chain_solution(parse_chain('x+1=2x=3')) == ('EMPTY', None)


def test_negative_denominator():
    assert chain_solution(parse_chain('x/-2=3')) == ('UNIQUE', Fraction(-6))


def test_reject_ambiguous_fraction_adjacency():
    with pytest.raises(ParseIssue) as err:
        parse_chain('1/2x=3')
    assert err.value.reason == 'ambiguous_implicit_product_after_division'


def test_reject_implicit_nonlinear_product():
    with pytest.raises(ParseIssue) as err:
        parse_chain('x(x+1)=2')
    assert err.value.reason == 'nonlinear_product'


def test_reject_explicit_nonlinearity():
    with pytest.raises(ParseIssue) as err:
        chain_solution(parse_chain('2*x*x=4'))
    assert err.value.reason == 'nonlinear_equation'


def test_zero_denominator_problem_abstains():
    out = analyze('x/0=1', [])
    assert out['status'] == 'abstain_invalid_expression'
    assert out['abstain_reason'] == 'division_by_zero'


def test_zero_denominator_step_is_error():
    out = analyze('x=2', [{'expression':'1/0=1','line_role':'arithmetic_check'}])
    assert out['status'] == 'incorrect'
    assert out['first_error_step'] == 1
    assert out['error_type'] == 'division_by_zero'


def test_arithmetic_check_x_role_mismatch():
    out = analyze('x=1', [{'expression':'2x=2','line_role':'arithmetic_check'}])
    assert out['status'] == 'abstain_ambiguous_input'
    assert out['abstain_reason'] == 'line_role_structure_mismatch'


def test_equation_bare_scalar_role_mismatch():
    out = analyze('3(x-4)=21', [{'expression':'11','line_role':'equation'}])
    assert out['status'] == 'abstain_parse_failure'
    assert out['abstain_reason'] == 'line_role_structure_mismatch'


def test_equivalent_steps_and_terminal_answer():
    out = analyze('3(x-4)=21', [
        {'expression':'3x-12=21','line_role':'equation'},
        {'expression':'3x=33','line_role':'equation'},
        {'expression':'x=11','line_role':'answer_statement'},
    ])
    assert out['status'] == 'correct'
    assert out['answer_check'] == 'correct'
    assert out['process_assessment'] == 'visible_steps_verified'
    assert out['answer_candidate']['value'] == '11'


def test_first_error_is_not_overwritten_by_correct_final_answer():
    out = analyze('3(x-4)=21', [
        {'expression':'3x-4=21','line_role':'equation'},
        {'expression':'3x=25','line_role':'equation'},
        {'expression':'x=8','line_role':'answer_statement'},
    ])
    assert out['status'] == 'incorrect'
    assert out['first_error_step'] == 1


def test_substitution_check_exact_ast_and_membership():
    out = analyze('2(x+1)=2x+2', [
        {'expression':'2(5+1)=2*5+2','line_role':'substitution_check'},
        {'expression':'2(7+1)=2*7+2','line_role':'substitution_check'},
    ])
    assert out['status'] == 'correct'
    assert out['answer_candidate_source'] == 'membership_witnesses_only'
    assert out['answer_check'] == 'not_verifiable'


def test_unknown_terminal_solved_line():
    out = analyze('3(x-4)=21', [{'expression':'11=x','line_role':'unknown'}])
    assert out['status'] == 'correct'
    assert out['answer_candidate']['value'] == '11'


def test_unknown_numeric_terminal_fails_closed():
    out = analyze('2(x+1)=2x+2', [{'expression':'0=0','line_role':'unknown'}])
    assert out['status'] == 'abstain_ambiguous_input'
    assert out['abstain_reason'] == 'line_role_undefined'


def test_ocr_unconfirmed_never_interprets_or_extracts():
    out = analyze('2x+3=7', [{'expression':'x=2','line_role':'answer_statement'}], input_mode='ocr_unconfirmed')
    assert out['status'] == 'abstain_ambiguous_input'
    assert out['abstain_reason'] == 'ocr_unconfirmed_input'
    assert out['answer_candidate'] is None


def test_scalar_answer_is_compared_to_source():
    out = analyze('x=2', [{'expression':'5','line_role':'answer_statement'}])
    assert out['status'] == 'incorrect'
    assert out['answer_check'] == 'incorrect'


def test_double_unary_sign_and_implicit_multiplication():
    assert relation_solution(parse_chain('3--x=6').relations[0]) == ('UNIQUE', Fraction(3))
    assert relation_solution(parse_chain('3 x=12').relations[0]) == ('UNIQUE', Fraction(4))


def test_substitution_with_parenthesized_calculation():
    out = analyze('3(x-4)=21', [
        {'expression': '3(11-4)=21', 'line_role': 'substitution_check'},
        {'expression': 'x=11', 'line_role': 'answer_statement'},
    ])
    assert out['status'] == 'correct'
    assert out['answer_candidates'][0]['value'] == '11'


def test_all_real_accepts_distinct_valid_membership_witnesses():
    out = analyze('2(x+1)=2x+2', [
        {'expression': '2(5+1)=2*5+2', 'line_role': 'substitution_check'},
        {'expression': '2(7+1)=2*7+2', 'line_role': 'substitution_check'},
    ])
    assert out['status'] == 'correct'
    assert out['answer_candidate_source'] == 'membership_witnesses_only'
    assert out['answer_candidate'] is None
    assert out['answer_check'] == 'not_verifiable'


def test_explicit_bad_substitution_is_visible_error():
    out = analyze('3(x-4)=21', [
        {'expression': '3(10-4)=21', 'line_role': 'substitution_check'},
    ])
    assert out['status'] == 'incorrect'
    assert out['error_type'] == 'substitution_check_failure'
    assert out['first_error_step'] == 1
    assert out['process_assessment'] == 'partially_verified'


def test_source_abstention_still_extracts_typed_answer_statement():
    out = analyze('x^2=9', [{'expression': 'x=3', 'line_role': 'answer_statement'}])
    assert out['status'] == 'abstain_unsupported_scope'
    assert out['answer_candidate']['value'] == '3'
    assert out['answer_check'] == 'not_verifiable'


def test_unknown_composite_terminal_is_evaluated_exactly():
    out = analyze('3(x-4)=-3', [{'expression': 'x=1+2', 'line_role': 'unknown'}])
    assert out['status'] == 'correct'
    assert out['answer_candidate']['value'] == '3'


def test_answer_statement_wrong_value_for_all_real_is_incorrect():
    out = analyze('2(x+1)=2x+2', [{'expression': 'x=5', 'line_role': 'answer_statement'}])
    assert out['status'] == 'incorrect'
    assert out['answer_check'] == 'incorrect'
    assert out['process_assessment'] == 'partially_verified'


def test_semantic_validator_accepts_engine_output_and_detects_role_tampering():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output
    steps = [{'expression': 'x=2', 'line_role': 'answer_statement'}]
    out = analyze('2x=4', steps)
    assert validate_runtime_output(out, '2x=4', steps) == []
    changed = deepcopy(out)
    changed['answer_candidate']['source_role'] = 'equation'
    issues = validate_runtime_output(changed, '2x=4', steps)
    assert any(issue.rule == 'V3_ROLE_KIND_COMPATIBILITY' for issue in issues)


def test_validator_rejects_nonterminal_solved_equation_candidate():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    steps = [
        {"expression": "x=2", "line_role": "equation"},
        {"expression": "x=3", "line_role": "unknown"},
    ]
    out = analyze("x=3", steps)
    changed = deepcopy(out)
    # The engine correctly attributes the candidate to step 2; forge the provenance.
    changed["answer_candidate"]["source_step"] = 1
    changed["answer_candidates"][0]["source_step"] = 1
    issues = validate_runtime_output(changed, "x=3", steps)
    assert any(issue.rule == "V3_TERMINAL_POSITION" for issue in issues)


def test_validator_rejects_terminal_candidate_not_proved_by_source_line():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    steps = [{"expression": "x=3", "line_role": "unknown"}]
    out = analyze("x=3", steps)
    changed = deepcopy(out)
    changed["answer_candidate"]["value"] = "4"
    changed["answer_candidates"][0]["value"] = "4"
    issues = validate_runtime_output(changed, "x=3", steps)
    assert any(issue.rule == "V3_TERMINAL_PROOF" for issue in issues)


def test_v6_contextual_registry_accepts_two_valid_and_rejects_two_invalid_pairs():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    cases = [
        {
            "equation": "3(x-4)=21",
            "steps": [{"expression": "11", "line_role": "equation"}],
            "valid_status": "abstain_parse_failure",
            "invalid_status": "abstain_ambiguous_input",
        },
        {
            "equation": "x=1",
            "steps": [{"expression": "2x=2", "line_role": "arithmetic_check"}],
            "valid_status": "abstain_ambiguous_input",
            "invalid_status": "abstain_parse_failure",
        },
    ]
    for case in cases:
        good = analyze(case["equation"], case["steps"])
        assert good["status"] == case["valid_status"]
        assert validate_runtime_output(good, case["equation"], case["steps"]) == []

        bad = deepcopy(good)
        bad["status"] = case["invalid_status"]
        issues = validate_runtime_output(bad, case["equation"], case["steps"])
        assert any(issue.rule == "V6_ROLE_CONTEXT" for issue in issues)


def test_v6_rejects_line_role_structure_mismatch_for_unregistered_role_shape():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    steps = [{"expression": "x=2", "line_role": "answer_statement"}]
    output = analyze("x=2", steps)
    changed = deepcopy(output)
    changed["status"] = "abstain_ambiguous_input"
    changed["first_error_step"] = None
    changed["abstain_step"] = 1
    changed["error_type"] = None
    changed["abstain_reason"] = "line_role_structure_mismatch"
    issues = validate_runtime_output(changed, "x=2", steps)
    assert any(issue.rule == "V6_ROLE_CONTEXT" for issue in issues)


def test_v6_rejects_incorrect_source_level_precedence_for_missing_context():
    from copy import deepcopy
    from fahmyar_core.validator import validate_runtime_output

    output = analyze(None, [])
    changed = deepcopy(output)
    changed["status"] = "abstain_ambiguous_input"
    changed["abstain_reason"] = "unknown_character"
    issues = validate_runtime_output(changed, None, [])
    assert any(issue.rule == "V6_SOURCE_PRECEDENCE" for issue in issues)


def test_answer_bearing_ab5_boundary_is_fail_closed_for_ambiguous_coefficient():
    from fahmyar_core.validator import validate_runtime_output

    equation = "3(x-4)=21"
    uncertain = [{"expression": "1?x=33", "line_role": "unknown"}]
    definite_non_answer = [{"expression": "3x=3?", "line_role": "unknown"}]

    uncertain_output = analyze(equation, uncertain)
    assert uncertain_output["answer_check"] == "not_verifiable"
    assert validate_runtime_output(uncertain_output, equation, uncertain) == []

    definite_output = analyze(equation, definite_non_answer)
    assert definite_output["answer_check"] == "not_available"
    assert validate_runtime_output(definite_output, equation, definite_non_answer) == []


def test_seeded_exact_arithmetic_property_sweep_128_cases():
    import random

    rng = random.Random(20261208)
    checked = 0
    for _ in range(128):
        a = rng.choice([n for n in range(-9, 10) if n != 0])
        b = rng.randint(-20, 20)
        c = rng.randint(-20, 20)
        d = rng.randint(-10, 10)
        k = rng.choice([n for n in range(-5, 6) if n != 0])
        sign = "+" if b >= 0 else "-"
        source = f"{a}x{sign}{abs(b)}={c}"
        expected = Fraction(c - b, a)
        assert relation_solution(parse_chain(source).relations[0]) == ("UNIQUE", expected)

        # Multiplying both sides by the same nonzero integer preserves the solution.
        transformed = f"{k}*({a}x{sign}{abs(b)})={k}*({c})"
        assert relation_solution(parse_chain(transformed).relations[0]) == ("UNIQUE", expected)

        # Adding the same integer to both sides also preserves it.
        right_sign = "+" if d >= 0 else "-"
        transformed_add = f"{a}x{sign}{abs(b)}{right_sign}{abs(d)}={c}{right_sign}{abs(d)}"
        assert relation_solution(parse_chain(transformed_add).relations[0]) == ("UNIQUE", expected)
        checked += 1
    assert checked == 128


def test_seeded_parser_noise_never_escapes_expected_parse_errors():
    import random
    from fahmyar_core.symbolic import parse_scalar

    rng = random.Random(90210)
    alphabet = "xyz0123456789+-*/=()?.×٫"
    for _ in range(256):
        candidate = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 18)))
        try:
            parse_scalar(candidate)
        except ParseIssue:
            pass


def test_normative_precedence_scans_all_l1_barriers_before_l2_l3_and_l4():
    from fahmyar_core.symbolic import ParseIssue, parse_chain

    cases = [
        ("3.1.2?x=6", "unknown_character"),            # L1 beats an earlier L2 token.
        ("3.1.2 4=6", "whitespace_token_boundary"),    # L1 beats L2.
        ("3.1.2^=6", "invalid_numeric_literal"),       # L2 beats L3.
        ("x+=3^", "unsupported_power"),               # L3 beats L4.
        ("x+=3/0", "missing_operand"),                # L4 beats L5.
    ]
    for expression, expected_reason in cases:
        try:
            parse_chain(expression, stage="problem")
        except ParseIssue as issue:
            assert issue.reason == expected_reason, (expression, issue.reason)
        else:
            raise AssertionError(f"Expected ParseIssue for {expression!r}")


def test_l1_priority_is_preserved_in_runtime_source_gate():
    output = analyze("3.1.2?x=6", [])
    assert output["status"] == "abstain_ambiguous_input"
    assert output["abstain_reason"] == "unknown_character"


def test_l3_precedence_beats_malformed_syntax_in_problem():
    output = analyze("x+=3^", [])
    assert output["status"] == "abstain_unsupported_scope"
    assert output["abstain_reason"] == "unsupported_power"


@pytest.mark.parametrize(
    "equation,steps,expected_status,expected_reason,expected_answer_check,expected_process",
    [
        (
            "3(x-4)=21",
            ["1=1", "3x-12=21"],
            "abstain_ambiguous_input",
            "line_role_undefined",
            "not_available",
            "not_verifiable",
        ),
        (
            "3(x-4)=21",
            ["x=11", "3x=33"],
            "incomplete_no_visible_error",
            None,
            "not_available",
            "partially_verified",
        ),
        (
            "x=3",
            ["x+2=5"],
            "incomplete_no_visible_error",
            None,
            "not_available",
            "partially_verified",
        ),
    ],
    ids=["AB-CASE-04-nonterminal-numeric-unknown", "AB-CASE-05-nonterminal-solved-form-unknown", "AB-CASE-06-whole-side-not-x"],
)
def test_ab_predicate_r2_requires_terminal_position(
    equation, steps, expected_status, expected_reason, expected_answer_check, expected_process
):
    from fahmyar_core.validator import validate_runtime_output

    output = analyze(equation, steps)
    assert output["status"] == expected_status
    assert output["abstain_reason"] == expected_reason
    assert output["answer_check"] == expected_answer_check
    assert output["process_assessment"] == expected_process
    assert output["answer_candidate"] is None
    assert validate_runtime_output(output, equation, steps) == []
