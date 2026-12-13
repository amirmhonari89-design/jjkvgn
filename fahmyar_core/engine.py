"""Deterministic, fail-closed reasoning engine for Fahmyar MVP v0.2.4.

This module deliberately returns structured uncertainty rather than guessing line roles.
Evidence coverage is curator metadata and is never generated here.
"""
from __future__ import annotations

from fractions import Fraction
from typing import Any, Optional

from .symbolic import (
    Node, ParseIssue, ParsedChain, Relation, canonical_rational, chain_solution,
    eval_constant, intersect_solution_sets, linearize, match_substitution,
    node_constant_value, node_has_variable, node_is_single_variable,
    node_literal_rational, parse_chain, parse_scalar, relation_solution,
    match_substitution_relation, line_answer_bearing_or_undetermined,
    solution_label,
)

SCOPE_VERSION = "linear_equations_1var_v0.2.4"
ROLES = {"equation", "arithmetic_check", "substitution_check", "answer_statement", "unknown"}
ABSTAIN_REASON_TO_STATUS = {
    "missing_context": "abstain_missing_context",
    "ocr_unconfirmed_input": "abstain_ambiguous_input",
    "unknown_character": "abstain_ambiguous_input",
    "ambiguous_decimal_separator": "abstain_ambiguous_input",
    "whitespace_token_boundary": "abstain_ambiguous_input",
    "unsupported_adjacency": "abstain_ambiguous_input",
    "ambiguous_implicit_product_after_division": "abstain_ambiguous_input",
    "ambiguous_variable_product": "abstain_ambiguous_input",
    "line_role_undefined": "abstain_ambiguous_input",
    "line_role_structure_mismatch": "abstain_parse_failure",  # V6 role layer may override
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
    "division_by_zero": "abstain_invalid_expression",
}


def _base_output() -> dict[str, Any]:
    return {
        "status": "incomplete_no_visible_error",
        "first_error_step": None,
        "abstain_step": None,
        "error_type": None,
        "evidence": None,
        "explanation": "هنوز گام پایانیِ قابل‌تأیید ارائه نشده است.",
        "answer_check": "not_available",
        "answer_candidate": None,
        "answer_candidate_source": None,
        "answer_candidates": [],
        "answer_candidate_solution_set": None,
        "answer_candidate_solution_sets": [],
        "process_assessment": "not_verifiable",
        "abstain_reason": None,
        "scope_version": SCOPE_VERSION,
    }


def _fraction_pair(value: tuple[str, Optional[Fraction]]) -> str:
    return solution_label(value)


def _as_step(raw: Any, index: int, role_map: dict[str, str]) -> tuple[str, str]:
    if isinstance(raw, str):
        expression = raw
        role = role_map.get(str(index), "unknown")
    elif isinstance(raw, dict):
        expression = raw.get("expression", raw.get("text", ""))
        role = raw.get("line_role", role_map.get(str(index), "unknown"))
    else:
        expression = ""
        role = role_map.get(str(index), "unknown")
    if role not in ROLES:
        role = "unknown"
    return expression if isinstance(expression, str) else "", role


def _abstain(out: dict[str, Any], reason: str, message: str, step: Optional[int] = None,
             status: Optional[str] = None) -> None:
    out["status"] = status or ABSTAIN_REASON_TO_STATUS.get(reason, "abstain_ambiguous_input")
    out["abstain_reason"] = reason
    out["abstain_step"] = step
    out["first_error_step"] = None
    out["error_type"] = None
    out["explanation"] = message


def _error(out: dict[str, Any], step: int, error_type: str, message: str,
           previous_expression: Optional[str], current_expression: str,
           previous_set: Optional[str], current_set: Optional[str], role: Optional[str]) -> None:
    if out["status"] == "incorrect" and out["first_error_step"] is not None:
        return
    out["status"] = "incorrect"
    out["first_error_step"] = step
    out["abstain_step"] = None
    out["abstain_reason"] = None
    out["error_type"] = error_type
    out["evidence"] = {
        "previous_expression": previous_expression,
        "current_expression": current_expression,
        "previous_solution_set": previous_set,
        "current_solution_set": current_set,
        "failed_assertion": message,
        "line_role": role,
    }
    out["explanation"] = message


def _parse_status(issue: ParseIssue, *, problem_level: bool) -> str:
    if issue.reason == "line_role_structure_mismatch":
        return "abstain_parse_failure"
    if issue.reason == "division_by_zero" and not problem_level:
        return "incorrect"
    return ABSTAIN_REASON_TO_STATUS.get(issue.reason, "abstain_ambiguous_input")


def _is_terminal_solved(chain: ParsedChain) -> Optional[Fraction]:
    if len(chain.sides) != 2:
        return None
    left, right = chain.sides
    if node_is_single_variable(left):
        return node_constant_value(right)
    if node_is_single_variable(right):
        return node_constant_value(left)
    return None


def _is_literal_terminal_solved(chain: ParsedChain) -> Optional[Fraction]:
    if len(chain.sides) != 2:
        return None
    left, right = chain.sides
    if node_is_single_variable(left):
        return node_literal_rational(right)
    if node_is_single_variable(right):
        return node_literal_rational(left)
    return None


def _scalar_answer_from_chain(chain: ParsedChain) -> Optional[Fraction]:
    if len(chain.sides) != 2:
        return None
    left, right = chain.sides
    if node_is_single_variable(left):
        return node_constant_value(right)
    if node_is_single_variable(right):
        return node_constant_value(left)
    return None


def _is_numeric_chain(chain: ParsedChain) -> bool:
    return all(not node_has_variable(side) for side in chain.sides)


def _classify_equivalence_error(previous: str, current: str) -> str:
    # Conservative classifiers: use a narrow, visible syntax cue; otherwise retain the generic class.
    import re
    if re.search(r"(?:\d+(?:\.\d+)?|\))\s*\([^)]*x", previous) or re.search(r"\d\s*\([^)]*\)", previous):
        return "distributive_property"
    # Moving an additive constant across the equality with the same sign is a common visible pattern.
    if re.search(r"x\s*[+-]\s*\d+(?:\.\d+)?\s*=", previous) and re.search(r"=\s*[^=]*[+]\s*\d", current):
        return "constant_sign_or_transposition_error"
    if re.search(r"x\s*[+-]\s*\d+(?:\.\d+)?\s*=", previous) and re.search(r"=\s*[^=]*-\s*\d", current):
        return "constant_sign_or_transposition_error"
    return "equivalence_violation"


def _role_abstention(role: str, expression: str, reason: str) -> tuple[str, str]:
    if reason == "line_role_structure_mismatch":
        if role == "equation":
            return "abstain_parse_failure", reason
        if role == "arithmetic_check":
            return "abstain_ambiguous_input", reason
    return "abstain_ambiguous_input", reason


def _candidate_from_scalar(value: Fraction, step: int, role: str, kind: str) -> dict[str, Any]:
    return {"value": canonical_rational(value), "source_step": step,
            "source_role": role, "source_kind": kind}


def _set_claim(value: tuple[str, Optional[Fraction]], step: int) -> Optional[dict[str, Any]]:
    if value[0] not in {"ALL_REAL", "EMPTY"}:
        return None
    return {"solution_set": value[0], "source_step": step,
            "source_role": "answer_statement", "source_kind": "answer_statement"}


def _extract_candidates(equation: str, steps: list[tuple[str, str]], source_set: tuple[str, Optional[Fraction]],
                        input_mode: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], Optional[int], bool]:
    scalars: list[dict[str, Any]] = []
    sets: list[dict[str, Any]] = []
    terminal_step: Optional[int] = None
    unresolved_answer_shape = False
    if input_mode == "ocr_unconfirmed":
        return scalars, sets, None, False
    try:
        source_chain = parse_chain(equation, stage="problem")
    except ParseIssue:
        source_chain = None
    for i, (text, role) in enumerate(steps, 1):
        if role == "answer_statement":
            try:
                # Explicit scalar-only answer.
                if "=" not in text:
                    scalar_node = parse_scalar(text)
                    q = eval_constant(scalar_node)
                    scalars.append(_candidate_from_scalar(q, i, role, "answer_statement"))
                    if i == len(steps):
                        terminal_step = i
                    continue
                chain = parse_chain(text)
                if _is_numeric_chain(chain):
                    claim = chain_solution(chain)
                    set_item = _set_claim(claim, i)
                    if set_item:
                        sets.append(set_item)
                        if i == len(steps):
                            terminal_step = i
                    else:
                        unresolved_answer_shape = True
                    continue
                q = _scalar_answer_from_chain(chain)
                if q is not None:
                    scalars.append(_candidate_from_scalar(q, i, role, "answer_statement"))
                    if i == len(steps):
                        terminal_step = i
                else:
                    unresolved_answer_shape = True
            except ParseIssue:
                unresolved_answer_shape = True
        elif role in {"equation", "unknown"}:
            try:
                chain = parse_chain(text)
                q = _is_terminal_solved(chain)
                if q is not None and i == len(steps):
                    scalars.append(_candidate_from_scalar(q, i, role, "terminal_solved_equation"))
                    terminal_step = i
                elif role == "unknown" and i == len(steps) and _is_numeric_chain(chain):
                    unresolved_answer_shape = True
            except ParseIssue:
                if role == "unknown" and "=" not in text:
                    try:
                        eval_constant(parse_scalar(text))
                        unresolved_answer_shape = True
                    except ParseIssue:
                        pass
        elif role == "substitution_check":
            if source_chain is None or len(source_chain.relations) != 1:
                unresolved_answer_shape = True
                continue
            try:
                actual = parse_chain(text)
                if len(actual.relations) != 1:
                    unresolved_answer_shape = True
                    continue
                orig_rel, actual_rel = source_chain.relations[0], actual.relations[0]
                q = match_substitution_relation(orig_rel, actual_rel)
                if q is not None:
                    scalars.append(_candidate_from_scalar(q, i, role, "substitution_check"))
                else:
                    unresolved_answer_shape = True
            except ParseIssue:
                unresolved_answer_shape = True
    unresolved_answer_shape = unresolved_answer_shape or any(
        line_answer_bearing_or_undetermined(expression, role, terminal=(i == len(steps)))
        for i, (expression, role) in enumerate(steps, 1)
    )
    return scalars, sets, terminal_step, unresolved_answer_shape


def _select_candidates(scalars: list[dict[str, Any]], sets: list[dict[str, Any]],
                       source_set: tuple[str, Optional[Fraction]]) -> tuple[Optional[dict[str, Any]], Optional[str], list[dict[str, Any]],
                                                                                Optional[dict[str, Any]], list[dict[str, Any]]]:
    # An explicit set-valued answer takes precedence over scalar extraction only when its later step wins.
    last_scalar = scalars[-1] if scalars else None
    last_set = sets[-1] if sets else None
    if last_set and (not last_scalar or last_set["source_step"] >= last_scalar["source_step"]):
        return None, None, [], last_set, sets
    if not scalars:
        return None, None, [], None, sets
    explicit = [c for c in scalars if c["source_kind"] == "answer_statement"]
    terminal = [c for c in scalars if c["source_kind"] == "terminal_solved_equation"]
    substitutions = [c for c in scalars if c["source_kind"] == "substitution_check"]
    chosen_pool = explicit or terminal or substitutions
    if not chosen_pool:
        return None, None, scalars, None, sets
    if explicit or terminal:
        chosen = chosen_pool[-1]
        return chosen, chosen["source_kind"], scalars, None, []
    values = {c["value"] for c in substitutions}
    if len(values) > 1:
        if source_set[0] == "ALL_REAL":
            return None, "membership_witnesses_only", scalars, None, sets
        return None, "conflicting_candidates", scalars, None, sets
    chosen = substitutions[-1]
    return chosen, ("substitution_check" if len(substitutions) == 1 else "multiple_agreeing_candidates"), scalars, None, sets


def _populate_candidates_without_source(out: dict[str, Any], equation: Optional[str],
                                        steps: list[tuple[str, str]], input_mode: str) -> None:
    """Keep syntactic candidate extraction independent from source validation (V7/V11)."""
    if input_mode == "ocr_unconfirmed" or input_mode not in {"typed", "ocr_confirmed"}:
        out["answer_check"] = "not_verifiable"
        return
    scalars, sets, _terminal, _unresolved = _extract_candidates(
        equation if isinstance(equation, str) else "", steps, ("EMPTY", None), input_mode
    )
    selected, selected_source, all_scalars, selected_set, all_sets = _select_candidates(
        scalars, sets, ("EMPTY", None)
    )
    out["answer_candidates"] = all_scalars
    out["answer_candidate_solution_sets"] = all_sets
    out["answer_candidate"] = selected
    out["answer_candidate_source"] = selected_source
    out["answer_candidate_solution_set"] = selected_set
    out["answer_check"] = "not_verifiable"


def analyze(equation: Optional[str], steps: list[Any] | None = None,
            line_roles: Optional[dict[str, str]] = None, input_mode: str = "typed") -> dict[str, Any]:
    """Analyze visible work under the strict one-variable linear-equation contract."""
    out = _base_output()
    steps = steps or []
    role_map = line_roles or {}
    normalized_steps = [_as_step(raw, i, role_map) for i, raw in enumerate(steps, 1)]

    if equation is None or not isinstance(equation, str) or not equation.strip():
        _abstain(out, "missing_context", "صورت معادلهٔ اصلی ارائه نشده است.")
        _populate_candidates_without_source(out, equation, normalized_steps, input_mode)
        return out
    if input_mode not in {"typed", "ocr_confirmed", "ocr_unconfirmed"}:
        _abstain(out, "missing_context", "حالت ورودی مشخص یا پشتیبانی‌شده نیست.")
        return out
    if input_mode == "ocr_unconfirmed":
        _abstain(out, "ocr_unconfirmed_input", "متن استخراج‌شده از تصویر هنوز تأیید نشده است؛ تحلیل نمادین متوقف شد.",
                 status="abstain_ambiguous_input")
        out["answer_check"] = "not_verifiable"
        return out

    try:
        source_chain = parse_chain(equation, stage="problem")
        source_set = chain_solution(source_chain)
    except ParseIssue as issue:
        reason = issue.reason
        _abstain(out, reason, f"صورت سؤال قابل‌تحلیل قطعی نیست: {issue.message}",
                 status=_parse_status(issue, problem_level=True))
        _populate_candidates_without_source(out, equation, normalized_steps, input_mode)
        return out
    except Exception:
        _abstain(out, "malformed_syntax", "صورت سؤال با دستور زبان نسخهٔ فعلی سازگار نیست.")
        _populate_candidates_without_source(out, equation, normalized_steps, input_mode)
        return out

    current_set = source_set
    previous_expression: Optional[str] = equation
    previous_set_label = _fraction_pair(source_set)
    evaluated_lines = 0
    terminal = False
    step_abstention: Optional[tuple[int, str, str, str]] = None
    first_error_found = False
    recognized_substitutions: list[tuple[int, Fraction, bool]] = []

    for i, (expression, role) in enumerate(normalized_steps, 1):
        if first_error_found or step_abstention is not None:
            break
        if not expression.strip():
            # The closed reason table maps a blank/malformed step to parse_failure,
            # independently of its declared role.
            step_abstention = (i, "abstain_parse_failure", "malformed_syntax", "گام خالی یا نامعتبر است.")
            break

        try:
            # Roles with no equality have explicit special handling.
            if "=" not in expression:
                if role == "equation":
                    raise ParseIssue("line_role_structure_mismatch", "خط با نقش equation باید مساوی داشته باشد.")
                if role == "arithmetic_check":
                    # A numeric single value is not a valid equality assertion.
                    raise ParseIssue("line_role_structure_mismatch", "خط arithmetic_check باید تساوی عددی داشته باشد.")
                if role == "substitution_check":
                    raise ParseIssue("substitution_pattern_unrecognized", "الگوی جایگذاری باید یک تساوی باشد.")
                if role == "unknown":
                    raise ParseIssue("answer_line_form_undefined", "عدد تنها بدون نقش answer_statement پاسخ قطعی محسوب نمی‌شود.")
                if role == "answer_statement":
                    scalar_node = parse_scalar(expression)
                    q = eval_constant(scalar_node)
                    if source_set[0] != "UNIQUE" or source_set[1] != q:
                        _error(out, i, "equivalence_violation", "پاسخ عددیِ اعلام‌شده با مجموعهٔ جواب اصلی سازگار نیست.",
                               previous_expression, expression, previous_set_label, f"UNIQUE({canonical_rational(q)})", role)
                        evaluated_lines += 1
                        first_error_found = True
                    else:
                        evaluated_lines += 1
                        if i == len(normalized_steps):
                            terminal = True
                    continue

            chain = parse_chain(expression, stage="step")
            contains_x = any(node_has_variable(s) for s in chain.sides)
            if role == "arithmetic_check" and contains_x:
                raise ParseIssue("line_role_structure_mismatch", "خط arithmetic_check نباید متغیر x داشته باشد.")

            if role == "arithmetic_check":
                for rel in chain.relations:
                    left_value = eval_constant(rel.left)
                    right_value = eval_constant(rel.right)
                    if left_value != right_value:
                        _error(out, i, "arithmetic_error", "محاسبهٔ عددیِ نوشته‌شده نادرست است.",
                               previous_expression, expression, previous_set_label, previous_set_label, role)
                        evaluated_lines += 1
                        first_error_found = True
                        break
                if not first_error_found:
                    evaluated_lines += 1
                continue

            if role == "substitution_check":
                if len(source_chain.relations) != 1 or len(chain.relations) != 1:
                    raise ParseIssue("substitution_pattern_unrecognized", "جایگذاری روی صورت زنجیره‌ای در این نسخه پشتیبانی نمی‌شود.")
                source_rel, actual_rel = source_chain.relations[0], chain.relations[0]
                q = match_substitution_relation(source_rel, actual_rel)
                if q is None:
                    raise ParseIssue("substitution_pattern_unrecognized", "ساختار جایگذاری با جایگذاری یک مقدار یکتا در همهٔ رخدادهای x تطبیق ندارد.")
                left_value = eval_constant(actual_rel.left)
                right_value = eval_constant(actual_rel.right)
                ok = left_value == right_value
                recognized_substitutions.append((i, q, ok))
                if not ok:
                    _error(out, i, "substitution_check_failure", "جایگذاری صریح انجام‌شده دو طرف معادله را برابر نمی‌کند.",
                           previous_expression, expression, previous_set_label, previous_set_label, role)
                    evaluated_lines += 1
                    first_error_found = True
                else:
                    evaluated_lines += 1
                continue

            if role == "answer_statement":
                # Explicit answers are assessed as claims; a non-terminal answer is a role/structure abstention.
                if i != len(normalized_steps):
                    raise ParseIssue("answer_statement_not_terminal", "پاسخ صریح در میانهٔ راه‌حل آمده و پایانی نیست.")
                if not contains_x and len(chain.sides) >= 2:
                    claim = chain_solution(chain)
                    if claim != source_set:
                        _error(out, i, "equivalence_violation", "مجموعهٔ جواب اعلام‌شده با مجموعهٔ جواب صورت اصلی برابر نیست.",
                               previous_expression, expression, previous_set_label, _fraction_pair(claim), role)
                        evaluated_lines += 1
                        first_error_found = True
                    else:
                        evaluated_lines += 1
                        terminal = True
                    continue
                q = _scalar_answer_from_chain(chain)
                if q is None:
                    raise ParseIssue("answer_line_form_undefined", "فرم پاسخ با الگوهای پاسخ اسکالر این نسخه سازگار نیست.")
                candidate_set = ("UNIQUE", q)
                if source_set[0] != "UNIQUE" or source_set[1] != q:
                    _error(out, i, "equivalence_violation", "پاسخ اسکالر با مجموعهٔ جواب معادلهٔ اصلی سازگار نیست.",
                           previous_expression, expression, previous_set_label, f"UNIQUE({canonical_rational(q)})", role)
                    evaluated_lines += 1
                    first_error_found = True
                else:
                    evaluated_lines += 1
                    terminal = True
                continue

            # Explicit equation role or narrow unknown-role interpretations.
            if role == "unknown":
                if contains_x:
                    # Either orientation of x=q is a solved terminal form. A composite
                    # opposite side is still evaluated exactly; its display is not a literal-only shortcut.
                    q_terminal = _is_terminal_solved(chain) if i == len(normalized_steps) else None
                else:
                    if len(chain.relations) != 1 or i == len(normalized_steps):
                        raise ParseIssue("line_role_undefined", "تساوی عددی با نقش نامشخص در این جایگاه تفسیر یکتایی ندارد.")
                    # Intermediate numeric unknown line is accepted only if it is both a true arithmetic check
                    # and an equation that preserves the current solution set.
                    lv = eval_constant(chain.sides[0]); rv = eval_constant(chain.sides[1])
                    candidate_set = chain_solution(chain)
                    if lv != rv or candidate_set != current_set:
                        raise ParseIssue("line_role_undefined", "تفسیر equation و arithmetic_check برای این خط همگرا نیست.")
                    evaluated_lines += 1
                    continue

            # Equation-state transition (role=equation or safe x-bearing unknown).
            if role == "equation" and not contains_x and len(chain.relations) == 1:
                # A pure numeric equation is a legitimate equation claim, not an arithmetic check.
                pass
            # A false purely-numeric equality embedded in an x-bearing chain is an arithmetic assertion.
            if contains_x and len(chain.relations) > 1:
                for rel in chain.relations:
                    if not node_has_variable(rel.left) and not node_has_variable(rel.right):
                        if eval_constant(rel.left) != eval_constant(rel.right):
                            _error(out, i, "arithmetic_error", "یک رابطهٔ عددی در زنجیره نادرست است.",
                                   previous_expression, expression, previous_set_label, "EMPTY", role)
                            evaluated_lines += 1
                            first_error_found = True
                            break
                if first_error_found:
                    break
            next_set = chain_solution(chain)
            if next_set != current_set:
                err = _classify_equivalence_error(previous_expression or equation, expression)
                _error(out, i, err, "این گام مجموعهٔ جواب را نسبت به گام قبلی تغییر داده است.",
                       previous_expression, expression, previous_set_label, _fraction_pair(next_set), role)
                evaluated_lines += 1
                first_error_found = True
                break
            current_set = next_set
            previous_expression = expression
            previous_set_label = _fraction_pair(current_set)
            evaluated_lines += 1
            if i == len(normalized_steps):
                q = _is_terminal_solved(chain)
                if q is not None:
                    terminal = True

        except ParseIssue as issue:
            status = _parse_status(issue, problem_level=False)
            if issue.reason == "line_role_structure_mismatch":
                status, _ = _role_abstention(role, expression, issue.reason)
            if status == "incorrect" and issue.reason == "division_by_zero":
                _error(out, i, "division_by_zero", "در این گام تقسیم بر صفر دیده می‌شود.",
                       previous_expression, expression, previous_set_label, None, role)
                evaluated_lines += 1
                first_error_found = True
            else:
                step_abstention = (i, status, issue.reason, issue.message)
                break

    # Candidate pass is intentionally independent from the first-error pass.
    scalar_occurrences, set_occurrences, candidate_terminal_step, unresolved_answer_shape = _extract_candidates(
        equation, normalized_steps, source_set, input_mode
    )
    selected, selected_source, all_scalars, selected_set, all_sets = _select_candidates(
        scalar_occurrences, set_occurrences, source_set
    )
    out["answer_candidates"] = all_scalars
    out["answer_candidate_solution_sets"] = all_sets
    out["answer_candidate"] = selected
    out["answer_candidate_source"] = selected_source
    out["answer_candidate_solution_set"] = selected_set

    if first_error_found:
        # A later abstention must not overwrite an established first error.
        pass
    elif step_abstention:
        step_no, status, reason, message = step_abstention
        out["status"] = status
        out["abstain_reason"] = reason
        out["abstain_step"] = step_no
        out["first_error_step"] = None
        out["error_type"] = None
        out["explanation"] = message
    else:
        if selected_source == "conflicting_candidates":
            out["status"] = "incomplete_no_visible_error"
            out["explanation"] = "چند مقدار جایگذاری متفاوت دیده شده و هیچ پاسخ مرجعی برای انتخاب وجود ندارد."
        elif normalized_steps and (terminal or candidate_terminal_step == len(normalized_steps)):
            out["status"] = "correct"
            out["explanation"] = "گام‌های قابل‌مشاهده با مجموعهٔ جواب اصلی سازگارند و نتیجهٔ پایانی قابل‌شناسایی است."
        elif (selected_source in {"substitution_check", "multiple_agreeing_candidates", "membership_witnesses_only"}
              and recognized_substitutions and all(ok for _, _, ok in recognized_substitutions)
              and len(recognized_substitutions) == sum(1 for _, r in normalized_steps if r == "substitution_check")):
            out["status"] = "correct"
            out["explanation"] = "همهٔ جایگذاری‌های صریحِ شناخته‌شده معتبرند؛ این نتیجه به‌تنهایی اعلام مجموعهٔ جواب کامل را ثابت نمی‌کند."
        else:
            out["status"] = "incomplete_no_visible_error"
            out["explanation"] = "خطای قطعی در پیشوند ارزیابی‌شده دیده نشد، اما نتیجهٔ پایانیِ کامل ارائه یا قابل‌تأیید نیست."

    # Answer-check axis is independent of process/status.
    if selected_source in {"conflicting_candidates", "membership_witnesses_only"}:
        out["answer_check"] = "not_verifiable"
    elif selected_set is not None:
        out["answer_check"] = "correct" if selected_set["solution_set"] == source_set[0] else "incorrect"
    elif selected is not None:
        q = Fraction(selected["value"])
        kind = selected["source_kind"]
        if kind == "substitution_check" and source_set[0] in {"ALL_REAL", "EMPTY"}:
            out["answer_check"] = "not_verifiable"
        elif kind == "substitution_check" and source_set[0] == "UNIQUE":
            out["answer_check"] = "correct" if q == source_set[1] else "incorrect"
        elif source_set[0] == "UNIQUE":
            out["answer_check"] = "correct" if q == source_set[1] else "incorrect"
        else:
            out["answer_check"] = "incorrect"
    elif unresolved_answer_shape:
        out["answer_check"] = "not_verifiable"
    else:
        out["answer_check"] = "not_available"

    if out["status"] == "correct":
        out["process_assessment"] = "visible_steps_verified"
    elif evaluated_lines > 0:
        out["process_assessment"] = "partially_verified"
    else:
        out["process_assessment"] = "not_verifiable"

    # V6: enforce the role-specific pair for line_role_structure_mismatch.
    if out["abstain_reason"] == "line_role_structure_mismatch" and out["abstain_step"]:
        _, role = normalized_steps[out["abstain_step"] - 1]
        if role == "equation":
            out["status"] = "abstain_parse_failure"
        elif role == "arithmetic_check":
            out["status"] = "abstain_ambiguous_input"
        else:
            out["status"] = "abstain_ambiguous_input"

    return out


def analyze_fixture_record(record: dict[str, Any], *, is_vector: bool) -> dict[str, Any]:
    """Adapt a source corpus record to the runtime API without leaking expected labels."""
    if is_vector:
        roles = record.get("line_roles", {})
        steps = record.get("steps", [])
        equation = record.get("problem")
        mode = record.get("input_mode", "typed")
    else:
        roles = {}
        steps = record.get("student_steps", [])
        equation = record.get("equation")
        mode = record.get("input_mode", "typed")
    return analyze(equation, steps, roles, mode)
