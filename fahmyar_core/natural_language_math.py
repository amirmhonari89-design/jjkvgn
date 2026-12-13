"""Bounded natural-language arithmetic parser for FAHMYAR 0.9.0-alpha.

This module is deliberately grammar-based, not an LLM and not a general-purpose
Persian understanding system. It recognizes a bounded arithmetic subset and
abstains on unknown, malformed, or ambiguous input. It emits expression text;
it never evaluates input or executes code.
"""
from __future__ import annotations

import re
import unicodedata
from fractions import Fraction
from decimal import Decimal
from dataclasses import dataclass
from typing import Iterable

PARSER_VERSION = "fa-arithmetic-grammar/0.1.0"
MAX_SOURCE_CHARS = 500
MAX_TOKENS = 80
MAX_NESTING = 20
MAX_WORD_NUMBER = 999_999_999

_TRANSLATION = str.maketrans({
    **{chr(0x06F0 + i): str(i) for i in range(10)},
    **{chr(0x0660 + i): str(i) for i in range(10)},
    "ي": "ی", "ى": "ی", "ك": "ک", "ؤ": "و",
    "−": "-", "–": "-", "—": "-", "×": "*", "·": "*", "⋅": "*", "÷": "/",
    "٫": ".", "٬": ",",
})
_TOKEN_RE = re.compile(r"\d+(?:\.\d+)?|[A-Za-z]+|[\u0600-\u06FF]+|[()+\-*/^]")

_SMALL = {
    "صفر": 0, "یک": 1, "يه": 1, "یه": 1, "دو": 2, "سه": 3, "چهار": 4,
    "پنج": 5, "شش": 6, "هفت": 7, "هشت": 8, "نه": 9, "ده": 10,
    "یازده": 11, "دوازده": 12, "سیزده": 13, "چهارده": 14, "پانزده": 15,
    "شانزده": 16, "هفده": 17, "هجده": 18, "نوزده": 19,
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "بیست": 20, "سی": 30, "چهل": 40, "پنجاه": 50, "شصت": 60,
    "هفتاد": 70, "هشتاد": 80, "نود": 90,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_HUNDREDS = {
    "صد": 100, "یکصد": 100, "دویست": 200, "سیصد": 300,
    "چهارصد": 400, "پانصد": 500, "ششصد": 600, "هفتصد": 700,
    "هشتصد": 800, "نهصد": 900, "hundred": 100,
}
_SCALES = {"هزار": 1_000, "هزارتا": 1_000, "thousand": 1_000,
           "میلیون": 1_000_000, "million": 1_000_000}
_NUMBER_WORDS = set(_SMALL) | set(_TENS) | set(_HUNDREDS) | set(_SCALES)

# Longest phrases first. 'و' is only accepted as part of a valid verbal number.
_OPERATOR_PHRASES = [
    (("به", "توان"), "^"), (("to", "the", "power", "of"), "^"),
    (("تقسیم", "بر"), "/"), (("divided", "by"), "/"),
    (("ضرب", "در"), "*"), (("ضربدر",), "*"), (("times",), "*"),
    (("به", "علاوه"), "+"), (("بهعلاوه",), "+"), (("بعلاوه",), "+"),
    (("به", "اضافه"), "+"), (("plus",), "+"),
    (("منهای",), "-"), (("منها",), "-"), (("minus",), "-"),
    (("تقسیم",), "/"), (("ضرب",), "*"),
]
_OPERATOR_PHRASES.sort(key=lambda item: len(item[0]), reverse=True)

_PREFIXES = [
    ("لطفا",), ("حاصل",), ("نتیجه",), ("مقدار",),
    ("حاصل", "عبارت"), ("محاسبه", "کن"), ("حساب", "کن"),
    ("please",), ("calculate",),
]
_SUFFIXES = [
    ("چقدر", "می", "شود"), ("چقدر", "میشود"), ("چند", "می", "شود"),
    ("چند", "میشود"), ("چند", "میشه"), ("را", "حساب", "کن"),
    ("را", "محاسبه", "کن"), ("حساب", "کن"), ("محاسبه", "کن"),
    ("کنید",), ("کن",), ("است",), ("please",), ("calculate",),
]


def _normalize(source: str) -> str:
    text = unicodedata.normalize("NFKC", source).translate(_TRANSLATION)
    text = text.replace("\u200c", " ").replace("\u200d", " ").replace("ـ", "")
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = text.replace("**", "^")
    text = text.replace("٫", ".")
    return re.sub(r"\s+", " ", text).strip().lower()


def _parse_under_100(words: list[str]) -> int | None:
    if not words:
        return 0
    if len(words) == 1:
        word = words[0]
        if word in _SMALL:
            return _SMALL[word]
        return _TENS.get(word)
    if len(words) == 2 and words[0] in _TENS and words[1] in _SMALL and 1 <= _SMALL[words[1]] <= 9:
        return _TENS[words[0]] + _SMALL[words[1]]
    if len(words) == 2 and words[0] in _SMALL and words[1] == "hundred":
        return _SMALL[words[0]] * 100
    return None


def _parse_under_1000(words: list[str]) -> int | None:
    if not words:
        return 0
    if words[0] in _HUNDREDS and len(words) <= 3:
        remainder = _parse_under_100(words[1:])
        if remainder is None:
            return None
        return _HUNDREDS[words[0]] + remainder
    return _parse_under_100(words)


def _parse_word_number(words_with_and: list[str]) -> int | None:
    if not words_with_and or len(words_with_and) > 12:
        return None
    words: list[str] = []
    for i, word in enumerate(words_with_and):
        if word == "و":
            if i == 0 or i == len(words_with_and) - 1 or words_with_and[i - 1] == "و":
                return None
            continue
        words.append(word)
    if not words or any(w not in _NUMBER_WORDS for w in words):
        return None
    if words.count("میلیون") + words.count("million") > 1 or words.count("هزار") + words.count("هزارتا") + words.count("thousand") > 1:
        return None
    million_idx = next((i for i, w in enumerate(words) if w in {"میلیون", "million"}), None)
    if million_idx is not None:
        left = _parse_under_1000(words[:million_idx]) if million_idx else 1
        right = _parse_word_number(words[million_idx + 1:]) if million_idx + 1 < len(words) else 0
        if left is None or right is None or left == 0:
            return None
        value = left * 1_000_000 + right
    else:
        thousand_idx = next((i for i, w in enumerate(words) if w in {"هزار", "هزارتا", "thousand"}), None)
        if thousand_idx is not None:
            left = _parse_under_1000(words[:thousand_idx]) if thousand_idx else 1
            right = _parse_under_1000(words[thousand_idx + 1:]) if thousand_idx + 1 < len(words) else 0
            if left is None or right is None or left == 0:
                return None
            value = left * 1_000 + right
        else:
            value = _parse_under_1000(words)
            if value is None:
                return None
    return value if 0 <= value <= MAX_WORD_NUMBER else None


def _strip_outer_phrases(tokens: list[str]) -> list[str]:
    result = tokens[:]
    changed = True
    while changed:
        changed = False
        for phrase in sorted(_PREFIXES, key=len, reverse=True):
            if tuple(result[:len(phrase)]) == phrase:
                result = result[len(phrase):]
                changed = True
                break
    changed = True
    while changed:
        changed = False
        for phrase in sorted(_SUFFIXES, key=len, reverse=True):
            if len(result) >= len(phrase) and tuple(result[-len(phrase):]) == phrase:
                result = result[:-len(phrase)]
                changed = True
                break
    # Optional polite/request particle immediately before a final command.
    if len(result) >= 2 and result[-2:] == ["لطفا", "محاسبه"]:
        result = result[:-2]
    return result


def _parse_number_at(tokens: list[str], index: int) -> tuple[str, int] | None:
    if index >= len(tokens):
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", tokens[index]):
        return tokens[index], index + 1
    if tokens[index] not in _NUMBER_WORDS:
        return None
    best: tuple[str, int] | None = None
    candidate: list[str] = []
    j = index
    while j < len(tokens) and j - index < 12:
        current = tokens[j]
        if current in _NUMBER_WORDS:
            candidate.append(current)
        elif current == "و" and candidate and j + 1 < len(tokens) and tokens[j + 1] in _NUMBER_WORDS:
            candidate.append(current)
        else:
            break
        value = _parse_word_number(candidate)
        if value is not None:
            best = (str(value), j + 1)
        j += 1
    return best


@dataclass(frozen=True)
class _Lexeme:
    kind: str
    value: str


def _lex(source: str) -> list[_Lexeme] | None:
    normalized = _normalize(source)
    if not normalized or len(normalized) > MAX_SOURCE_CHARS:
        return None
    normalized = re.sub(r"[؟?!.،؛:]+$", "", normalized).strip()
    raw = _TOKEN_RE.findall(normalized)
    # Reject any non-whitespace text that the lexer did not consume.
    joined = "".join(raw)
    if re.sub(r"\s+", "", normalized) != joined:
        return None
    raw = _strip_outer_phrases(raw)
    out: list[_Lexeme] = []
    i = 0
    while i < len(raw):
        token = raw[i]
        if token in {"(", ")", "+", "-", "*", "/", "^"}:
            out.append(_Lexeme("OP", token)); i += 1; continue
        if token in {"منفی", "negative"}:
            out.append(_Lexeme("UNARY", "-")); i += 1; continue
        if token in {"مثبت", "positive"}:
            out.append(_Lexeme("UNARY", "+")); i += 1; continue
        matched = False
        for phrase, operator in _OPERATOR_PHRASES:
            if tuple(raw[i:i + len(phrase)]) == phrase:
                out.append(_Lexeme("OP", operator)); i += len(phrase); matched = True; break
        if matched:
            continue
        number = _parse_number_at(raw, i)
        if number is not None:
            value, end = number
            out.append(_Lexeme("NUMBER", value)); i = end; continue
        return None
    if not out or len(out) > MAX_TOKENS:
        return None
    return out


def _parse_ast(lexemes: list[_Lexeme]):
    index = 0
    nesting = 0
    operator_count = 0
    binding = {"+": (10, 11), "-": (10, 11), "*": (20, 21), "/": (20, 21), "^": (30, 30)}

    def expression(min_bp: int = 0):
        nonlocal index, nesting, operator_count
        if index >= len(lexemes):
            raise ValueError("missing_operand")
        token = lexemes[index]
        index += 1
        if token.kind == "NUMBER":
            left = ("number", token.value)
        elif token.kind == "UNARY" or (token.kind == "OP" and token.value in {"+", "-"}):
            operator_count += 1
            if operator_count > 64:
                raise ValueError("too_many_operators")
            left = ("unary", token.value, expression(25))
        elif token.kind == "OP" and token.value == "(":
            nesting += 1
            if nesting > MAX_NESTING:
                raise ValueError("nesting_limit")
            left = expression(0)
            if index >= len(lexemes) or lexemes[index].value != ")":
                raise ValueError("unclosed_parenthesis")
            index += 1
            nesting -= 1
        else:
            raise ValueError("unexpected_token")

        while index < len(lexemes):
            current = lexemes[index]
            if current.kind != "OP" or current.value not in binding:
                break
            left_bp, right_bp = binding[current.value]
            if left_bp < min_bp:
                break
            index += 1
            operator_count += 1
            if operator_count > 64:
                raise ValueError("too_many_operators")
            right = expression(right_bp)
            left = ("binary", current.value, left, right)
        return left

    tree = expression(0)
    if index != len(lexemes):
        raise ValueError("trailing_tokens")
    return tree


def _render(tree) -> str | None:
    kind = tree[0]
    if kind == "number":
        return tree[1]
    if kind == "unary":
        inner = _render(tree[2])
        return None if inner is None else f"{tree[1]}({inner})"
    operator, left_tree, right_tree = tree[1], tree[2], tree[3]
    left = _render(left_tree)
    right = _render(right_tree)
    if left is None or right is None:
        return None
    if operator == "^":
        # The current exact arithmetic engine accepts an integer literal exponent.
        sign = ""
        exponent_tree = right_tree
        if exponent_tree[0] == "unary" and exponent_tree[1] in {"+", "-"} and exponent_tree[2][0] == "number":
            sign = "-" if exponent_tree[1] == "-" else ""
            exponent = exponent_tree[2][1]
        elif exponent_tree[0] == "number":
            exponent = exponent_tree[1]
        else:
            return None
        if not re.fullmatch(r"\d+", exponent) or int(exponent) > 12:
            return None
        return f"({left})^{sign}{exponent}"
    return f"({left}){operator}({right})"


def _constant_value(tree) -> Fraction | None:
    """Evaluate a literal-only subtree for static safety checks (not user code)."""
    kind = tree[0]
    if kind == "number":
        try:
            return Fraction(Decimal(tree[1]))
        except Exception:
            return None
    if kind == "unary":
        value = _constant_value(tree[2])
        if value is None:
            return None
        return value if tree[1] == "+" else -value
    left = _constant_value(tree[2])
    right = _constant_value(tree[3])
    if left is None or right is None:
        return None
    operator = tree[1]
    if operator == "+": return left + right
    if operator == "-": return left - right
    if operator == "*": return left * right
    if operator == "/": return None if right == 0 else left / right
    if operator == "^":
        if right.denominator != 1 or abs(right.numerator) > 12:
            return None
        if left == 0 and right < 0:
            return None
        try:
            return left ** right.numerator
        except (ZeroDivisionError, OverflowError):
            return None
    return None


def _has_static_division_by_zero(tree) -> bool:
    if tree[0] == "binary":
        if tree[1] == "/" and _constant_value(tree[3]) == 0:
            return True
        return _has_static_division_by_zero(tree[2]) or _has_static_division_by_zero(tree[3])
    if tree[0] == "unary":
        return _has_static_division_by_zero(tree[2])
    return False


def parse_natural_arithmetic(source: str) -> dict[str, str] | None:
    """Parse a bounded arithmetic utterance; return None for unsupported/ambiguous text."""
    lexemes = _lex(source)
    if lexemes is None or not any(item.kind == "OP" and item.value in {"+", "-", "*", "/", "^"} for item in lexemes):
        return None
    try:
        tree = _parse_ast(lexemes)
        if _has_static_division_by_zero(tree):
            return None
        expression_text = _render(tree)
        if expression_text is None or len(expression_text) > 500:
            return None
        # Require at least two numeric operands; this avoids interpreting a lone number as a task.
        number_count = sum(1 for item in lexemes if item.kind == "NUMBER")
        if number_count < 2:
            return None
        return {"expression": expression_text, "parser": PARSER_VERSION}
    except (ValueError, RecursionError):
        return None
