"""Safe exact parser for Fahmyar's linear-equation MVP.

No eval(), dynamic imports, LLM calls, or symbolic parser with code execution are used.
All arithmetic is exact Fraction arithmetic.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import re
from typing import Iterable, Optional

DIGITS = str.maketrans({
    **{chr(0x06F0 + i): str(i) for i in range(10)},
    **{chr(0x0660 + i): str(i) for i in range(10)},
    "\u066b": ".",
    "\u2212": "-",
    "\u2013": "-",
    "\u2014": "-",
    "\u00d7": "*",
    "\u00b7": "*",
    "\u22c5": "*",
    "\u00f7": "/",
})

@dataclass(frozen=True)
class Node:
    kind: str
    value: object = None
    left: Optional["Node"] = None
    right: Optional["Node"] = None

    @staticmethod
    def number(value: Fraction) -> "Node":
        return Node("num", value)

    @staticmethod
    def variable() -> "Node":
        return Node("var")

    @staticmethod
    def unary(op: str, child: "Node") -> "Node":
        return Node("unary", op, child)

    @staticmethod
    def binary(op: str, left: "Node", right: "Node") -> "Node":
        return Node("binary", op, left, right)

@dataclass(frozen=True)
class Relation:
    left: Node
    right: Node

@dataclass(frozen=True)
class ParsedChain:
    source: str
    normalized: str
    sides: tuple[Node, ...]

    @property
    def relations(self) -> tuple[Relation, ...]:
        return tuple(Relation(self.sides[i], self.sides[i + 1]) for i in range(len(self.sides) - 1))

@dataclass(frozen=True)
class Linear:
    a: Fraction
    b: Fraction

    def __add__(self, other: "Linear") -> "Linear":
        return Linear(self.a + other.a, self.b + other.b)

    def __sub__(self, other: "Linear") -> "Linear":
        return Linear(self.a - other.a, self.b - other.b)

    def scale(self, factor: Fraction) -> "Linear":
        return Linear(self.a * factor, self.b * factor)

class ParseIssue(Exception):
    def __init__(self, reason: str, message: str, *, stage: str = "step"):
        super().__init__(message)
        self.reason = reason
        self.message = message
        self.stage = stage

@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    pos: int

class Lexer:
    TOKEN_RE = re.compile(r"(?:\d+(?:\.\d*)?|\.\d+)|[xX]|[()+\-*/]")

    def __init__(self, text: str):
        self.text = text
        self.tokens: list[Token] = []
        self._scan()

    def _scan(self) -> None:
        s = self.text
        i = 0
        while i < len(s):
            c = s[i]
            if c.isspace():
                i += 1
                continue
            m = self.TOKEN_RE.match(s, i)
            if not m:
                if c.isalpha() and c not in "xX":
                    # Named functions are a known unsupported class.
                    name = re.match(r"[A-Za-z_]+", s[i:])
                    if name:
                        value = name.group(0)
                        if value.lower() in {"sin", "cos", "tan", "log", "ln", "sqrt", "abs"}:
                            raise ParseIssue("unsupported_function", f"تابع {value} در دامنهٔ نسخهٔ فعلی نیست.")
                        raise ParseIssue("unsupported_variable", f"متغیر یا شناسهٔ {value} خارج از دامنه است.")
                if c in "?@#$&;:![]{}\\'\"`":
                    raise ParseIssue("unknown_character", f"نویسهٔ ناشناخته: {c!r}")
                if c == "%":
                    raise ParseIssue("unsupported_operator", "عملگر درصد در دامنه نیست.")
                if c in "^²³":
                    raise ParseIssue("unsupported_power", "توان در دامنهٔ نسخهٔ فعلی نیست.")
                if c == "√":
                    raise ParseIssue("unsupported_root", "رادیکال در دامنهٔ نسخهٔ فعلی نیست.")
                if c == "|":
                    raise ParseIssue("unsupported_absolute_value", "قدر مطلق در دامنهٔ نسخهٔ فعلی نیست.")
                raise ParseIssue("unknown_character", f"نویسهٔ ناشناخته یا پشتیبانی‌نشده: {c!r}")
            text = m.group(0)
            if text == "X":
                raise ParseIssue("unsupported_variable", "فقط متغیر کوچک x پشتیبانی می‌شود.")
            if text == "x":
                kind = "X"
            elif text[0].isdigit() or text[0] == ".":
                if text.count(".") > 1:
                    raise ParseIssue("invalid_numeric_literal", f"عدد نامعتبر: {text}")
                try:
                    value = Fraction(Decimal(text))
                except (InvalidOperation, ValueError, ZeroDivisionError):
                    raise ParseIssue("invalid_numeric_literal", f"عدد نامعتبر: {text}")
                kind = "NUMBER"
                self.tokens.append(Token(kind, text, i))
                i = m.end()
                continue
            else:
                kind = text
            self.tokens.append(Token(kind, text, i))
            i = m.end()
        self.tokens.append(Token("EOF", "", len(s)))

class ExpressionParser:
    def __init__(self, text: str):
        self.text = text
        self.tokens = Lexer(text).tokens
        self.i = 0

    def peek(self) -> Token:
        return self.tokens[self.i]

    def take(self, kind: Optional[str] = None) -> Token:
        tok = self.peek()
        if kind is not None and tok.kind != kind:
            raise ParseIssue("malformed_syntax", f"انتظار {kind}، دریافت {tok.text!r}")
        self.i += 1
        return tok

    def parse(self) -> Node:
        if self.peek().kind == "EOF":
            raise ParseIssue("missing_operand", "عبارت خالی است.")
        node = self.expression()
        if self.peek().kind != "EOF":
            tok = self.peek()
            if tok.kind == "NUMBER" and self._ends_with_group_or_x(node):
                raise ParseIssue("unsupported_adjacency", "چسبیدن عدد به متغیر یا پرانتز پشتیبانی نمی‌شود.")
            raise ParseIssue("malformed_syntax", f"توکن اضافی: {tok.text!r}")
        return node

    def expression(self) -> Node:
        node = self.term()
        while self.peek().kind in {"+", "-"}:
            op = self.take().kind
            if self.peek().kind == "EOF" or self.peek().kind in {")", "="}:
                raise ParseIssue("missing_operand", "پس از عملگر جمع/تفریق، عملوندی وجود ندارد.")
            node = Node.binary(op, node, self.term())
        return node

    def term(self) -> Node:
        node = self.unary()
        while True:
            tok = self.peek()
            if tok.kind in {"*", "/"}:
                op = self.take().kind
                if self.peek().kind in {"EOF", ")", "=", "*", "/"}:
                    raise ParseIssue("missing_operand", "پس از عملگر ضرب/تقسیم، عملوندی وجود ندارد.")
                rhs = self.unary()
                node = Node.binary(op, node, rhs)
                continue
            if self._starts_atom(tok.kind):
                prev = self.tokens[self.i - 1]
                if tok.kind == "NUMBER" or (prev.kind in {"X", "NUMBER"} and tok.kind == "NUMBER"):
                    raise ParseIssue("unsupported_adjacency", "مجاورت عددی مبهم یا پشتیبانی‌نشده است.")
                rhs = self.unary()
                if self._has_variable(node) and self._has_variable(rhs):
                    raise ParseIssue("nonlinear_product", "ضرب ضمنی دو عامل متغیردار خارج از دامنه است.")
                node = Node.binary("*", node, rhs)
                continue
            break
        return node

    def unary(self) -> Node:
        if self.peek().kind in {"+", "-"}:
            op = self.take().kind
            if self.peek().kind == "EOF":
                raise ParseIssue("missing_operand", "علامت یکانی بدون عملوند است.")
            child = self.unary()
            return child if op == "+" else Node.unary("-", child)
        return self.atom()

    def atom(self) -> Node:
        tok = self.peek()
        if tok.kind == "NUMBER":
            self.take()
            try:
                return Node.number(Fraction(Decimal(tok.text)))
            except Exception:
                raise ParseIssue("invalid_numeric_literal", f"عدد نامعتبر: {tok.text}")
        if tok.kind == "X":
            self.take()
            return Node.variable()
        if tok.kind == "(":
            self.take("(")
            node = self.expression()
            if self.peek().kind != ")":
                raise ParseIssue("unbalanced_parentheses", "پرانتز بسته وجود ندارد.")
            self.take(")")
            return node
        if tok.kind == "EOF":
            raise ParseIssue("missing_operand", "عملوند مورد انتظار است.")
        if tok.kind == ")":
            raise ParseIssue("unbalanced_parentheses", "پرانتز بستهٔ اضافی وجود دارد.")
        raise ParseIssue("malformed_syntax", f"شروع عبارت نامعتبر است: {tok.text!r}")

    @staticmethod
    def _starts_atom(kind: str) -> bool:
        return kind in {"NUMBER", "X", "("}

    @staticmethod
    def _has_variable(node: Node) -> bool:
        if node.kind == "var":
            return True
        if node.kind == "unary":
            return ExpressionParser._has_variable(node.left)
        if node.kind == "binary":
            return ExpressionParser._has_variable(node.left) or ExpressionParser._has_variable(node.right)
        return False

    @staticmethod
    def _ends_with_group_or_x(node: Node) -> bool:
        return ExpressionParser._has_variable(node) or node.kind in {"binary", "unary"}


def normalize_text(text: str) -> str:
    """Normalize text while enforcing the normative L1 -> L2 -> L3 scan order.

    L1 is checked over the whole input before a malformed numeric token (L2),
    a recognized out-of-scope construct (L3), or grammar parsing (L4) can win.
    """
    if not isinstance(text, str):
        raise ParseIssue("malformed_syntax", "ورودی باید متن باشد.")

    s = text.translate(DIGITS)

    # L1 — input-reading barriers take precedence over every later layer.
    if "," in s or "\u066c" in s:
        raise ParseIssue("ambiguous_decimal_separator", "ویرگول جداکنندهٔ اعشار در این نسخه مبهم است.")
    if re.search(r"\d\s+\d", s):
        raise ParseIssue("whitespace_token_boundary", "فاصله میان دو رقم مرز توکن است و نباید حذف شود.")

    compact = re.sub(r"\s+", "", s)
    if re.search(r"\d+x/\d+(?:\.\d+)?x", compact):
        raise ParseIssue("ambiguous_variable_product", "نسبت دو عبارت متغیردار در دامنه نیست.")
    if re.search(r"(?:\d+(?:\.\d+)?|x)/\d+(?:\.\d+)?x", compact):
        raise ParseIssue("ambiguous_implicit_product_after_division", "مجاورت متغیر پس از تقسیم بدون پرانتز مبهم است.")
    if re.search(r"(?:[xX]|\))\d", compact):
        raise ParseIssue("unsupported_adjacency", "چسبیدن عدد به متغیر یا گروه پرانتزی مبهم است.")

    # Unknown punctuation/control glyphs are L1. Recognized mathematical symbols
    # and identifiers are reserved for the L3 scope scan below.
    allowed = set("0123456789xX.()+-*/=\t\n\r ")
    l3_symbols = set("^²³√|%")
    for char in s:
        if char in allowed or char in l3_symbols or char.isalpha():
            continue
        raise ParseIssue("unknown_character", f"نویسهٔ ناشناخته: {char!r}")

    # L2 — malformed numeric literals, after all L1 barriers have been scanned.
    if re.search(r"(?:\d+\.\d*\.)|(?:\.\d+\.)|(?:\d+\.\d+\.\d+)", compact):
        raise ParseIssue("invalid_numeric_literal", "عدد اعشاری چندنقطه‌ای نامعتبر است.")

    # L3 — recognized constructs/identifiers that are known to be outside scope.
    if re.search(r"[A-Za-z]", compact):
        identifiers = re.findall(r"[A-Za-z_]+", compact)
        for identifier in identifiers:
            if identifier.lower() in {"sin", "cos", "tan", "log", "ln", "sqrt", "abs"}:
                raise ParseIssue("unsupported_function", f"تابع {identifier} در دامنهٔ نسخهٔ فعلی نیست.")
            if identifier not in {"x"}:
                raise ParseIssue("unsupported_variable", f"متغیر یا شناسهٔ {identifier} خارج از دامنه است.")
    if any(char in compact for char in "^²³"):
        raise ParseIssue("unsupported_power", "توان در دامنهٔ نسخهٔ فعلی نیست.")
    if "√" in compact:
        raise ParseIssue("unsupported_root", "رادیکال در دامنهٔ نسخهٔ فعلی نیست.")
    if "|" in compact:
        raise ParseIssue("unsupported_absolute_value", "قدر مطلق در دامنهٔ نسخهٔ فعلی نیست.")
    if "%" in compact:
        raise ParseIssue("unsupported_operator", "عملگر درصد در دامنه نیست.")

    # Whitespace is ignored except for the protected digit-token boundary above.
    return compact


def parse_chain(text: str, *, stage: str = "step") -> ParsedChain:
    normalized = normalize_text(text)
    if normalized == "":
        raise ParseIssue("missing_operand", "عبارت خالی است.", stage=stage)
    parts = normalized.split("=")
    if len(parts) < 2:
        raise ParseIssue("malformed_syntax", "یک رابطه باید دست‌کم یک علامت مساوی داشته باشد.", stage=stage)
    if any(part == "" for part in parts):
        raise ParseIssue("missing_operand", "یکی از دو سوی تساوی خالی است.", stage=stage)
    sides: list[Node] = []
    for part in parts:
        try:
            sides.append(ExpressionParser(part).parse())
        except ParseIssue as exc:
            raise ParseIssue(exc.reason, exc.message, stage=stage)
    return ParsedChain(text, normalized, tuple(sides))


def parse_scalar(text: str, *, stage: str = "step") -> Node:
    normalized = normalize_text(text)
    if normalized == "":
        raise ParseIssue("missing_operand", "پاسخ خالی است.", stage=stage)
    try:
        node = ExpressionParser(normalized).parse()
    except ParseIssue as exc:
        raise ParseIssue(exc.reason, exc.message, stage=stage)
    if ExpressionParser._has_variable(node):
        raise ParseIssue("answer_line_form_undefined", "عبارت دارای متغیر، پاسخ اسکالر نیست.", stage=stage)
    return node


def linearize(node: Node, *, explicit_nonlinear: bool = True) -> Linear:
    if node.kind == "num":
        return Linear(Fraction(0), node.value)  # type: ignore[arg-type]
    if node.kind == "var":
        return Linear(Fraction(1), Fraction(0))
    if node.kind == "unary":
        return linearize(node.left).scale(Fraction(-1))  # type: ignore[arg-type]
    left = linearize(node.left)  # type: ignore[arg-type]
    right = linearize(node.right)  # type: ignore[arg-type]
    op = node.value
    if op == "+":
        return left + right
    if op == "-":
        return left - right
    if op == "*":
        if left.a and right.a:
            reason = "nonlinear_equation" if explicit_nonlinear else "nonlinear_product"
            raise ParseIssue(reason, "ضرب دو عبارت متغیردار معادله را غیرخطی می‌کند.")
        if left.a:
            return left.scale(right.b)
        if right.a:
            return right.scale(left.b)
        return Linear(Fraction(0), left.b * right.b)
    if op == "/":
        if right.a:
            raise ParseIssue("variable_denominator", "تقسیم بر عبارت متغیردار پشتیبانی نمی‌شود.")
        if right.b == 0:
            raise ParseIssue("division_by_zero", "تقسیم بر صفر مجاز نیست.")
        return Linear(left.a / right.b, left.b / right.b)
    raise ParseIssue("unsupported_operator", f"عملگر ناشناخته: {op}")


def eval_constant(node: Node) -> Fraction:
    line = linearize(node)
    if line.a:
        raise ParseIssue("unsupported_scope", "عبارت عددی دارای متغیر است.")
    return line.b


def relation_solution(rel: Relation) -> tuple[str, Optional[Fraction]]:
    l = linearize(rel.left)
    r = linearize(rel.right)
    diff = l - r
    if diff.a == 0:
        return ("ALL_REAL", None) if diff.b == 0 else ("EMPTY", None)
    return "UNIQUE", -diff.b / diff.a


def intersect_solution_sets(items: Iterable[tuple[str, Optional[Fraction]]]) -> tuple[str, Optional[Fraction]]:
    result: tuple[str, Optional[Fraction]] = ("ALL_REAL", None)
    for item in items:
        kind, value = item
        if kind == "EMPTY":
            return ("EMPTY", None)
        if kind == "ALL_REAL":
            continue
        if result[0] == "ALL_REAL":
            result = item
        elif result[0] == "UNIQUE" and result[1] == value:
            continue
        else:
            return ("EMPTY", None)
    return result


def chain_solution(chain: ParsedChain) -> tuple[str, Optional[Fraction]]:
    return intersect_solution_sets(relation_solution(r) for r in chain.relations)


def canonical_rational(value: Fraction) -> str:
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value.numerator}/{value.denominator}"


def solution_label(value: tuple[str, Optional[Fraction]]) -> str:
    kind, q = value
    return f"UNIQUE({canonical_rational(q)})" if kind == "UNIQUE" else kind


def node_has_variable(node: Node) -> bool:
    return ExpressionParser._has_variable(node)


def node_is_single_variable(node: Node) -> bool:
    # Accept only expressions that simplify exactly to x (for example, x+0 or 1*x).
    try:
        linear = linearize(node)
    except ParseIssue:
        return False
    return linear.a == 1 and linear.b == 0 and node_has_variable(node)




def line_answer_bearing_or_undetermined(expression: str, role: str, *, terminal: bool) -> bool:
    """Apply the normative AB1–AB5 predicate, including its terminal-position gate.

    This is only consulted when no candidate has been selected. Explicit
    answer_statement (AB1) and substitution_check (AB2) are answer-bearing at
    any position. The automatic unknown/equation branches (AB3–AB5) apply only
    to the final submitted line (PART 2C-2 §1.2).
    """
    if role in {"answer_statement", "substitution_check"}:
        return True  # AB1 / AB2 apply at any position.

    if not terminal:
        return False  # AB3 / AB4 / AB5 are terminal-position only.

    has_x = "x" in expression
    has_equal = "=" in expression
    if role == "unknown" and not has_x and not has_equal:
        return True  # AB3: terminal unknown bare numeric/scalar line.
    if role == "unknown" and not has_x and has_equal:
        return True  # AB4: terminal unknown numeric equality line.

    if role not in {"equation", "unknown"} or expression.count("=") != 1:
        return False

    left_text, right_text = expression.split("=", 1)
    uncertain_marks = ("?", "□", "�", "_")
    for variable_text, constant_text in ((left_text, right_text), (right_text, left_text)):
        if "x" not in variable_text or "x" in constant_text:
            continue
        try:
            probe = parse_chain(f"{variable_text}=0", stage="step")
            is_exact_x = len(probe.sides) == 2 and node_is_single_variable(probe.sides[0])
            if not is_exact_x:
                continue  # A visible non-unit coefficient disproves AB5 despite RHS noise.
            try:
                constant = parse_scalar(constant_text, stage="step")
                if not node_has_variable(constant):
                    return True
            except ParseIssue:
                if any(mark in constant_text for mark in uncertain_marks):
                    return True
        except ParseIssue:
            if any(mark in variable_text for mark in uncertain_marks):
                return True
    return False


def node_literal_rational(node: Node) -> Optional[Fraction]:
    """Return a value only for a single literal rational (not a composite expression)."""
    if node.kind == "num":
        return node.value  # type: ignore[return-value]
    if node.kind == "unary":
        q = node_literal_rational(node.left)  # type: ignore[arg-type]
        if q is not None:
            return -q
    return None


def node_constant_value(node: Node) -> Optional[Fraction]:
    try:
        return eval_constant(node)
    except ParseIssue:
        return None


def _canonical_tree(node: Node) -> tuple:
    if node.kind == "num":
        return ("num", node.value)
    if node.kind == "var":
        return ("var",)
    if node.kind == "unary":
        child = _canonical_tree(node.left)  # type: ignore[arg-type]
        return child if child[0] == "num" and child[1] == 0 else ("neg", child)
    left, right = _canonical_tree(node.left), _canonical_tree(node.right)  # type: ignore[arg-type]
    return (node.value, left, right)


def match_substitution(template: Node, actual: Node) -> Optional[Fraction]:
    """Match one original expression against its explicit substitution rendering.

    Every x in the original syntax tree must be replaced with the same literal rational.
    Implicit and explicit multiplication share the same AST multiplication node.
    """
    found: list[Fraction] = []
    def walk(t: Node, a: Node) -> bool:
        if t.kind == "var":
            q = node_literal_rational(a)
            if q is None:
                return False
            found.append(q)
            return True
        if t.kind != a.kind:
            return False
        if t.kind == "num":
            return t.value == a.value
        if t.kind == "unary":
            return t.value == a.value and walk(t.left, a.left)  # type: ignore[arg-type]
        if t.kind == "binary":
            return t.value == a.value and walk(t.left, a.left) and walk(t.right, a.right)  # type: ignore[arg-type]
        return False
    if not walk(template, actual) or not found:
        return None
    if len(set(found)) != 1:
        return None
    return found[0]


def match_substitution_relation(template: Relation, actual: Relation) -> Optional[Fraction]:
    """Match a whole relation after substituting one literal rational for every x.

    Sides without x must remain structurally identical; sides containing x must
    expose the same literal replacement. This prevents guessing from a coincidental
    numeric equality while supporting expressions such as 3(11-4)=21.
    """
    found: list[Fraction] = []
    for before, after in ((template.left, actual.left), (template.right, actual.right)):
        if node_has_variable(before):
            q = match_substitution(before, after)
            if q is None:
                return None
            found.append(q)
        elif _canonical_tree(before) != _canonical_tree(after):
            return None
    if not found or len(set(found)) != 1:
        return None
    return found[0]


def looks_like_answer_bearing(text: str) -> bool:
    s = text.translate(DIGITS)
    return bool(re.search(r"(?:^|=)\s*[+-]?\d+(?:\.\d+)?\s*$", s) or re.search(r"(?:^|=)\s*x\s*=|=\s*x\s*$", s))
