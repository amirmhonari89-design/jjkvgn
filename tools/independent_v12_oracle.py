#!/usr/bin/env python3
"""Independent, non-evaluating exact oracle for TASK-010 V12 source solution sets.

This test-only oracle deliberately does not import Fahmyar's production lexer,
parser, AST, or solver. It uses a small tokenizer/recursive-descent parser and
Fraction arithmetic. It never evaluates fixture text as Python code.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import re
from typing import Optional

DIGITS = str.maketrans({**{chr(0x06F0+i): str(i) for i in range(10)},
                        **{chr(0x0660+i): str(i) for i in range(10)},
                        "\u066b": ".", "\u2212": "-", "\u2013": "-",
                        "\u2014": "-", "\u00d7": "*", "\u00b7": "*",
                        "\u22c5": "*", "\u00f7": "/"})
TOKEN = re.compile(r"(?:\d+(?:\.\d+)?|\.\d+)|[xX]|[()+\-*/=]")

@dataclass(frozen=True)
class Affine:
    a: Fraction = Fraction(0)
    b: Fraction = Fraction(0)

    def __add__(self, other: "Affine") -> "Affine":
        return Affine(self.a + other.a, self.b + other.b)

    def __sub__(self, other: "Affine") -> "Affine":
        return Affine(self.a - other.a, self.b - other.b)

    def scale(self, factor: Fraction) -> "Affine":
        return Affine(self.a * factor, self.b * factor)

@dataclass(frozen=True)
class Token:
    kind: str
    text: str

class OutOfScope(ValueError):
    pass

class IndependentParser:
    def __init__(self, text: str):
        if not isinstance(text, str) or not text.strip():
            raise OutOfScope("missing or blank expression")
        raw = text.translate(DIGITS)
        # Numeric grouping separators, comma decimals, powers, roots, functions,
        # uppercase variables, and unknown glyphs are outside this oracle's scope.
        if any(ch in raw for ch in (",", "\u066c", "²", "³", "^", "√", "|")):
            raise OutOfScope("unsupported notation")
        self.tokens = self._tokenize(raw)
        self.i = 0

    @staticmethod
    def _tokenize(raw: str) -> list[Token]:
        tokens: list[Token] = []
        i = 0
        previous_kind: Optional[str] = None
        while i < len(raw):
            if raw[i].isspace():
                j = i
                while j < len(raw) and raw[j].isspace():
                    j += 1
                next_char = raw[j] if j < len(raw) else ""
                # Preserve harmless whitespace around operators and parentheses.
                # The only whitespace adjacency admitted as multiplication is
                # the explicitly registered `3 x` form (not `1 2` or `x y`).
                if previous_kind == "NUMBER" and next_char == "x":
                    tokens.append(Token("*", "*"))
                    previous_kind = "*"  # avoid inserting the same implicit product again
                elif previous_kind in {None, "+", "-", "*", "/", "=", "("} or next_char in {"+", "-", "*", "/", "=", ")"}:
                    pass
                elif j == len(raw):
                    pass
                else:
                    raise OutOfScope("ambiguous whitespace boundary")
                i = j
                continue
            match = TOKEN.match(raw, i)
            if not match:
                raise OutOfScope(f"unsupported character {raw[i]!r}")
            text = match.group(0)
            if text == "X":
                raise OutOfScope("uppercase variable")
            if text == "x":
                kind = "X"
            elif text[0].isdigit() or text[0] == ".":
                if text.count(".") > 1:
                    raise OutOfScope("malformed numeric literal")
                kind = "NUMBER"
            else:
                kind = text
            # 1/2x and 2/3x are intentionally ambiguous; require (1/2)x
            # or 1/2*x. Do not silently attach x to a denominator.
            if kind == "X" and previous_kind == "NUMBER" and len(tokens) >= 2 and tokens[-2].kind == "/":
                raise OutOfScope("ambiguous implicit multiplication after division")
            # Insert only grammar-permitted implicit multiplication.
            if previous_kind in {"NUMBER", "X", ")"} and kind in {"X", "("}:
                tokens.append(Token("*", "*"))
            elif previous_kind == ")" and kind == "NUMBER":
                raise OutOfScope("number adjacent to parenthesized expression")
            tokens.append(Token(kind, text))
            previous_kind = kind
            i = match.end()
        tokens.append(Token("EOF", ""))
        return tokens

    def peek(self) -> str:
        return self.tokens[self.i].kind

    def take(self, kind: Optional[str] = None) -> Token:
        tok = self.tokens[self.i]
        if kind is not None and tok.kind != kind:
            raise OutOfScope(f"expected {kind}, got {tok.kind}")
        self.i += 1
        return tok

    def expression(self) -> Affine:
        value = self.term()
        while self.peek() in {"+", "-"}:
            op = self.take().kind
            rhs = self.term()
            value = value + rhs if op == "+" else value - rhs
        return value

    def term(self) -> Affine:
        value = self.unary()
        while self.peek() in {"*", "/"}:
            op = self.take().kind
            rhs = self.unary()
            if op == "*":
                if value.a and rhs.a:
                    raise OutOfScope("nonlinear product")
                value = Affine(value.a * rhs.b + rhs.a * value.b, value.b * rhs.b)
            else:
                if rhs.a:
                    raise OutOfScope("variable denominator")
                if rhs.b == 0:
                    raise OutOfScope("division by zero")
                value = Affine(value.a / rhs.b, value.b / rhs.b)
        return value

    def unary(self) -> Affine:
        if self.peek() == "+":
            self.take("+")
            return self.unary()
        if self.peek() == "-":
            self.take("-")
            return self.unary().scale(Fraction(-1))
        return self.primary()

    def primary(self) -> Affine:
        kind = self.peek()
        if kind == "NUMBER":
            text = self.take("NUMBER").text
            from decimal import Decimal
            try:
                return Affine(Fraction(0), Fraction(Decimal(text)))
            except Exception as exc:
                raise OutOfScope("invalid numeric literal") from exc
        if kind == "X":
            self.take("X")
            return Affine(Fraction(1), Fraction(0))
        if kind == "(":
            self.take("(")
            inner = self.expression()
            self.take(")")
            return inner
        raise OutOfScope(f"unexpected token {kind}")

    def relation_sides(self) -> list[Affine]:
        sides = [self.expression()]
        while self.peek() == "=":
            self.take("=")
            sides.append(self.expression())
        if self.peek() != "EOF" or len(sides) < 2:
            raise OutOfScope("not a supported equality chain")
        return sides


def _intersect(left: tuple[str, Optional[Fraction]], right: tuple[str, Optional[Fraction]]) -> tuple[str, Optional[Fraction]]:
    if left[0] == "EMPTY" or right[0] == "EMPTY":
        return ("EMPTY", None)
    if left[0] == "ALL_REAL":
        return right
    if right[0] == "ALL_REAL":
        return left
    return ("UNIQUE", left[1]) if left[1] == right[1] else ("EMPTY", None)


def independent_solution_label(problem: str | None, input_mode: str = "typed") -> str | None:
    if input_mode == "ocr_unconfirmed" or not isinstance(problem, str) or not problem.strip():
        return None
    try:
        sides = IndependentParser(problem).relation_sides()
        current: tuple[str, Optional[Fraction]] = ("ALL_REAL", None)
        for left, right in zip(sides, sides[1:]):
            diff = left - right
            if diff.a:
                relation = ("UNIQUE", -diff.b / diff.a)
            elif diff.b == 0:
                relation = ("ALL_REAL", None)
            else:
                relation = ("EMPTY", None)
            current = _intersect(current, relation)
        if current[0] == "UNIQUE":
            q = current[1]
            assert q is not None
            return f"UNIQUE({q.numerator})" if q.denominator == 1 else f"UNIQUE({q.numerator}/{q.denominator})"
        return current[0]
    except OutOfScope:
        return None

@dataclass(frozen=True)
class IndependentBarrier:
    """First independently reproduced step barrier; never mutates source labels."""
    kind: str  # "error" | "abstain" | "none"
    step: int | None
    status: str
    detail: str | None


def _canonical_set(solution: tuple[str, Optional[Fraction]]) -> str:
    kind, value = solution
    if kind != "UNIQUE":
        return kind
    assert value is not None
    text = str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"
    return f"UNIQUE({text})"


def _solution_from_sides(sides: list[Affine]) -> tuple[str, Optional[Fraction]]:
    current: tuple[str, Optional[Fraction]] = ("ALL_REAL", None)
    for left, right in zip(sides, sides[1:]):
        diff = left - right
        if diff.a:
            relation = ("UNIQUE", -diff.b / diff.a)
        elif diff.b == 0:
            relation = ("ALL_REAL", None)
        else:
            relation = ("EMPTY", None)
        current = _intersect(current, relation)
    return current


def _numeric_value(side: Affine) -> Fraction:
    if side.a:
        raise OutOfScope("not a numeric side")
    return side.b


def _looks_solved(sides: list[Affine]) -> Fraction | None:
    if len(sides) != 2:
        return None
    left, right = sides
    if left == Affine(Fraction(1), Fraction(0)) and not right.a:
        return right.b
    if right == Affine(Fraction(1), Fraction(0)) and not left.a:
        return left.b
    return None


def _recognized_substitution(source_sides: list[Affine], actual_sides: list[Affine]) -> tuple[Fraction | None, bool]:
    """Return (candidate q, recognized) using only independent affine algebra.

    This checks whether the numeric sides can be obtained by substituting one exact q
    into the original affine relation. It does not import the product's matcher.
    """
    if len(source_sides) != 2 or len(actual_sides) != 2:
        return None, False
    if any(side.a for side in actual_sides):
        return None, False
    candidates: list[Fraction] = []
    for src, actual in zip(source_sides, actual_sides):
        if src.a:
            candidates.append((actual.b - src.b) / src.a)
        elif src.b != actual.b:
            return None, False
    if not candidates or any(q != candidates[0] for q in candidates[1:]):
        return None, False
    q = candidates[0]
    for src, actual in zip(source_sides, actual_sides):
        if src.a * q + src.b != actual.b:
            return None, False
    return q, True


def _step_parse(expression: str) -> tuple[list[Affine] | None, Affine | None]:
    parser = IndependentParser(expression)
    # Detect equality-chain structure without using the product parser.
    if any(tok.kind == "=" for tok in parser.tokens):
        return parser.relation_sides(), None
    scalar = parser.expression()
    if parser.peek() != "EOF":
        raise OutOfScope("trailing expression tokens")
    return None, scalar


def _role_abstention(role: str, reason: str) -> IndependentBarrier:
    status = "abstain_parse_failure" if role == "equation" and reason == "line_role_structure_mismatch" else "abstain_ambiguous_input"
    if reason in {"unsupported_scope", "unsupported_power", "unsupported_root", "unsupported_function", "unsupported_variable", "nonlinear_product", "variable_denominator"}:
        status = "abstain_unsupported_scope"
    if reason in {"malformed_syntax", "unbalanced_parentheses", "missing_operand"}:
        status = "abstain_parse_failure"
    if reason == "invalid_numeric_literal" or reason == "division_by_zero":
        status = "abstain_invalid_expression"
    return IndependentBarrier("abstain", None, status, reason)


def independent_first_step_barrier(problem: str | None, steps: list[tuple[str, str]],
                                   input_mode: str = "typed") -> IndependentBarrier:
    """Independently replay visible steps and return the first definite error/barrier.

    This is a conservative V12 oracle component. Unsupported or ambiguous structures
    abstain instead of guessing. It does not calculate curator evidence-coverage labels.
    """
    if not isinstance(problem, str) or not problem.strip():
        return IndependentBarrier("abstain", None, "abstain_missing_context", "missing_context")
    if input_mode == "ocr_unconfirmed":
        return IndependentBarrier("abstain", None, "abstain_ambiguous_input", "ocr_unconfirmed_input")
    try:
        source_sides = IndependentParser(problem).relation_sides()
        source_set = _solution_from_sides(source_sides)
    except OutOfScope as exc:
        detail = "division_by_zero" if "division by zero" in str(exc) else "source_not_independently_parseable"
        status = "abstain_invalid_expression" if detail == "division_by_zero" else "abstain_ambiguous_input"
        return IndependentBarrier("abstain", None, status, detail)

    current_set = source_set
    for index, (expression, role) in enumerate(steps, 1):
        if not isinstance(expression, str) or not expression.strip():
            return IndependentBarrier("abstain", index, "abstain_parse_failure", "malformed_syntax")
        terminal = index == len(steps)
        try:
            sides, scalar = _step_parse(expression)
            if sides is None:
                assert scalar is not None
                if role == "equation":
                    return IndependentBarrier("abstain", index, "abstain_parse_failure", "line_role_structure_mismatch")
                if role == "arithmetic_check":
                    return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "line_role_structure_mismatch")
                if role == "substitution_check":
                    return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "substitution_pattern_unrecognized")
                if role == "unknown":
                    return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "answer_line_form_undefined")
                if role == "answer_statement":
                    if scalar.a:
                        return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "answer_line_form_undefined")
                    if source_set[0] != "UNIQUE" or source_set[1] != scalar.b:
                        return IndependentBarrier("error", index, "incorrect", "equivalence_violation")
                    if not terminal:
                        return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "answer_statement_not_terminal")
                    continue
                return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "line_role_undefined")

            contains_x = any(side.a for side in sides)
            if role == "arithmetic_check":
                if contains_x:
                    return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "line_role_structure_mismatch")
                if any(left.b != right.b for left, right in zip(sides, sides[1:])):
                    return IndependentBarrier("error", index, "incorrect", "arithmetic_error")
                continue

            if role == "substitution_check":
                q, recognized = _recognized_substitution(source_sides, sides)
                if not recognized:
                    return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "substitution_pattern_unrecognized")
                if sides[0].b != sides[1].b:
                    return IndependentBarrier("error", index, "incorrect", "substitution_check_failure")
                continue

            if role == "answer_statement":
                if not terminal:
                    return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "answer_statement_not_terminal")
                if not contains_x:
                    claim = _solution_from_sides(sides)
                    if claim != source_set:
                        return IndependentBarrier("error", index, "incorrect", "equivalence_violation")
                    continue
                q = _looks_solved(sides)
                if q is None:
                    return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "answer_line_form_undefined")
                if source_set[0] != "UNIQUE" or source_set[1] != q:
                    return IndependentBarrier("error", index, "incorrect", "equivalence_violation")
                continue

            if role == "unknown":
                if not contains_x:
                    # No-x unknown lines only converge when nonterminal, a single numeric
                    # identity, and a relation that preserves the current solution set.
                    if len(sides) != 2 or terminal:
                        return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "line_role_undefined")
                    if sides[0].b != sides[1].b or _solution_from_sides(sides) != current_set:
                        return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "line_role_undefined")
                    continue

            # Explicit equation or x-bearing unknown: a visible relation must preserve
            # the exact current solution set. Numeric equalities inside a chain are checked
            # first as explicit arithmetic assertions, matching the contract's order.
            if contains_x and len(sides) > 2:
                for left, right in zip(sides, sides[1:]):
                    if not left.a and not right.a and left.b != right.b:
                        return IndependentBarrier("error", index, "incorrect", "arithmetic_error")
            next_set = _solution_from_sides(sides)
            if next_set != current_set:
                return IndependentBarrier("error", index, "incorrect", "equivalence_violation")
            current_set = next_set
        except OutOfScope as exc:
            reason = "division_by_zero" if "division by zero" in str(exc) else "ambiguous_or_unsupported_syntax"
            if reason == "division_by_zero":
                return IndependentBarrier("error", index, "incorrect", "division_by_zero")
            status = "abstain_unsupported_scope" if any(w in str(exc) for w in ("nonlinear", "variable denominator")) else "abstain_ambiguous_input"
            return IndependentBarrier("abstain", index, status, reason)
        except (ArithmeticError, ValueError, TypeError, ZeroDivisionError):
            return IndependentBarrier("abstain", index, "abstain_ambiguous_input", "independent_oracle_uncertain")
    return IndependentBarrier("none", None, "no_barrier", None)


def normalize_fixture_record(record: dict) -> tuple[str | None, list[tuple[str, str]], str]:
    """Normalize Dataset / Vectors source shapes into (problem, steps, input_mode)."""
    problem = record.get("equation", record.get("problem"))
    raw_steps = record.get("student_steps", record.get("steps", [])) or []
    role_map = record.get("line_roles", {}) or {}
    steps: list[tuple[str, str]] = []
    for idx, raw in enumerate(raw_steps, 1):
        if isinstance(raw, dict):
            expression = raw.get("expression", "")
            role = raw.get("line_role", role_map.get(str(idx), "unknown"))
        else:
            expression = raw
            role = role_map.get(str(idx), "unknown")
        if not isinstance(expression, str):
            expression = ""
        if role not in {"equation", "arithmetic_check", "substitution_check", "answer_statement", "unknown"}:
            role = "unknown"
        steps.append((expression, role))
    return problem, steps, record.get("input_mode", "typed")


def verify_independent_first_error(records: list[dict]) -> dict:
    """Compare independently replayed first barriers against source expected_first_error_step.

    Only definite-error positions are required to match exactly. For expected-null records,
    the oracle must not discover a definite error. Any unsupported/ambiguous path is counted
    as unresolved rather than coerced to PASS.
    """
    checked = matched = mismatches = unresolved = errors_found = 0
    details: list[dict] = []
    for record in records:
        expected = record.get("expected_first_error_step", record.get("first_error_step"))
        problem, steps, mode = normalize_fixture_record(record)
        observed = independent_first_step_barrier(problem, steps, mode)
        checked += 1
        if observed.kind == "error":
            errors_found += 1
            if expected == observed.step:
                matched += 1
            else:
                mismatches += 1
                details.append({"id": record.get("test_id", record.get("sample_id")),
                                "expected": expected, "observed": observed.__dict__})
        elif observed.kind == "none":
            if expected is None:
                matched += 1
            else:
                mismatches += 1
                details.append({"id": record.get("test_id", record.get("sample_id")),
                                "expected": expected, "observed": observed.__dict__})
        else:
            if expected is None:
                matched += 1
            else:
                unresolved += 1
                details.append({"id": record.get("test_id", record.get("sample_id")),
                                "expected": expected, "observed": observed.__dict__, "classification":"unresolved"})
    assessed = checked - unresolved
    return {
        "method": "independent Fraction affine parser + independent role/precedence replay; no production parser imports; no eval/exec",
        "checked_records": checked,
        "definite_errors_reproduced": errors_found,
        "assessed_records": assessed,
        "matched": matched,
        "mismatches": mismatches,
        "unresolved_records": unresolved,
        "status": "PASS" if mismatches == 0 and unresolved == 0 else ("PARTIAL" if mismatches == 0 else "FAIL"),
        "details": details,
    }
