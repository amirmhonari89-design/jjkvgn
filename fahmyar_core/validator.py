"""Independent cross-field semantic checks for runtime outputs (TASK-010 V1-V11).

JSON Schema R1 checks output shape/intrinsic constraints. This module checks
input/output relationships that JSON Schema cannot express. Fixture-only V12
is performed by verify_corpus.py, not by the production API.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from .symbolic import (
    ParseIssue, canonical_rational, chain_solution, eval_constant, match_substitution_relation,
    node_constant_value, node_has_variable, node_is_single_variable,
    line_answer_bearing_or_undetermined, parse_chain, parse_scalar, solution_label,
)


@dataclass(frozen=True)
class ValidationIssue:
    rule: str
    message: str


def _steps_and_roles(steps: list[Any] | None, line_roles: dict[str, str] | None) -> list[tuple[str, str]]:
    role_map = line_roles or {}
    result: list[tuple[str, str]] = []
    for i, raw in enumerate(steps or [], 1):
        if isinstance(raw, str):
            expression = raw
            role = role_map.get(str(i), "unknown")
        elif isinstance(raw, dict):
            expression = raw.get("expression", raw.get("text", ""))
            role = raw.get("line_role", role_map.get(str(i), "unknown"))
        else:
            expression, role = "", role_map.get(str(i), "unknown")
        if not isinstance(expression, str):
            expression = ""
        if role not in {"equation", "arithmetic_check", "substitution_check", "answer_statement", "unknown"}:
            role = "unknown"
        result.append((expression, role))
    return result


def _source_failure(equation: str | None, input_mode: str) -> tuple[str, str] | None:
    """Return the normative problem-level barrier, if one exists."""
    if not isinstance(equation, str) or not equation.strip():
        return ("missing_context", "abstain_missing_context")
    if input_mode == "ocr_unconfirmed":
        return ("ocr_unconfirmed_input", "abstain_ambiguous_input")
    try:
        chain_solution(parse_chain(equation, stage="problem"))
        return None
    except ParseIssue as exc:
        reason = exc.reason
        if reason == "division_by_zero":
            status = "abstain_invalid_expression"
        elif reason in {"unknown_character", "ambiguous_decimal_separator", "whitespace_token_boundary",
                        "unsupported_adjacency", "ambiguous_implicit_product_after_division",
                        "ambiguous_variable_product"}:
            status = "abstain_ambiguous_input"
        elif reason == "invalid_numeric_literal":
            status = "abstain_invalid_expression"
        elif reason in {"unsupported_scope", "unsupported_power", "unsupported_root",
                        "unsupported_absolute_value", "unsupported_function", "unsupported_variable",
                        "nonlinear_equation", "nonlinear_product", "variable_denominator",
                        "unsupported_operator"}:
            status = "abstain_unsupported_scope"
        elif reason in {"malformed_syntax", "unbalanced_parentheses", "missing_operand"}:
            status = "abstain_parse_failure"
        else:
            status = "abstain_ambiguous_input"
        return (reason, status)


def _source_solution(equation: str | None, input_mode: str) -> tuple[bool, tuple[str, Fraction | None] | None]:
    if _source_failure(equation, input_mode) is not None:
        return False, None
    try:
        assert isinstance(equation, str)
        sol = chain_solution(parse_chain(equation, stage="problem"))
        return True, sol
    except ParseIssue:
        return False, None


def _candidate_key(item: dict[str, Any]) -> tuple:
    return (item.get("value"), item.get("source_step"), item.get("source_role"), item.get("source_kind"))


def _check_occurrence_source(item: dict[str, Any], equation: str | None,
                             steps: list[tuple[str, str]]) -> str | None:
    """Independently verify that a candidate/set claim is present in its cited input line."""
    idx = item.get("source_step")
    if not isinstance(idx, int) or not (1 <= idx <= len(steps)):
        return "source step is outside the visible trace"
    expression, role = steps[idx - 1]
    kind = item.get("source_kind")
    try:
        if "solution_set" in item:
            if kind != "answer_statement" or role != "answer_statement":
                return "set claims require an answer_statement source"
            claim = chain_solution(parse_chain(expression, stage="step"))
            if claim[0] not in {"ALL_REAL", "EMPTY"} or claim[0] != item.get("solution_set"):
                return "cited line does not prove the declared set claim"
            return None

        expected: Fraction | None = None
        if kind == "answer_statement":
            if role != "answer_statement":
                return "answer_statement kind requires answer_statement role"
            if "=" not in expression:
                expected = eval_constant(parse_scalar(expression, stage="step"))
            else:
                chain = parse_chain(expression, stage="step")
                if len(chain.sides) == 2:
                    left, right = chain.sides
                    if node_is_single_variable(left):
                        expected = node_constant_value(right)
                    elif node_is_single_variable(right):
                        expected = node_constant_value(left)
            if expected is None:
                return "cited line does not contain a supported scalar answer form"
        elif kind == "terminal_solved_equation":
            if role not in {"equation", "unknown"} or idx != len(steps):
                return "terminal solved-form candidate must be the final equation/unknown line"
            chain = parse_chain(expression, stage="step")
            if len(chain.sides) != 2:
                return "terminal solved-form line must contain one equality"
            left, right = chain.sides
            if node_is_single_variable(left):
                expected = node_constant_value(right)
            elif node_is_single_variable(right):
                expected = node_constant_value(left)
            if expected is None:
                return "cited line is not in solved form"
        elif kind == "substitution_check":
            if role != "substitution_check":
                return "substitution candidate requires substitution_check role"
            if not isinstance(equation, str) or not equation.strip():
                return "substitution candidate requires a readable source equation"
            source = parse_chain(equation, stage="problem")
            actual = parse_chain(expression, stage="step")
            if len(source.relations) != 1 or len(actual.relations) != 1:
                return "substitution candidate requires one source and one displayed relation"
            expected = match_substitution_relation(source.relations[0], actual.relations[0])
            if expected is None:
                return "cited line does not match an exact substitution into the source equation"
        else:
            return f"unsupported candidate source_kind: {kind!r}"

        if canonical_rational(expected) != item.get("value"):
            return "candidate value does not equal the exact value derived from its source line"
        return None
    except (ParseIssue, KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        return f"cited source line cannot prove the candidate: {exc}"


def _check_v1_and_v3(output: dict[str, Any], equation: str | None, steps: list[tuple[str, str]], issues: list[ValidationIssue]) -> None:
    n = len(steps)
    abstain_step = output.get("abstain_step")
    if abstain_step is not None and (not isinstance(abstain_step, int) or isinstance(abstain_step, bool) or not (1 <= abstain_step <= n)):
        issues.append(ValidationIssue("V1_INDEX_BOUNDS", f"abstain_step={abstain_step!r} is outside 1..{n}."))
    first_error_step = output.get("first_error_step")
    if first_error_step is not None and (
        not isinstance(first_error_step, int) or isinstance(first_error_step, bool)
        or not (1 <= first_error_step <= n)
    ):
        issues.append(ValidationIssue("V1_INDEX_BOUNDS", f"first_error_step={first_error_step!r} is outside 1..{n}."))
    all_occurrences = list(output.get("answer_candidates", [])) + list(output.get("answer_candidate_solution_sets", []))
    if output.get("answer_candidate") is not None:
        all_occurrences.append(output["answer_candidate"])
    if output.get("answer_candidate_solution_set") is not None:
        all_occurrences.append(output["answer_candidate_solution_set"])
    for item in all_occurrences:
        idx = item.get("source_step")
        if not isinstance(idx, int) or isinstance(idx, bool) or not (1 <= idx <= n):
            issues.append(ValidationIssue("V1_INDEX_BOUNDS", f"source_step={idx!r} is outside 1..{n}."))
            continue
        role = steps[idx - 1][1]
        if item.get("source_role") != role:
            issues.append(ValidationIssue("V3_ROLE_KIND_COMPATIBILITY", f"source step {idx} declares {role!r}, output says {item.get('source_role')!r}."))
        kind = item.get("source_kind")
        if kind == "answer_statement" and role != "answer_statement":
            issues.append(ValidationIssue("V3_ROLE_KIND_COMPATIBILITY", "answer_statement kind requires answer_statement role."))
        elif kind == "substitution_check" and role != "substitution_check":
            issues.append(ValidationIssue("V3_ROLE_KIND_COMPATIBILITY", "substitution_check kind requires substitution_check role."))
        elif kind == "terminal_solved_equation":
            if role not in {"equation", "unknown"}:
                issues.append(ValidationIssue("V3_ROLE_KIND_COMPATIBILITY", "terminal_solved_equation requires equation or unknown role."))
                continue
            if idx != n:
                issues.append(ValidationIssue("V3_TERMINAL_POSITION", "terminal_solved_equation must come from the final submitted line."))
                continue
            try:
                chain = parse_chain(steps[idx - 1][0], stage="step")
                if len(chain.sides) != 2:
                    raise ValueError("a terminal solved equation must contain exactly one equality")
                left, right = chain.sides
                if node_is_single_variable(left):
                    value = node_constant_value(right)
                elif node_is_single_variable(right):
                    value = node_constant_value(left)
                else:
                    value = None
                if value is None or canonical_rational(value) != item.get("value"):
                    raise ValueError("terminal line does not prove the candidate value")
            except (ParseIssue, ValueError, TypeError) as exc:
                issues.append(ValidationIssue("V3_TERMINAL_PROOF", f"terminal candidate is not proved by its source line: {exc}"))
        source_error = _check_occurrence_source(item, equation, steps)
        if source_error:
            issues.append(ValidationIssue("V3_SOURCE_PROVENANCE", source_error))


def _check_v2_selection(output: dict[str, Any], source: tuple[str, Fraction | None] | None,
                        issues: list[ValidationIssue]) -> None:
    scalars = output.get("answer_candidates", [])
    sets = output.get("answer_candidate_solution_sets", [])
    selected = output.get("answer_candidate")
    selected_set = output.get("answer_candidate_solution_set")
    source_tag = output.get("answer_candidate_source")

    if sets:
        if selected_set is None:
            issues.append(ValidationIssue("V5_SET_SELECTION", "non-empty set-claim history requires the selected last set claim."))
        else:
            if selected_set != sets[-1]:
                issues.append(ValidationIssue("V5_SET_SELECTION", "selected set is not the last set-valued answer occurrence."))
            if selected is not None or scalars or source_tag is not None:
                issues.append(ValidationIssue("V5_SET_SELECTION", "set-valued selection must not coexist with scalar candidates/selection."))
    elif selected_set is not None:
        issues.append(ValidationIssue("V5_SET_SELECTION", "selected set is absent from answer_candidate_solution_sets."))

    if not scalars:
        if selected is not None or source_tag is not None:
            issues.append(ValidationIssue("V2_LAST_OCCURRENCE_SELECTION", "scalar selection exists without occurrences."))
        return

    explicit = [c for c in scalars if c.get("source_kind") == "answer_statement"]
    terminal = [c for c in scalars if c.get("source_kind") == "terminal_solved_equation"]
    substitutions = [c for c in scalars if c.get("source_kind") == "substitution_check"]

    if explicit:
        expected, expected_source = explicit[-1], "answer_statement"
    elif terminal:
        expected, expected_source = terminal[-1], "terminal_solved_equation"
    elif substitutions:
        values = {c.get("value") for c in substitutions}
        source_kind = source[0] if source else None
        if len(values) > 1:
            if source_kind == "ALL_REAL":
                expected, expected_source = None, "membership_witnesses_only"
            else:
                expected, expected_source = None, "conflicting_candidates"
        else:
            expected = substitutions[-1]
            expected_source = "substitution_check" if len(substitutions) == 1 else "multiple_agreeing_candidates"
    else:
        expected, expected_source = None, None

    if expected is None:
        if selected is not None:
            issues.append(ValidationIssue("V2_LAST_OCCURRENCE_SELECTION", "candidate should be null for conflict/membership-only state."))
    elif selected is None or _candidate_key(selected) != _candidate_key(expected):
        issues.append(ValidationIssue("V2_LAST_OCCURRENCE_SELECTION", "selected scalar candidate is not the last qualifying occurrence."))
    if source_tag != expected_source:
        issues.append(ValidationIssue("V2_LAST_OCCURRENCE_SELECTION", f"candidate source should be {expected_source!r}, got {source_tag!r}."))


def _check_v4(output: dict[str, Any], issues: list[ValidationIssue]) -> None:
    for item in output.get("answer_candidates", []):
        try:
            value = item["value"]
            if canonical_rational(Fraction(value)) != value:
                raise ValueError("fraction is not reduced/canonical")
        except Exception as exc:
            issues.append(ValidationIssue("V4_CANONICAL_RATIONAL", f"invalid candidate rational: {exc}"))


def _step_reason_status(reason: str, role: str) -> tuple[str, str]:
    """Map a step-level parser/role barrier to its closed status/reason pair."""
    if reason == "line_role_structure_mismatch":
        return ("abstain_parse_failure" if role == "equation" else "abstain_ambiguous_input", reason)
    mapping = {
        "unknown_character": "abstain_ambiguous_input",
        "ambiguous_decimal_separator": "abstain_ambiguous_input",
        "whitespace_token_boundary": "abstain_ambiguous_input",
        "unsupported_adjacency": "abstain_ambiguous_input",
        "ambiguous_implicit_product_after_division": "abstain_ambiguous_input",
        "ambiguous_variable_product": "abstain_ambiguous_input",
        "line_role_undefined": "abstain_ambiguous_input",
        "answer_line_form_undefined": "abstain_ambiguous_input",
        "answer_statement_not_terminal": "abstain_ambiguous_input",
        "substitution_pattern_unrecognized": "abstain_ambiguous_input",
        "unsupported_scope": "abstain_unsupported_scope",
        "unsupported_power": "abstain_unsupported_scope",
        "unsupported_root": "abstain_unsupported_scope",
        "unsupported_absolute_value": "abstain_unsupported_scope",
        "unsupported_function": "abstain_unsupported_scope",
        "unsupported_variable": "abstain_unsupported_scope",
        "nonlinear_equation": "abstain_unsupported_scope",
        "nonlinear_product": "abstain_unsupported_scope",
        "variable_denominator": "abstain_unsupported_scope",
        "unsupported_operator": "abstain_unsupported_scope",
        "malformed_syntax": "abstain_parse_failure",
        "unbalanced_parentheses": "abstain_parse_failure",
        "missing_operand": "abstain_parse_failure",
        "invalid_numeric_literal": "abstain_invalid_expression",
        "division_by_zero": "incorrect",
    }
    return mapping.get(reason, "abstain_ambiguous_input"), reason


def _scalar_answer_from_chain_for_validation(chain) -> Fraction | None:
    if len(chain.sides) != 2:
        return None
    left, right = chain.sides
    if node_is_single_variable(left):
        return node_constant_value(right)
    if node_is_single_variable(right):
        return node_constant_value(left)
    return None


def _solved_value_for_validation(chain) -> Fraction | None:
    return _scalar_answer_from_chain_for_validation(chain)



def _classify_visible_equivalence_error(previous: str, current: str) -> str:
    """Reproduce the specification's conservative visible-syntax error labels."""
    import re

    if re.search(r"(?:\d+(?:\.\d+)?|\))\s*\([^)]*x", previous) or re.search(r"\d\s*\([^)]*\)", previous):
        return "distributive_property"
    if re.search(r"x\s*[+-]\s*\d+(?:\.\d+)?\s*=", previous) and re.search(r"=\s*[^=]*[+]\s*\d", current):
        return "constant_sign_or_transposition_error"
    if re.search(r"x\s*[+-]\s*\d+(?:\.\d+)?\s*=", previous) and re.search(r"=\s*[^=]*-\s*\d", current):
        return "constant_sign_or_transposition_error"
    return "equivalence_violation"

def _replay_first_step_barrier(equation: str, steps: list[tuple[str, str]]) -> tuple[str, int, str, str | None] | None:
    """Independently replay the normative L0-L5 + role order to find the first stop.

    Returns (kind, step, status, reason_or_error_type). This intentionally checks only the
    first stopping event; candidate selection is validated separately by V2-V5/V7.
    """
    source_chain = parse_chain(equation, stage="problem")
    source_set = chain_solution(source_chain)
    current_set = source_set
    previous_expression = equation

    for index, (expression, role) in enumerate(steps, 1):
        if not expression.strip():
            return ("abstain", index, "abstain_parse_failure", "malformed_syntax")

        try:
            # Role-specific handling for lines without an equality precedes parsing as an equation.
            if "=" not in expression:
                if role == "equation":
                    status, reason = _step_reason_status("line_role_structure_mismatch", role)
                    return ("abstain", index, status, reason)
                if role == "arithmetic_check":
                    status, reason = _step_reason_status("line_role_structure_mismatch", role)
                    return ("abstain", index, status, reason)
                if role == "substitution_check":
                    status, reason = _step_reason_status("substitution_pattern_unrecognized", role)
                    return ("abstain", index, status, reason)
                if role == "unknown":
                    status, reason = _step_reason_status("answer_line_form_undefined", role)
                    return ("abstain", index, status, reason)
                if role == "answer_statement":
                    scalar_value = eval_constant(parse_scalar(expression, stage="step"))
                    if source_set[0] != "UNIQUE" or source_set[1] != scalar_value:
                        return ("error", index, "incorrect", "equivalence_violation")
                    continue

            chain = parse_chain(expression, stage="step")
            contains_x = any(node_has_variable(side) for side in chain.sides)

            if role == "arithmetic_check":
                if contains_x:
                    status, reason = _step_reason_status("line_role_structure_mismatch", role)
                    return ("abstain", index, status, reason)
                for relation in chain.relations:
                    if eval_constant(relation.left) != eval_constant(relation.right):
                        return ("error", index, "incorrect", "arithmetic_error")
                continue

            if role == "substitution_check":
                if len(source_chain.relations) != 1 or len(chain.relations) != 1:
                    status, reason = _step_reason_status("substitution_pattern_unrecognized", role)
                    return ("abstain", index, status, reason)
                source_rel, actual_rel = source_chain.relations[0], chain.relations[0]
                value = match_substitution_relation(source_rel, actual_rel)
                if value is None:
                    status, reason = _step_reason_status("substitution_pattern_unrecognized", role)
                    return ("abstain", index, status, reason)
                if eval_constant(actual_rel.left) != eval_constant(actual_rel.right):
                    return ("error", index, "incorrect", "substitution_check_failure")
                continue

            if role == "answer_statement":
                if index != len(steps):
                    status, reason = _step_reason_status("answer_statement_not_terminal", role)
                    return ("abstain", index, status, reason)
                if not contains_x and len(chain.sides) >= 2:
                    claim = chain_solution(chain)
                    if claim != source_set:
                        return ("error", index, "incorrect", "equivalence_violation")
                    continue
                value = _scalar_answer_from_chain_for_validation(chain)
                if value is None:
                    status, reason = _step_reason_status("answer_line_form_undefined", role)
                    return ("abstain", index, status, reason)
                if source_set[0] != "UNIQUE" or source_set[1] != value:
                    return ("error", index, "incorrect", "equivalence_violation")
                continue

            if role == "unknown":
                if not contains_x:
                    if len(chain.relations) != 1 or index == len(steps):
                        status, reason = _step_reason_status("line_role_undefined", role)
                        return ("abstain", index, status, reason)
                    left_value = eval_constant(chain.sides[0])
                    right_value = eval_constant(chain.sides[1])
                    candidate_set = chain_solution(chain)
                    if left_value != right_value or candidate_set != current_set:
                        status, reason = _step_reason_status("line_role_undefined", role)
                        return ("abstain", index, status, reason)
                    continue

            # equation role, or an x-bearing unknown line, uses equation-state semantics.
            if contains_x and len(chain.relations) > 1:
                for relation in chain.relations:
                    if not node_has_variable(relation.left) and not node_has_variable(relation.right):
                        if eval_constant(relation.left) != eval_constant(relation.right):
                            return ("error", index, "incorrect", "arithmetic_error")

            next_set = chain_solution(chain)
            if next_set != current_set:
                return ("error", index, "incorrect", _classify_visible_equivalence_error(previous_expression, expression))
            current_set = next_set
            previous_expression = expression

        except ParseIssue as issue:
            if issue.reason == "division_by_zero":
                return ("error", index, "incorrect", "division_by_zero")
            status, reason = _step_reason_status(issue.reason, role)
            return ("abstain", index, status, reason)
        except (ArithmeticError, ValueError, TypeError):
            status, reason = _step_reason_status("malformed_syntax", role)
            return ("abstain", index, status, reason)

    return None


def _check_v6(output: dict[str, Any], equation: str | None, input_mode: str,
              steps: list[tuple[str, str]], source_ok: bool,
              issues: list[ValidationIssue]) -> None:
    status = output.get("status")
    reason = output.get("abstain_reason")
    step = output.get("abstain_step")
    first_error = output.get("first_error_step")
    error_type = output.get("error_type")
    abstain_status = status in {
        "abstain_missing_context", "abstain_ambiguous_input", "abstain_parse_failure",
        "abstain_unsupported_scope", "abstain_invalid_expression",
    }

    # Closed cross-field invariants from the normative runtime contract.
    if abstain_status:
        if reason is None:
            issues.append(ValidationIssue("V6_STATUS_REASON_PAIR", "every abstention must carry exactly one reason."))
        if first_error is not None or error_type is not None:
            issues.append(ValidationIssue("V6_STATUS_REASON_PAIR", "an abstention cannot carry a definite error."))
    else:
        if reason is not None or step is not None:
            issues.append(ValidationIssue("V6_STATUS_REASON_PAIR", "non-abstention status must have null abstain_reason and abstain_step."))
    if status == "incorrect":
        if error_type is None:
            issues.append(ValidationIssue("V6_STATUS_REASON_PAIR", "incorrect must carry one classified error_type."))
    elif error_type is not None:
        issues.append(ValidationIssue("V6_STATUS_REASON_PAIR", "only incorrect status may carry error_type."))

    source_barrier = _source_failure(equation, input_mode)
    if source_barrier is not None:
        expected_reason, expected_status = source_barrier
        if reason != expected_reason or status != expected_status:
            issues.append(ValidationIssue("V6_SOURCE_PRECEDENCE", f"problem-level barrier requires {expected_status}/{expected_reason}."))
        if step is not None or first_error is not None or error_type is not None:
            issues.append(ValidationIssue("V6_SOURCE_PRECEDENCE", "problem-level barrier must not carry a step or a definite error."))
        return

    if isinstance(equation, str) and equation.strip():
        try:
            expected_barrier = _replay_first_step_barrier(equation, steps)
        except ParseIssue:
            expected_barrier = None  # source-level precedence was handled above
        if expected_barrier is not None:
            kind, expected_step, expected_status, expected_detail = expected_barrier
            if kind == "error":
                if status != "incorrect" or first_error != expected_step or step is not None or reason is not None:
                    issues.append(ValidationIssue("V6_PRECEDENCE_COHERENCE", f"first provable error is at step {expected_step}; later stops must not replace it."))
                if error_type != expected_detail:
                    issues.append(ValidationIssue("V6_PRECEDENCE_COHERENCE", f"first error requires error_type={expected_detail!r}, got {error_type!r}."))
            else:
                if status != expected_status or step != expected_step or reason != expected_detail or first_error is not None:
                    issues.append(ValidationIssue("V6_PRECEDENCE_COHERENCE", f"first barrier is {expected_status}/{expected_detail} at step {expected_step}."))
                if expected_detail == "line_role_structure_mismatch" and status != expected_status:
                    issues.append(ValidationIssue("V6_ROLE_CONTEXT", f"declared role {steps[expected_step - 1][1]!r} requires status {expected_status}."))
            return
        if status == "incorrect":
            issues.append(ValidationIssue("V6_PRECEDENCE_COHERENCE", "runtime reports incorrect but no earlier visible error can be reproduced."))
        elif status and status.startswith("abstain_"):
            issues.append(ValidationIssue("V6_PRECEDENCE_COHERENCE", "runtime reports a step-level abstention but no visible barrier can be reproduced."))

    if status == "incorrect":
        if not isinstance(first_error, int) or isinstance(first_error, bool) or not (1 <= first_error <= len(steps)):
            issues.append(ValidationIssue("V6_PRECEDENCE_COHERENCE", "incorrect requires a valid first_error_step."))
        if step is not None or reason is not None:
            issues.append(ValidationIssue("V6_PRECEDENCE_COHERENCE", "a definite error must not be overwritten by abstention."))
        return

    if first_error is not None:
        issues.append(ValidationIssue("V6_PRECEDENCE_COHERENCE", "non-incorrect status must not carry first_error_step."))

    if status and status.startswith("abstain_"):
        if not isinstance(step, int) or not (1 <= step <= len(steps)):
            issues.append(ValidationIssue("V6_PRECEDENCE_COHERENCE", "step-level abstention must point to a visible step."))
            return
        if reason in {"missing_context", "ocr_unconfirmed_input"}:
            issues.append(ValidationIssue("V6_PRECEDENCE_COHERENCE", "problem-level reason cannot be emitted after source validation."))

        role = steps[step - 1][1]
        expression = steps[step - 1][0]
        if reason == "line_role_structure_mismatch":
            valid_equation_mismatch = role == "equation" and "=" not in expression
            valid_arithmetic_mismatch = role == "arithmetic_check" and "x" in expression
            if not (valid_equation_mismatch or valid_arithmetic_mismatch):
                issues.append(ValidationIssue("V6_ROLE_CONTEXT", "line_role_structure_mismatch is invalid for this declared role/line shape."))
            else:
                expected = "abstain_parse_failure" if valid_equation_mismatch else "abstain_ambiguous_input"
                if status != expected:
                    issues.append(ValidationIssue("V6_ROLE_CONTEXT", f"this role/shape requires {expected}."))
            evidence = output.get("evidence")
            if isinstance(evidence, dict) and evidence.get("line_role") not in {None, role}:
                issues.append(ValidationIssue("V6_ROLE_CONTEXT", "evidence.line_role conflicts with authoritative input line role."))


def _answer_bearing_unresolved(output: dict[str, Any], steps: list[tuple[str, str]]) -> bool:
    # This predicate is consulted only when no scalar or set candidate was selected.
    if output.get("answer_candidate") is not None or output.get("answer_candidate_solution_set") is not None:
        return False
    return any(
        line_answer_bearing_or_undetermined(expression, role, terminal=(i == len(steps)))
        for i, (expression, role) in enumerate(steps, 1)
    )


def _check_v7(output: dict[str, Any], source_ok: bool, source: tuple[str, Fraction | None] | None,
              steps: list[tuple[str, str]], issues: list[ValidationIssue]) -> None:
    if not source_ok or source is None:
        expected = "not_verifiable"
    elif output.get("answer_candidate_source") in {"conflicting_candidates", "membership_witnesses_only"}:
        expected = "not_verifiable"
    elif output.get("answer_candidate_solution_set") is not None:
        claim = output["answer_candidate_solution_set"].get("solution_set")
        expected = "correct" if claim == source[0] else "incorrect"
    elif output.get("answer_candidate") is not None:
        candidate = output["answer_candidate"]
        q = Fraction(candidate["value"])
        if candidate.get("source_kind") == "substitution_check" and source[0] in {"ALL_REAL", "EMPTY"}:
            expected = "not_verifiable"
        elif source[0] == "UNIQUE":
            expected = "correct" if q == source[1] else "incorrect"
        elif candidate.get("source_kind") == "substitution_check":
            expected = "not_verifiable"
        else:
            expected = "incorrect"
    else:
        expected = "not_verifiable" if _answer_bearing_unresolved(output, steps) else "not_available"
    if output.get("answer_check") != expected:
        issues.append(ValidationIssue("V7_ANSWER_CHECK", f"expected {expected!r}, got {output.get('answer_check')!r}."))


def _check_v8(output: dict[str, Any], equation: str | None, steps: list[tuple[str, str]],
              issues: list[ValidationIssue]) -> None:
    status = output.get("status")
    if status == "correct":
        expected = "visible_steps_verified"
        n = len(steps)
        selected = output.get("answer_candidate")
        selected_set = output.get("answer_candidate_solution_set")
        source_tag = output.get("answer_candidate_source")
        terminal_answer = False
        if selected_set is not None:
            terminal_answer = (selected_set.get("source_kind") == "answer_statement"
                               and selected_set.get("source_step") == n)
        elif selected is not None and source_tag in {"answer_statement", "terminal_solved_equation"}:
            terminal_answer = selected.get("source_step") == n
        substitution_completion = source_tag in {"substitution_check", "multiple_agreeing_candidates", "membership_witnesses_only"}
        if substitution_completion:
            occurrences = output.get("answer_candidates", [])
            substitution_items = [x for x in occurrences if x.get("source_kind") == "substitution_check"]
            substitution_completion = bool(substitution_items) and all(
                _substitution_occurrence_valid(x, equation, steps) for x in substitution_items
            )
            substitution_completion = substitution_completion and sum(
                1 for _expr, role in steps if role == "substitution_check"
            ) == len(substitution_items)
        if not (terminal_answer or substitution_completion):
            issues.append(ValidationIssue("V8_PROCESS_PREFIX_RULE", "correct requires a terminal answer or a fully verified substitution-only completion."))
    elif status == "incorrect":
        expected = "partially_verified"
    elif status and status.startswith("abstain_"):
        expected = "partially_verified" if (output.get("abstain_step") or 1) > 1 else "not_verifiable"
    else:
        expected = "partially_verified" if steps else "not_verifiable"
    if output.get("process_assessment") != expected:
        issues.append(ValidationIssue("V8_PROCESS_PREFIX_RULE", f"expected {expected!r}, got {output.get('process_assessment')!r}."))


def _substitution_occurrence_valid(item: dict[str, Any], equation: str | None,
                                   steps: list[tuple[str, str]]) -> bool:
    idx = item.get("source_step")
    if not isinstance(idx, int) or isinstance(idx, bool) or not (1 <= idx <= len(steps)):
        return False
    expression, role = steps[idx - 1]
    if role != "substitution_check" or item.get("source_kind") != "substitution_check":
        return False
    try:
        if not isinstance(equation, str) or not equation.strip():
            return False
        source = parse_chain(equation, stage="problem")
        actual = parse_chain(expression, stage="step")
        if len(source.relations) != 1 or len(actual.relations) != 1:
            return False
        if match_substitution_relation(source.relations[0], actual.relations[0]) is None:
            return False
        relation = actual.relations[0]
        return eval_constant(relation.left) == eval_constant(relation.right)
    except (ParseIssue, KeyError, TypeError, ValueError, ZeroDivisionError):
        return False


def _check_v9_v10(output: dict[str, Any], source: tuple[str, Fraction | None] | None,
                  equation: str | None, steps: list[tuple[str, str]],
                  issues: list[ValidationIssue]) -> None:
    occurrences = output.get("answer_candidates", [])
    values = {x.get("value") for x in occurrences}
    substitutions = [x for x in occurrences if x.get("source_kind") == "substitution_check"]
    validity = [_substitution_occurrence_valid(x, equation, steps) for x in substitutions]
    if output.get("answer_candidate_source") == "conflicting_candidates":
        if source is None or not (source[0] == "EMPTY" or source[0] == "UNIQUE"):
            issues.append(ValidationIssue("V9_CONFLICT_CONTEXT", "conflict candidates require UNIQUE or EMPTY source."))
        if len(values) < 2 or output.get("status") != "incorrect" or output.get("error_type") != "substitution_check_failure":
            issues.append(ValidationIssue("V9_CONFLICT_CONTEXT", "conflict requires distinct values and a failing substitution check."))
        if not substitutions or all(validity):
            issues.append(ValidationIssue("V9_CONFLICT_CONTEXT", "at least one recognized substitution occurrence must fail exact equality."))
    if output.get("answer_candidate_source") == "membership_witnesses_only":
        roles = {x.get("source_role") for x in occurrences}
        if source is None or source[0] != "ALL_REAL" or len(values) < 2 or roles != {"substitution_check"}:
            issues.append(ValidationIssue("V10_MEMBERSHIP_CONTEXT", "membership-only requires at least two distinct ALL_REAL substitution witnesses."))
        if not substitutions or not all(validity):
            issues.append(ValidationIssue("V10_MEMBERSHIP_CONTEXT", "every membership witness must be a recognized, valid substitution."))
        if output.get("status") != "correct":
            issues.append(ValidationIssue("V10_MEMBERSHIP_CONTEXT", "all-valid membership witnesses do not by themselves make the trace incomplete."))


def validate_runtime_output(output: dict[str, Any], equation: str | None, steps: list[Any] | None,
                            input_mode: str = "typed", line_roles: dict[str, str] | None = None) -> list[ValidationIssue]:
    """Return all detected V1-V11 semantic violations for one runtime result."""
    issues: list[ValidationIssue] = []
    normalized_steps = _steps_and_roles(steps, line_roles)
    source_ok, source = _source_solution(equation, input_mode)
    _check_v1_and_v3(output, equation, normalized_steps, issues)
    _check_v2_selection(output, source, issues)
    _check_v4(output, issues)
    _check_v6(output, equation, input_mode, normalized_steps, source_ok, issues)
    _check_v7(output, source_ok, source, normalized_steps, issues)
    _check_v8(output, equation, normalized_steps, issues)
    _check_v9_v10(output, source, equation, normalized_steps, issues)
    if input_mode == "ocr_unconfirmed":
        if output.get("answer_candidate") is not None or output.get("answer_candidates") or output.get("answer_candidate_solution_set") is not None or output.get("answer_candidate_solution_sets"):
            issues.append(ValidationIssue("V11_EXTRACTION_GATING", "OCR-unconfirmed input must not yield candidates."))
    return issues
