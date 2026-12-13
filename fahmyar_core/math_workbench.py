"""Deterministic multi-domain mathematics workbench.

This module is deliberately separate from the TASK-010 linear-equation analyzer.
It uses exact Fraction arithmetic, a small non-executable polynomial parser,
closed operation dispatch, bounded input sizes, and explicit abstention for
unsupported mathematics. It never evaluates user-provided Python/code.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
from math import comb, factorial, gcd, isqrt, lcm
import re
from typing import Any, Callable

ENGINE_VERSION = "0.6.0-alpha"
MAX_TEXT_LENGTH = 1000
MAX_POLYNOMIAL_DEGREE = 8
MAX_POWER = 12
MAX_MATRIX_DIMENSION = 6
MAX_LIST_ITEMS = 1000
MAX_RESULT_BITS = 12000
PI = Decimal("3.14159265358979323846264338327950288419716939937510")

DIGIT_TRANSLATION = str.maketrans({
    **{chr(0x06F0 + i): str(i) for i in range(10)},
    **{chr(0x0660 + i): str(i) for i in range(10)},
    "\u066b": ".",  # Arabic decimal separator
    "\u2212": "-",  # minus sign
    "\u2013": "-",
    "\u2014": "-",
    "\u00d7": "*",
    "\u00b7": "*",
    "\u22c5": "*",
    "\u00f7": "/",
})


class MathInputError(ValueError):
    """Safe, user-facing validation or scope error."""

    def __init__(self, code: str, message: str, status: str = "invalid_input"):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def as_fraction(value: Any, field: str = "value") -> Fraction:
    """Parse an exact integer/decimal/fraction string; binary floats are rejected."""
    if isinstance(value, bool) or isinstance(value, float) or value is None:
        raise MathInputError("invalid_number", f"{field} باید عدد صحیح یا متن عدد دقیق باشد.")
    if isinstance(value, int):
        if abs(value).bit_length() > 512:
            raise MathInputError("number_too_large", f"{field} بیش از حد بزرگ است.")
        return Fraction(value)
    if not isinstance(value, str):
        raise MathInputError("invalid_number", f"{field} باید عدد صحیح یا متن عدد دقیق باشد.")
    text = value.translate(DIGIT_TRANSLATION).strip()
    if not text or len(text) > 100 or "," in text or "\u066c" in text:
        raise MathInputError("invalid_number", f"{field} قالب عددی پشتیبانی‌شده ندارد.")
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:/[+-]?\d+)?", text):
        raise MathInputError("invalid_number", f"{field} باید عدد صحیح، اعشاری محدود یا کسر ساده باشد.")
    try:
        if "/" in text:
            numerator, denominator = text.split("/", 1)
            den = int(denominator)
            if den == 0:
                raise MathInputError("division_by_zero", f"مخرج {field} نمی‌تواند صفر باشد.")
            result = Fraction(int(numerator), den)
        else:
            result = Fraction(Decimal(text))
    except (InvalidOperation, ValueError, ZeroDivisionError):
        raise MathInputError("invalid_number", f"{field} عدد معتبر نیست.")
    if result.numerator.bit_length() > 512 or result.denominator.bit_length() > 512:
        raise MathInputError("number_too_large", f"{field} از حد محاسبات دقیق این نسخه بزرگ‌تر است.")
    return result


def fraction_text(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _guard_fraction_size(value: Fraction, field: str = "result") -> Fraction:
    if value.numerator.bit_length() > MAX_RESULT_BITS or value.denominator.bit_length() > MAX_RESULT_BITS:
        raise MathInputError("result_too_large", f"{field} از سقف اندازهٔ خروجی دقیق این نسخه بزرگ‌تر است.", "unsupported_scope")
    return value


def decimal_text(value: Decimal, places: int = 12) -> str:
    with localcontext() as ctx:
        ctx.prec = max(places + 16, 40)
        quant = Decimal(1).scaleb(-places)
        rounded = value.quantize(quant)
        text = format(rounded, "f").rstrip("0").rstrip(".")
        return text or "0"


def fraction_decimal(value: Fraction, places: int = 12) -> str:
    with localcontext() as ctx:
        ctx.prec = max(places + 20, 40)
        return decimal_text(Decimal(value.numerator) / Decimal(value.denominator), places)


def _sqrt_fraction(value: Fraction) -> Fraction | None:
    if value < 0:
        return None
    n_root = isqrt(value.numerator)
    d_root = isqrt(value.denominator)
    if n_root * n_root == value.numerator and d_root * d_root == value.denominator:
        return Fraction(n_root, d_root)
    return None


def _sqrt_decimal(value: Fraction, places: int = 12) -> str:
    with localcontext() as ctx:
        ctx.prec = places + 24
        dec = Decimal(value.numerator) / Decimal(value.denominator)
        return decimal_text(dec.sqrt(), places)


# ------------------------- safe polynomial parser -------------------------

Poly = dict[int, Fraction]  # degree -> exact coefficient
_TOKEN_RE = re.compile(r"(?P<WS>\s+)|(?P<NUMBER>(?:\d+(?:\.\d*)?|\.\d+))|(?P<IDENT>[A-Za-z])|(?P<OP>[()+\-*/^])")


@dataclass(frozen=True)
class _Token:
    kind: str
    text: str
    position: int


def _clean_poly_text(source: str) -> str:
    if not isinstance(source, str) or not source.strip():
        raise MathInputError("missing_expression", "عبارت ریاضی وارد نشده است.")
    if len(source) > MAX_TEXT_LENGTH:
        raise MathInputError("expression_too_long", "طول عبارت از حد مجاز بیشتر است.")
    text = source.translate(DIGIT_TRANSLATION)
    if "," in text or "\u066c" in text:
        raise MathInputError("ambiguous_separator", "جداکنندهٔ اعشار مبهم است؛ از نقطه استفاده کنید.")
    if re.search(r"\d\s+\d", text):
        raise MathInputError("whitespace_token_boundary", "فاصله میان دو رقم مرز توکن است.")
    compact = re.sub(r"\s+", "", text)
    if re.search(r"\d+(?:\.\d+)?/\d+(?:\.\d+)?[A-Za-z]", compact):
        raise MathInputError("ambiguous_implicit_product_after_division", "پس از تقسیم، متغیر باید با پرانتز یا علامت ضرب صریح بیاید.", "unsupported_scope")
    return text


class _PolynomialParser:
    def __init__(self, source: str):
        self.source = _clean_poly_text(source)
        self.tokens = self._tokenize(self.source)
        self.index = 0
        self.variables: set[str] = set()

    @staticmethod
    def _tokenize(text: str) -> list[_Token]:
        tokens: list[_Token] = []
        pos = 0
        while pos < len(text):
            match = _TOKEN_RE.match(text, pos)
            if not match:
                char = text[pos]
                if char in "√|%":
                    raise MathInputError("unsupported_construct", "ریشه، قدرمطلق یا درصد در این عبارت‌نویسی پشتیبانی نمی‌شود.", "unsupported_scope")
                raise MathInputError("unknown_character", "عبارت شامل نویسهٔ ناشناخته یا پشتیبانی‌نشده است.")
            kind = match.lastgroup
            token = match.group(0)
            if kind != "WS":
                if kind == "NUMBER" and len(token) > 80:
                    raise MathInputError("number_too_large", "عدد واردشده بیش از حد طولانی است.")
                normalized_kind = token if kind == "OP" else (kind or "")
                tokens.append(_Token(normalized_kind, token, pos))
            pos = match.end()
        tokens.append(_Token("EOF", "", len(text)))
        return tokens

    def peek(self) -> _Token:
        return self.tokens[self.index]

    def take(self, kind: str | None = None) -> _Token:
        token = self.peek()
        if kind is not None and token.kind != kind:
            raise MathInputError("malformed_syntax", "ساختار عبارت با دستور زبان این نسخه سازگار نیست.")
        self.index += 1
        return token

    @staticmethod
    def _constant(value: Fraction) -> Poly:
        return {} if value == 0 else {0: value}

    @staticmethod
    def _clean(poly: Poly) -> Poly:
        return {degree: coefficient for degree, coefficient in poly.items() if coefficient != 0}

    def parse(self) -> tuple[Poly, str | None]:
        if self.peek().kind == "EOF":
            raise MathInputError("missing_expression", "عبارت خالی است.")
        result = self.expression()
        if self.peek().kind != "EOF":
            raise MathInputError("malformed_syntax", "توکن اضافی در انتهای عبارت وجود دارد.")
        if len(self.variables) > 1:
            raise MathInputError("multiple_variables", "این عملگر فعلاً چندجمله‌ای تک‌متغیره را پشتیبانی می‌کند.", "unsupported_scope")
        return self._clean(result), next(iter(self.variables), None)

    def expression(self) -> Poly:
        result = self.term()
        while self.peek().kind in {"+", "-"}:
            operator = self.take().kind
            right = self.term()
            result = self._add(result, right if operator == "+" else self._scale(right, Fraction(-1)))
        return result

    def term(self) -> Poly:
        result = self.unary()
        while True:
            token = self.peek()
            if token.kind in {"*", "/"}:
                operator = self.take().kind
                right = self.unary()
                if operator == "*":
                    result = self._multiply(result, right)
                else:
                    if any(degree != 0 for degree in right):
                        raise MathInputError("variable_denominator", "تقسیم بر چندجمله‌ای متغیردار در این نسخه پشتیبانی نمی‌شود.", "unsupported_scope")
                    denominator = right.get(0, Fraction(0))
                    if denominator == 0:
                        raise MathInputError("division_by_zero", "تقسیم بر صفر مجاز نیست.")
                    result = self._scale(result, 1 / denominator)
                continue
            if token.kind in {"IDENT", "("}:
                # Conservative implicit multiplication: 2x, 2(x+1), x(x+1), (x+1)(x-1).
                # x2 and (x+1)2 are rejected rather than guessed.
                previous = self.tokens[self.index - 1]
                if token.kind == "IDENT" and previous.kind in {"NUMBER", "IDENT", ")"}:
                    result = self._multiply(result, self.unary())
                    continue
                if token.kind == "(" and previous.kind in {"NUMBER", "IDENT", ")"}:
                    result = self._multiply(result, self.unary())
                    continue
            break
        return result

    def unary(self) -> Poly:
        if self.peek().kind in {"+", "-"}:
            operator = self.take().kind
            value = self.unary()
            return value if operator == "+" else self._scale(value, Fraction(-1))
        return self.power()

    def power(self) -> Poly:
        base = self.atom()
        if self.peek().kind == "^":
            self.take("^")
            sign = 1
            if self.peek().kind in {"+", "-"}:
                sign = -1 if self.take().kind == "-" else 1
            token = self.take("NUMBER")
            if "." in token.text:
                raise MathInputError("non_integer_power", "توان باید عدد صحیح باشد.", "unsupported_scope")
            exponent = sign * int(token.text)
            if exponent < 0:
                if any(degree != 0 for degree in base):
                    raise MathInputError("negative_variable_power", "توان منفی متغیر به تابع گویا نیاز دارد و هنوز پشتیبانی نمی‌شود.", "unsupported_scope")
                value = base.get(0, Fraction(0))
                if value == 0:
                    raise MathInputError("division_by_zero", "صفر به توان منفی تعریف نشده است.")
                return self._constant(value ** exponent)
            if exponent > MAX_POWER:
                raise MathInputError("power_too_large", f"توان بزرگ‌تر از {MAX_POWER} در این نسخه پشتیبانی نمی‌شود.", "unsupported_scope")
            result = self._constant(Fraction(1))
            for _ in range(exponent):
                result = self._multiply(result, base)
            return result
        return base

    def atom(self) -> Poly:
        token = self.peek()
        if token.kind == "NUMBER":
            self.take()
            try:
                value = Fraction(Decimal(token.text))
            except (InvalidOperation, ValueError):
                raise MathInputError("invalid_number", "عدد واردشده معتبر نیست.")
            if value.numerator.bit_length() > 512 or value.denominator.bit_length() > 512:
                raise MathInputError("number_too_large", "عدد از حد محاسبات دقیق این نسخه بزرگ‌تر است.")
            return self._constant(value)
        if token.kind == "IDENT":
            name = self.take().text.lower()
            if name in {"e", "i"}:
                raise MathInputError("named_constant_unsupported", "ثابت‌های ویژه در این شاخه هنوز پشتیبانی نمی‌شوند.", "unsupported_scope")
            self.variables.add(name)
            return {1: Fraction(1)}
        if token.kind == "(":
            self.take("(")
            value = self.expression()
            if self.peek().kind != ")":
                raise MathInputError("unbalanced_parentheses", "پرانتز بسته وجود ندارد.")
            self.take(")")
            return value
        if token.kind == "EOF":
            raise MathInputError("missing_operand", "عملوند مورد انتظار است.")
        raise MathInputError("malformed_syntax", "عبارت از این نقطه قابل‌خواندن نیست.")

    @classmethod
    def _add(cls, left: Poly, right: Poly) -> Poly:
        result = dict(left)
        for degree, coefficient in right.items():
            result[degree] = result.get(degree, Fraction(0)) + coefficient
        return cls._clean(result)

    @classmethod
    def _scale(cls, poly: Poly, factor: Fraction) -> Poly:
        return cls._clean({degree: coefficient * factor for degree, coefficient in poly.items()})

    @classmethod
    def _multiply(cls, left: Poly, right: Poly) -> Poly:
        result: Poly = {}
        for left_degree, left_coefficient in left.items():
            for right_degree, right_coefficient in right.items():
                degree = left_degree + right_degree
                if degree > MAX_POLYNOMIAL_DEGREE:
                    raise MathInputError("polynomial_degree_limit", f"درجهٔ چندجمله‌ای از {MAX_POLYNOMIAL_DEGREE} بیشتر است.", "unsupported_scope")
                result[degree] = result.get(degree, Fraction(0)) + left_coefficient * right_coefficient
        return cls._clean(result)


def parse_polynomial(expression: str) -> tuple[Poly, str | None]:
    return _PolynomialParser(expression).parse()


def polynomial_text(poly: Poly, variable: str = "x") -> str:
    terms: list[str] = []
    for degree in sorted(poly, reverse=True):
        coefficient = poly[degree]
        magnitude = abs(coefficient)
        if degree == 0:
            body = fraction_text(magnitude)
        else:
            variable_part = variable if degree == 1 else f"{variable}^{degree}"
            if magnitude == 1:
                body = variable_part
            else:
                body = f"{fraction_text(magnitude)}*{variable_part}"
        if not terms:
            terms.append(("-" if coefficient < 0 else "") + body)
        else:
            terms.append((" - " if coefficient < 0 else " + ") + body)
    return "".join(terms) if terms else "0"


def _degree(poly: Poly) -> int:
    return max(poly, default=-1)


def _poly_add(left: Poly, right: Poly) -> Poly:
    result = dict(left)
    for degree, value in right.items():
        result[degree] = result.get(degree, Fraction(0)) + value
    return {degree: value for degree, value in result.items() if value}


def _poly_derivative(poly: Poly, order: int = 1) -> Poly:
    result = dict(poly)
    for _ in range(order):
        result = {degree - 1: coefficient * degree for degree, coefficient in result.items() if degree > 0}
    return result


def _poly_integral(poly: Poly) -> Poly:
    result = {degree + 1: coefficient / (degree + 1) for degree, coefficient in poly.items()}
    result[0] = Fraction(0)
    return {degree: value for degree, value in result.items() if value}


def _poly_eval(poly: Poly, value: Fraction) -> Fraction:
    # Sparse-degree exact evaluation: do not treat absent powers as dense Horner slots.
    return sum((coefficient * (value ** degree) for degree, coefficient in poly.items()), Fraction(0))


def _poly_sqrt_roots(poly: Poly) -> dict[str, Any]:
    degree = _degree(poly)
    if degree > 2:
        raise MathInputError("equation_degree_unsupported", "حل دقیق این موتور فعلاً برای معادله‌های تا درجهٔ دو تعریف شده است.", "unsupported_scope")
    if degree <= 0:
        constant = poly.get(0, Fraction(0))
        if constant == 0:
            return {"solution_type": "all_real", "roots": [], "exact": "R"}
        return {"solution_type": "no_solution", "roots": [], "exact": "∅"}
    if degree == 1:
        root = -poly.get(0, Fraction(0)) / poly[1]
        return {"solution_type": "one_real", "roots": [fraction_text(root)], "exact": f"x={fraction_text(root)}"}
    a, b, c = poly[2], poly.get(1, Fraction(0)), poly.get(0, Fraction(0))
    discriminant = b * b - 4 * a * c
    denominator = 2 * a
    if discriminant == 0:
        root = -b / denominator
        return {"solution_type": "one_real_repeated", "roots": [fraction_text(root)],
                "exact": f"x={fraction_text(root)}", "discriminant": fraction_text(discriminant)}
    if discriminant < 0:
        magnitude = -discriminant
        exact_sqrt = _sqrt_fraction(magnitude)
        radical = fraction_text(exact_sqrt) if exact_sqrt is not None else f"√({fraction_text(magnitude)})"
        real_part = fraction_text(-b / denominator)
        imag_part = fraction_text((exact_sqrt if exact_sqrt is not None else Fraction(1)) / abs(denominator))
        if exact_sqrt is None:
            imag_part = f"√({fraction_text(magnitude)})/{fraction_text(abs(denominator))}"
        elif exact_sqrt == 1:
            imag_part = fraction_text(Fraction(1, 1) / abs(denominator))
        else:
            imag_part = fraction_text(exact_sqrt / abs(denominator))
        return {
            "solution_type": "two_complex",
            "roots": [f"{real_part} - {imag_part}i", f"{real_part} + {imag_part}i"],
            "exact": f"x={real_part} ± {imag_part}i",
            "discriminant": fraction_text(discriminant),
        }
    exact_sqrt = _sqrt_fraction(discriminant)
    if exact_sqrt is not None:
        roots = sorted({(-b - exact_sqrt) / denominator, (-b + exact_sqrt) / denominator})
        return {
            "solution_type": "two_real_rational",
            "roots": [fraction_text(root) for root in roots],
            "exact": "x ∈ {" + ", ".join(fraction_text(root) for root in roots) + "}",
            "discriminant": fraction_text(discriminant),
        }
    with localcontext() as ctx:
        ctx.prec = 50
        sqrt_d = (Decimal(discriminant.numerator) / Decimal(discriminant.denominator)).sqrt()
        dec_b = Decimal(b.numerator) / Decimal(b.denominator)
        dec_den = Decimal(denominator.numerator) / Decimal(denominator.denominator)
        approx_roots = sorted(((-dec_b - sqrt_d) / dec_den, (-dec_b + sqrt_d) / dec_den))
    root_minus = f"({fraction_text(-b)} - √({fraction_text(discriminant)}))/{fraction_text(denominator)}"
    root_plus = f"({fraction_text(-b)} + √({fraction_text(discriminant)}))/{fraction_text(denominator)}"
    exact = "x ∈ {" + root_minus + ", " + root_plus + "}"
    return {
        "solution_type": "two_real_irrational",
        "roots": [root_minus, root_plus],
        "approximate_roots": [decimal_text(v, 12) for v in approx_roots],
        "exact": exact,
        "discriminant": fraction_text(discriminant),
        "approximation_note": "مقادیر اعشاری تقریبی‌اند؛ عبارت رادیکالی مقدار دقیق است.",
    }


# ------------------------------- utilities -------------------------------

def _keys(data: dict[str, Any], required: set[str], optional: set[str] = frozenset()) -> None:
    if not isinstance(data, dict):
        raise MathInputError("invalid_payload", "دادهٔ درخواست باید شیء JSON باشد.")
    missing = required - data.keys()
    unknown = data.keys() - required - optional
    if missing:
        raise MathInputError("missing_fields", "برخی فیلدهای لازم ارسال نشده‌اند: " + ", ".join(sorted(missing)))
    if unknown:
        raise MathInputError("unknown_fields", "فیلدهای ناشناخته در درخواست وجود دارد.")


def _fraction_result(value: Fraction, *, steps: list[str] | None = None) -> dict[str, Any]:
    return {
        "exact": fraction_text(value),
        "decimal_approximation": fraction_decimal(value),
        "steps": steps or [],
    }


def _pi_result(coefficient: Fraction) -> dict[str, Any]:
    exact = "0" if coefficient == 0 else ("π" if coefficient == 1 else "-π" if coefficient == -1 else f"{fraction_text(coefficient)}π")
    with localcontext() as ctx:
        ctx.prec = 50
        approximate = (Decimal(coefficient.numerator) / Decimal(coefficient.denominator)) * PI
    return {"exact": exact, "decimal_approximation": decimal_text(approximate), "constant": "pi"}


def _positive(data: dict[str, Any], name: str) -> Fraction:
    value = as_fraction(data[name], name)
    if value <= 0:
        raise MathInputError("non_positive_dimension", f"{name} باید مثبت باشد.")
    return value


def _integer(value: Any, field: str, minimum: int | None = None, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise MathInputError("invalid_integer", f"{field} باید عدد صحیح باشد.")
    text = str(value).strip()
    if not re.fullmatch(r"[+-]?\d+", text):
        raise MathInputError("invalid_integer", f"{field} باید عدد صحیح باشد.")
    if len(text.lstrip("+-")) > 160:
        raise MathInputError("integer_too_large", f"{field} بیش از حد بزرگ است.")
    number = int(text)
    if abs(number).bit_length() > 512:
        raise MathInputError("integer_too_large", f"{field} بیش از حد بزرگ است.")
    if minimum is not None and number < minimum:
        raise MathInputError("integer_out_of_range", f"{field} کمتر از حد مجاز است.")
    if maximum is not None and number > maximum:
        raise MathInputError("integer_out_of_range", f"{field} بیشتر از حد مجاز است.")
    return number


def _list_fractions(value: Any, field: str, *, minimum: int = 1, maximum: int = MAX_LIST_ITEMS) -> list[Fraction]:
    if not isinstance(value, list) or not (minimum <= len(value) <= maximum):
        raise MathInputError("invalid_list", f"{field} باید فهرستی با {minimum} تا {maximum} عضو باشد.")
    return [as_fraction(item, f"{field}[{index}]") for index, item in enumerate(value)]


def _probability_fraction(value: Any, field: str) -> Fraction:
    probability = as_fraction(value, field)
    if not 0 <= probability <= 1:
        raise MathInputError("probability_out_of_range", f"{field} باید بین صفر و یک باشد.")
    return probability


# ------------------------------- operations -------------------------------

def _arithmetic_evaluate(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"expression"})
    poly, variable = parse_polynomial(data["expression"])
    if variable is not None:
        raise MathInputError("variable_in_arithmetic", "برای محاسبهٔ عددی، عبارت نباید متغیر داشته باشد.", "unsupported_scope")
    result = poly.get(0, Fraction(0))
    return _fraction_result(result, steps=["عبارت با دستور زبان محدود تجزیه شد.", "عملیات با کسرهای دقیق محاسبه شد."])


def _arithmetic_sqrt(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"value"})
    value = as_fraction(data["value"], "value")
    if value < 0:
        raise MathInputError("negative_real_square_root", "ریشهٔ دوم حقیقیِ عدد منفی در این عملیات تعریف نشده است.", "unsupported_scope")
    exact_root = _sqrt_fraction(value)
    if exact_root is not None:
        return _fraction_result(exact_root, steps=["صورت و مخرج کسر بررسی شدند.", "هر دو ریشهٔ دوم کامل‌اند؛ جواب دقیق گویاست."])
    return {
        "exact": f"√({fraction_text(value)})",
        "decimal_approximation": _sqrt_decimal(value),
        "steps": ["عدد نامنفی بررسی شد.", "رادیکال به‌عنوان جواب دقیق نگه داشته شد.", "تقریب اعشاری جداگانه محاسبه شد."],
        "approximation_note": "تقریب اعشاری مقدار تقریبی است؛ رادیکال مقدار دقیق است.",
    }


def _fraction_simplify(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"numerator", "denominator"})
    numerator = _integer(data["numerator"], "numerator")
    denominator = _integer(data["denominator"], "denominator")
    if denominator == 0:
        raise MathInputError("division_by_zero", "مخرج کسر نمی‌تواند صفر باشد.")
    value = Fraction(numerator, denominator)
    divisor = gcd(abs(numerator), abs(denominator)) or 1
    return {
        "exact": fraction_text(value),
        "numerator": value.numerator,
        "denominator": value.denominator,
        "gcd": divisor,
        "steps": ["ب.م.م قدرمطلق صورت و مخرج محاسبه شد.", "صورت و مخرج بر ب.م.م تقسیم شدند؛ علامت به صورت منتقل شد."],
    }


def _percentage_of(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"percent", "value"})
    percent = as_fraction(data["percent"], "percent")
    value = as_fraction(data["value"], "value")
    result = percent * value / 100
    return _fraction_result(result, steps=[f"{fraction_text(percent)} درصد یعنی {fraction_text(percent / 100)}.", "درصد در مقدار اصلی ضرب شد."])


def _percentage_change(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"old", "new"})
    old = as_fraction(data["old"], "old")
    new = as_fraction(data["new"], "new")
    if old == 0:
        raise MathInputError("zero_baseline", "درصد تغییر نسبت به مقدار اولیهٔ صفر تعریف نمی‌شود.")
    change = (new - old) / abs(old) * 100
    direction = "increase" if new > old else "decrease" if new < old else "unchanged"
    return {"exact_percent": fraction_text(change), "decimal_percent": fraction_decimal(change), "direction": direction,
            "steps": ["تغییر = مقدار جدید − مقدار اولیه.", "درصد تغییر = تغییر تقسیم بر قدرمطلق مقدار اولیه، ضرب‌در ۱۰۰."]}


def _ratio_simplify(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"values"})
    values = _list_fractions(data["values"], "values", minimum=2, maximum=20)
    if any(v < 0 for v in values):
        raise MathInputError("negative_ratio", "نسبت این نسخه فقط برای مقدارهای نامنفی تعریف شده است.")
    if all(v == 0 for v in values):
        raise MathInputError("zero_ratio", "همهٔ اجزای نسبت نمی‌توانند صفر باشند.")
    denominator_lcm = 1
    for value in values:
        denominator_lcm = lcm(denominator_lcm, value.denominator)
    integers = [value.numerator * (denominator_lcm // value.denominator) for value in values]
    common = 0
    for value in integers:
        common = gcd(common, value)
    common = common or 1
    simplified = [value // common for value in integers]
    return {"exact": ":".join(map(str, simplified)), "parts": simplified,
            "steps": ["مخرج مشترک کسرها ساخته شد.", "ب.م.م اجزای صحیح به دست آمد.", "همهٔ اجزا بر ب.م.م تقسیم شدند."]}


def _ratio_split(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"values", "total"})
    values = _list_fractions(data["values"], "values", minimum=2, maximum=20)
    total = as_fraction(data["total"], "total")
    if total < 0 or any(v < 0 for v in values) or sum(values, Fraction(0)) == 0:
        raise MathInputError("invalid_ratio", "کل و اجزای نسبت باید نامنفی باشند و مجموع اجزا صفر نباشد.")
    weight = sum(values, Fraction(0))
    shares = [total * value / weight for value in values]
    return {"exact_shares": [fraction_text(value) for value in shares],
            "decimal_shares": [fraction_decimal(value) for value in shares],
            "sum_check": fraction_text(sum(shares, Fraction(0))),
            "steps": ["مجموع وزن‌های نسبت محاسبه شد.", "کل در هر وزن تقسیم بر مجموع وزن‌ها ضرب شد."]}


def _number_theory(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation in {"number_theory.gcd", "number_theory.lcm"}:
        _keys(data, {"values"})
        values = [_integer(v, f"values[{i}]") for i, v in enumerate(data["values"])] if isinstance(data["values"], list) else []
        if not 2 <= len(values) <= 100:
            raise MathInputError("invalid_list", "برای ب.م.م و ک.م.م، ۲ تا ۱۰۰ عدد صحیح لازم است.")
        result = values[0]
        for value in values[1:]:
            result = gcd(result, value) if operation.endswith("gcd") else lcm(result, value)
        return {"exact": str(abs(result)), "steps": ["عملیات ب.م.م/ک.م.م به‌صورت تکراری روی همهٔ اعداد اجرا شد."]}
    if operation == "number_theory.is_prime":
        _keys(data, {"value"})
        value = _integer(data["value"], "value", minimum=0, maximum=10**12)
        if value < 2:
            prime = False
        elif value in {2, 3}:
            prime = True
        elif value % 2 == 0 or value % 3 == 0:
            prime = False
        else:
            prime = True
            divisor = 5
            while divisor * divisor <= value:
                if value % divisor == 0 or value % (divisor + 2) == 0:
                    prime = False
                    break
                divisor += 6
        return {"is_prime": prime, "exact": "اول" if prime else "مرکب یا کمتر از ۲", "steps": ["مقسوم‌علیه‌ها تا ریشهٔ دوم عدد بررسی شدند."]}
    if operation == "number_theory.factorize":
        _keys(data, {"value"})
        value = _integer(data["value"], "value", minimum=1, maximum=10**10)
        remaining = value
        factors: list[dict[str, int]] = []
        power = 0
        while remaining % 2 == 0:
            remaining //= 2
            power += 1
        if power:
            factors.append({"prime": 2, "exponent": power})
        divisor = 3
        while divisor * divisor <= remaining:
            power = 0
            while remaining % divisor == 0:
                remaining //= divisor
                power += 1
            if power:
                factors.append({"prime": divisor, "exponent": power})
            divisor += 2
        if remaining > 1:
            factors.append({"prime": remaining, "exponent": 1})
        return {"factors": factors, "exact": " × ".join(str(f["prime"]) + (f"^{f['exponent']}" if f["exponent"] > 1 else "") for f in factors) or "1",
                "steps": ["تقسیم آزمایشی تا ریشهٔ دومِ باقیمانده انجام شد."]}
    if operation in {"combinatorics.factorial", "combinatorics.permutation", "combinatorics.combination"}:
        required = {"n"} if operation.endswith("factorial") else {"n", "r"}
        _keys(data, required)
        n = _integer(data["n"], "n", minimum=0, maximum=1000)
        if operation.endswith("factorial"):
            result = factorial(n)
            explanation = f"{n}! محاسبه شد."
        else:
            r = _integer(data["r"], "r", minimum=0, maximum=n)
            result = factorial(n) // factorial(n-r) if operation.endswith("permutation") else comb(n, r)
            explanation = "از فرمول جایگشت/ترکیب با شرط ۰ ≤ r ≤ n استفاده شد."
        return {"exact": str(result), "steps": [explanation]}
    raise MathInputError("unsupported_operation", "عملیات نظریهٔ اعداد پشتیبانی نمی‌شود.", "unsupported_scope")


def _statistics(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"values"})
    values = _list_fractions(data["values"], "values", minimum=1, maximum=MAX_LIST_ITEMS)
    ordered = sorted(values)
    count = len(values)
    mean = sum(values, Fraction(0)) / count
    if count % 2:
        median = ordered[count // 2]
    else:
        median = (ordered[count // 2 - 1] + ordered[count // 2]) / 2
    frequencies: dict[Fraction, int] = {}
    for value in values:
        frequencies[value] = frequencies.get(value, 0) + 1
    highest_frequency = max(frequencies.values())
    modes = sorted(value for value, frequency in frequencies.items() if frequency == highest_frequency) if highest_frequency > 1 else []
    squared_sum = sum(((value - mean) ** 2 for value in values), Fraction(0))
    population_variance = squared_sum / count
    sample_variance = squared_sum / (count - 1) if count > 1 else None
    population_sqrt = _sqrt_fraction(population_variance)
    sample_sqrt = _sqrt_fraction(sample_variance) if sample_variance is not None else None
    return {
        "count": count,
        "sorted_values": [fraction_text(v) for v in ordered],
        "mean": fraction_text(mean),
        "median": fraction_text(median),
        "modes": [fraction_text(v) for v in modes],
        "mode_frequency": highest_frequency if modes else 0,
        "minimum": fraction_text(ordered[0]),
        "maximum": fraction_text(ordered[-1]),
        "range": fraction_text(ordered[-1] - ordered[0]),
        "population_variance": fraction_text(population_variance),
        "sample_variance": fraction_text(sample_variance) if sample_variance is not None else None,
        "population_standard_deviation": fraction_text(population_sqrt) if population_sqrt is not None else f"√({fraction_text(population_variance)})",
        "sample_standard_deviation": (fraction_text(sample_sqrt) if sample_sqrt is not None else f"√({fraction_text(sample_variance)})") if sample_variance is not None else None,
        "steps": ["داده‌ها مرتب شدند.", "میانگین، میانه، نما و دامنه محاسبه شدند.", "واریانس جامعه و در صورت امکان نمونه از مجموع مربع انحراف‌ها به دست آمد."],
    }


def _probability(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation == "probability.classical":
        _keys(data, {"favorable", "total"})
        favorable = _integer(data["favorable"], "favorable", minimum=0)
        total = _integer(data["total"], "total", minimum=1)
        if favorable > total:
            raise MathInputError("invalid_event_counts", "تعداد حالت‌های مطلوب نمی‌تواند از کل حالت‌ها بیشتر باشد.")
        probability = Fraction(favorable, total)
        return {"exact": fraction_text(probability), "percent": fraction_text(probability * 100),
                "decimal_approximation": fraction_decimal(probability), "steps": ["احتمال کلاسیک = تعداد حالت‌های مطلوب / تعداد کل حالت‌های هم‌شانس."]}
    if operation == "probability.complement":
        _keys(data, {"p"})
        probability = _probability_fraction(data["p"], "p")
        result = 1 - probability
        return {"exact": fraction_text(result), "steps": ["احتمال متمم = ۱ − احتمال رویداد."]}
    if operation == "probability.union":
        _keys(data, {"p_a", "p_b", "p_intersection"})
        p_a = _probability_fraction(data["p_a"], "p_a")
        p_b = _probability_fraction(data["p_b"], "p_b")
        p_intersection = _probability_fraction(data["p_intersection"], "p_intersection")
        if p_intersection > min(p_a, p_b) or p_a + p_b - p_intersection > 1:
            raise MathInputError("inconsistent_probabilities", "احتمال اشتراک یا اجتماع با اصول احتمال سازگار نیست.")
        result = p_a + p_b - p_intersection
        return {"exact": fraction_text(result), "steps": ["P(A∪B)=P(A)+P(B)−P(A∩B)."]}
    if operation == "probability.independent_product":
        _keys(data, {"p_a", "p_b", "independent"})
        if data["independent"] is not True:
            raise MathInputError("independence_not_asserted", "قاعدهٔ ضرب فقط با تصریح استقلال رویدادها اعمال می‌شود.", "unsupported_scope")
        result = _probability_fraction(data["p_a"], "p_a") * _probability_fraction(data["p_b"], "p_b")
        return {"exact": fraction_text(result), "steps": ["به‌دلیل استقلال تصریح‌شده، P(A∩B)=P(A)×P(B)."]}
    if operation == "probability.conditional":
        _keys(data, {"p_intersection", "p_b"})
        numerator = _probability_fraction(data["p_intersection"], "p_intersection")
        denominator = _probability_fraction(data["p_b"], "p_b")
        if denominator == 0 or numerator > denominator:
            raise MathInputError("invalid_conditional_probability", "احتمال شرطی با مقادیر ورودی سازگار نیست.")
        return {"exact": fraction_text(numerator / denominator), "steps": ["P(A|B)=P(A∩B)/P(B)، به شرط P(B)>0."]}
    raise MathInputError("unsupported_operation", "عملیات احتمال پشتیبانی نمی‌شود.", "unsupported_scope")


def _geometry(data: dict[str, Any], operation: str) -> dict[str, Any]:
    _keys(data, {"shape", "dimensions"})
    shape = data["shape"]
    dims = data["dimensions"]
    if not isinstance(shape, str) or not isinstance(dims, dict):
        raise MathInputError("invalid_geometry_payload", "شکل و ابعاد هندسی معتبر نیستند.")
    if operation in {"geometry.area", "geometry.perimeter"}:
        if shape == "square":
            _keys(dims, {"side"})
            side = _positive(dims, "side")
            value = side * side if operation.endswith("area") else 4 * side
            return _fraction_result(value, steps=["مساحت مربع = ضلع²." if operation.endswith("area") else "محیط مربع = ۴ × ضلع."])
        if shape == "rectangle":
            _keys(dims, {"length", "width"})
            length, width = _positive(dims, "length"), _positive(dims, "width")
            value = length * width if operation.endswith("area") else 2 * (length + width)
            return _fraction_result(value, steps=["مساحت مستطیل = طول × عرض." if operation.endswith("area") else "محیط مستطیل = ۲ × (طول + عرض)."])
        if shape == "circle":
            _keys(dims, {"radius"})
            radius = _positive(dims, "radius")
            return _pi_result(radius * radius if operation.endswith("area") else 2 * radius)
        if shape == "triangle":
            if operation.endswith("area"):
                if set(dims) == {"base", "height"}:
                    base, height = _positive(dims, "base"), _positive(dims, "height")
                    return _fraction_result(base * height / 2, steps=["مساحت مثلث = قاعده × ارتفاع عمود × ۱/۲."])
                _keys(dims, {"a", "b", "c"})
                a, b, c = (_positive(dims, name) for name in ("a", "b", "c"))
                if a + b <= c or a + c <= b or b + c <= a:
                    raise MathInputError("invalid_triangle", "سه ضلع نامعتبرند و نامساوی مثلث برقرار نیست.")
                semi = (a + b + c) / 2
                radicand = semi * (semi - a) * (semi - b) * (semi - c)
                exact_root = _sqrt_fraction(radicand)
                if exact_root is not None:
                    return _fraction_result(exact_root, steps=["نیم‌محیط محاسبه شد.", "فرمول هرون برای مساحت به کار رفت."])
                return {"exact": f"√({fraction_text(radicand)})", "decimal_approximation": _sqrt_decimal(radicand),
                        "steps": ["نیم‌محیط محاسبه شد.", "فرمول هرون برای مساحت به کار رفت."], "approximation_note": "تقریب اعشاری است؛ رادیکال مقدار دقیق است."}
            _keys(dims, {"a", "b", "c"})
            a, b, c = (_positive(dims, name) for name in ("a", "b", "c"))
            if a + b <= c or a + c <= b or b + c <= a:
                raise MathInputError("invalid_triangle", "سه ضلع نامعتبرند و نامساوی مثلث برقرار نیست.")
            return _fraction_result(a + b + c, steps=["محیط مثلث = مجموع سه ضلع."])
        if shape == "trapezoid" and operation.endswith("area"):
            _keys(dims, {"base1", "base2", "height"})
            b1, b2, height = (_positive(dims, name) for name in ("base1", "base2", "height"))
            return _fraction_result((b1 + b2) * height / 2, steps=["مساحت ذوزنقه = (مجموع دو قاعده × ارتفاع) ÷ ۲."])
        if shape == "parallelogram" and operation.endswith("area"):
            _keys(dims, {"base", "height"})
            base, height = _positive(dims, "base"), _positive(dims, "height")
            return _fraction_result(base * height, steps=["مساحت متوازی‌الأضلاع = قاعده × ارتفاع عمود."])
        if shape == "rhombus" and operation.endswith("area"):
            _keys(dims, {"diagonal1", "diagonal2"})
            d1, d2 = _positive(dims, "diagonal1"), _positive(dims, "diagonal2")
            return _fraction_result(d1 * d2 / 2, steps=["مساحت لوزی = حاصل‌ضرب قطرها ÷ ۲."])
        raise MathInputError("unsupported_shape_operation", "این شکل/عملیات هندسی در نسخهٔ فعلی پشتیبانی نمی‌شود.", "unsupported_scope")

    if operation == "geometry.volume":
        if shape == "cube":
            _keys(dims, {"side"})
            side = _positive(dims, "side")
            return _fraction_result(side ** 3, steps=["حجم مکعب = ضلع³."])
        if shape == "cuboid":
            _keys(dims, {"length", "width", "height"})
            values = [_positive(dims, key) for key in ("length", "width", "height")]
            return _fraction_result(values[0] * values[1] * values[2], steps=["حجم مکعب‌مستطیل = طول × عرض × ارتفاع."])
        if shape == "cylinder":
            _keys(dims, {"radius", "height"})
            radius, height = _positive(dims, "radius"), _positive(dims, "height")
            return _pi_result(radius * radius * height)
        if shape == "sphere":
            _keys(dims, {"radius"})
            radius = _positive(dims, "radius")
            return _pi_result(Fraction(4, 3) * radius ** 3)
        if shape == "cone":
            _keys(dims, {"radius", "height"})
            radius, height = _positive(dims, "radius"), _positive(dims, "height")
            return _pi_result(Fraction(1, 3) * radius * radius * height)
        raise MathInputError("unsupported_shape_operation", "این حجم در نسخهٔ فعلی پشتیبانی نمی‌شود.", "unsupported_scope")

    if operation == "geometry.surface_area":
        if shape == "cube":
            _keys(dims, {"side"})
            side = _positive(dims, "side")
            return _fraction_result(6 * side * side, steps=["مساحت کل مکعب = ۶ × ضلع²."])
        if shape == "cuboid":
            _keys(dims, {"length", "width", "height"})
            length, width, height = (_positive(dims, key) for key in ("length", "width", "height"))
            return _fraction_result(2 * (length * width + length * height + width * height), steps=["مساحت کل = ۲(lw+lh+wh)."])
        if shape == "sphere":
            _keys(dims, {"radius"})
            radius = _positive(dims, "radius")
            return _pi_result(4 * radius * radius)
        if shape == "cylinder":
            _keys(dims, {"radius", "height"})
            radius, height = _positive(dims, "radius"), _positive(dims, "height")
            return _pi_result(2 * radius * (radius + height))
        raise MathInputError("unsupported_shape_operation", "مساحت کل این شکل در نسخهٔ فعلی پشتیبانی نمی‌شود.", "unsupported_scope")

    raise MathInputError("unsupported_operation", "عملیات هندسی پشتیبانی نمی‌شود.", "unsupported_scope")


def _algebra(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation == "algebra.polynomial.simplify":
        _keys(data, {"expression"})
        poly, variable = parse_polynomial(data["expression"])
        variable = variable or "x"
        return {"exact": polynomial_text(poly, variable), "degree": _degree(poly), "variable": variable,
                "coefficients": {str(k): fraction_text(v) for k, v in sorted(poly.items())},
                "steps": ["عبارت به چندجمله‌ای با ضرایب گویا تبدیل شد.", "جمله‌های هم‌درجه با هم جمع شدند."]}
    if operation == "algebra.polynomial.evaluate":
        _keys(data, {"expression", "at"})
        poly, variable = parse_polynomial(data["expression"])
        at = as_fraction(data["at"], "at")
        result = _poly_eval(poly, at)
        return _fraction_result(result, steps=[f"مقدار {variable or 'x'} برابر {fraction_text(at)} قرار داده شد.", "چندجمله‌ای با روش هورنر محاسبه شد."])
    if operation == "algebra.polynomial.solve":
        _keys(data, {"equation"})
        equation = data["equation"]
        if not isinstance(equation, str) or equation.count("=") != 1:
            raise MathInputError("invalid_equation", "معادله باید دقیقاً یک علامت مساوی داشته باشد.")
        left_text, right_text = equation.split("=", 1)
        left, left_variable = parse_polynomial(left_text)
        right, right_variable = parse_polynomial(right_text)
        variables = {name for name in (left_variable, right_variable) if name}
        if len(variables) > 1:
            raise MathInputError("multiple_variables", "معادله باید تک‌متغیره باشد.", "unsupported_scope")
        variable = next(iter(variables), "x")
        polynomial = _poly_add(left, _PolynomialParser._scale(right, Fraction(-1)))
        result = _poly_sqrt_roots(polynomial)
        return {**result, "variable": variable, "polynomial_form": polynomial_text(polynomial, variable),
                "steps": ["همهٔ جمله‌ها به یک طرف منتقل شدند.", "درجهٔ معادله و ضرایب دقیق تعیین شدند.", "مجموعهٔ جواب بر اساس درجه محاسبه شد."]}
    if operation == "algebra.polynomial.derivative":
        _keys(data, {"expression"}, {"order"})
        poly, variable = parse_polynomial(data["expression"])
        order = _integer(data.get("order", 1), "order", minimum=1, maximum=MAX_POLYNOMIAL_DEGREE)
        result = _poly_derivative(poly, order)
        return {"exact": polynomial_text(result, variable or "x"), "degree": _degree(result), "order": order,
                "steps": ["هر جمله با قاعدهٔ توان مشتق‌گیری شد.", f"مشتق مرتبهٔ {order} محاسبه شد."]}
    if operation in {"calculus.polynomial.integral", "calculus.polynomial.definite_integral"}:
        required = {"expression", "lower", "upper"} if operation.endswith("definite_integral") else {"expression"}
        _keys(data, required)
        poly, variable = parse_polynomial(data["expression"])
        antiderivative = _poly_integral(poly)
        variable = variable or "x"
        if operation.endswith("definite_integral"):
            lower, upper = as_fraction(data["lower"], "lower"), as_fraction(data["upper"], "upper")
            result = _poly_eval(antiderivative, upper) - _poly_eval(antiderivative, lower)
            return _fraction_result(result, steps=["تابع اولیهٔ چندجمله‌ای محاسبه شد.", "F(upper)−F(lower) به‌صورت دقیق محاسبه شد."])
        return {"exact": polynomial_text(antiderivative, variable) + " + C", "degree": _degree(antiderivative),
                "steps": ["هر جمله با قاعدهٔ توان انتگرال گرفته شد.", "ثابت انتگرال C افزوده شد."],
                "constant_of_integration": True}
    raise MathInputError("unsupported_operation", "عملیات جبر/حسابان پشتیبانی نمی‌شود.", "unsupported_scope")


def _matrix(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation == "linear_algebra.determinant":
        _keys(data, {"matrix"})
        matrix = data["matrix"]
        if not isinstance(matrix, list) or not 1 <= len(matrix) <= MAX_MATRIX_DIMENSION:
            raise MathInputError("invalid_matrix", f"ماتریس باید مربعی و حداکثر {MAX_MATRIX_DIMENSION}×{MAX_MATRIX_DIMENSION} باشد.")
        n = len(matrix)
        if any(not isinstance(row, list) or len(row) != n for row in matrix):
            raise MathInputError("non_square_matrix", "برای دترمینان، ماتریس باید مربعی باشد.")
        a = [[as_fraction(value, f"matrix[{i}][{j}]") for j, value in enumerate(row)] for i, row in enumerate(matrix)]
        det = Fraction(1)
        sign = 1
        for column in range(n):
            pivot = next((row for row in range(column, n) if a[row][column] != 0), None)
            if pivot is None:
                return {"exact": "0", "steps": ["در ستون جاری محور غیرصفر پیدا نشد؛ دترمینان صفر است."]}
            if pivot != column:
                a[column], a[pivot] = a[pivot], a[column]
                sign *= -1
            pivot_value = a[column][column]
            det *= pivot_value
            for row in range(column + 1, n):
                factor = a[row][column] / pivot_value
                for col in range(column + 1, n):
                    a[row][col] -= factor * a[column][col]
                a[row][column] = Fraction(0)
        det *= sign
        return {"exact": fraction_text(det), "steps": ["حذف گاوسی با محاسبات کسری دقیق اجرا شد.", "حاصل‌ضرب محورهای قطری در علامت جابه‌جایی سطرها ضرب شد."]}
    if operation == "linear_algebra.solve_system":
        _keys(data, {"matrix", "vector"})
        matrix, vector = data["matrix"], data["vector"]
        if not isinstance(matrix, list) or not isinstance(vector, list) or not 1 <= len(matrix) <= MAX_MATRIX_DIMENSION:
            raise MathInputError("invalid_system", f"دستگاه باید ۱ تا {MAX_MATRIX_DIMENSION} معادله داشته باشد.")
        rows = len(matrix)
        if len(vector) != rows or not all(isinstance(row, list) for row in matrix):
            raise MathInputError("invalid_system", "تعداد اعضای بردار ثابت باید با تعداد سطرهای ماتریس برابر باشد.")
        columns = len(matrix[0]) if matrix else 0
        if not 1 <= columns <= MAX_MATRIX_DIMENSION or any(len(row) != columns for row in matrix):
            raise MathInputError("invalid_system", f"تعداد مجهول‌ها باید ۱ تا {MAX_MATRIX_DIMENSION} و همهٔ سطرها هم‌اندازه باشند.")
        augmented = [[as_fraction(v, "matrix entry") for v in row] + [as_fraction(vector[i], "vector entry")] for i, row in enumerate(matrix)]
        pivot_columns: list[int] = []
        pivot_row = 0
        for column in range(columns):
            pivot = next((row for row in range(pivot_row, rows) if augmented[row][column] != 0), None)
            if pivot is None:
                continue
            augmented[pivot_row], augmented[pivot] = augmented[pivot], augmented[pivot_row]
            divisor = augmented[pivot_row][column]
            augmented[pivot_row] = [value / divisor for value in augmented[pivot_row]]
            for row in range(rows):
                if row == pivot_row:
                    continue
                factor = augmented[row][column]
                if factor:
                    augmented[row] = [augmented[row][j] - factor * augmented[pivot_row][j] for j in range(columns + 1)]
            pivot_columns.append(column)
            pivot_row += 1
            if pivot_row == rows:
                break
        for row in augmented:
            if all(row[col] == 0 for col in range(columns)) and row[columns] != 0:
                return {"solution_type": "no_solution", "exact": "∅", "rank": len(pivot_columns),
                        "steps": ["حذف گاوسی-ژردن انجام شد.", "سطر ناسازگار ۰ = مقدار غیرصفر به دست آمد."]}
        if len(pivot_columns) < columns:
            free_columns = [column for column in range(columns) if column not in pivot_columns]
            return {"solution_type": "infinitely_many", "rank": len(pivot_columns), "free_variables": [f"x{c+1}" for c in free_columns],
                    "reduced_matrix": [[fraction_text(v) for v in row] for row in augmented],
                    "steps": ["حذف گاوسی-ژردن انجام شد.", "رتبه از تعداد مجهول‌ها کمتر است؛ دستگاه بی‌نهایت جواب دارد."]}
        solution = [Fraction(0) for _ in range(columns)]
        for row, column in enumerate(pivot_columns):
            solution[column] = augmented[row][columns]
        return {"solution_type": "unique", "solution": [fraction_text(v) for v in solution],
                "rank": len(pivot_columns), "reduced_matrix": [[fraction_text(v) for v in row] for row in augmented],
                "steps": ["حذف گاوسی-ژردن با محورگیری سطری انجام شد.", "مقادیر مجهول‌ها از ماتریس کاهش‌یافته استخراج شدند."]}
    raise MathInputError("unsupported_operation", "عملیات جبر خطی پشتیبانی نمی‌شود.", "unsupported_scope")


TRIG_VALUES = {
    0: {"sin": "0", "cos": "1", "tan": "0"},
    30: {"sin": "1/2", "cos": "√3/2", "tan": "√3/3"},
    45: {"sin": "√2/2", "cos": "√2/2", "tan": "1"},
    60: {"sin": "√3/2", "cos": "1/2", "tan": "√3"},
    90: {"sin": "1", "cos": "0", "tan": None},
}


def _trigonometry(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"function", "angle_degrees"})
    function = data["function"]
    if function not in {"sin", "cos", "tan"}:
        raise MathInputError("unsupported_trig_function", "فعلاً فقط sin، cos و tan پشتیبانی می‌شوند.", "unsupported_scope")
    angle = _integer(data["angle_degrees"], "angle_degrees", minimum=-360, maximum=360) % 360
    if function == "tan" and angle in {90, 270}:
        raise MathInputError("undefined_trigonometric_value", "تانژانت این زاویه تعریف نشده است.")
    if 0 <= angle <= 90:
        reference = angle
    elif 90 < angle <= 180:
        reference = 180 - angle
    elif 180 < angle <= 270:
        reference = angle - 180
    else:
        reference = 360 - angle
    if reference not in TRIG_VALUES:
        raise MathInputError("unsupported_trig_angle", "این نسخه فقط زاویه‌های مرجع ۰، ۳۰، ۴۵، ۶۰ و ۹۰ درجه را پشتیبانی می‌کند.", "unsupported_scope")
    if function == "sin":
        sign = 1 if 0 <= angle <= 180 else -1
    elif function == "cos":
        sign = 1 if angle <= 90 or angle >= 270 else -1
    else:
        sign = 1 if angle < 90 or 180 < angle < 270 else -1
    exact = TRIG_VALUES[reference][function]
    if exact is None:
        raise MathInputError("undefined_trigonometric_value", "این مقدار مثلثاتی تعریف نشده است.")
    if sign < 0 and exact != "0":
        exact = "-" + exact
    return {
        "exact": exact,
        "angle_degrees": angle,
        "reference_angle_degrees": reference,
        "function": function,
        "steps": ["زاویه به بازهٔ ۰ تا ۳۶۰ درجه تبدیل شد.", "زاویهٔ مرجع و علامت تابع در ربع تعیین شد.", "مقدار ویژه از جدول زاویه‌های معروف خوانده شد."],
    }


def _real_quadratic_roots(poly: Poly) -> list[tuple[Fraction | None, str, Decimal]]:
    """Return real roots sorted ascending as (rational value or None, exact text, decimal)."""
    a, b, c = poly[2], poly.get(1, Fraction(0)), poly.get(0, Fraction(0))
    discriminant = b * b - 4 * a * c
    if discriminant <= 0:
        return []
    exact_sqrt = _sqrt_fraction(discriminant)
    denominator = 2 * a
    if exact_sqrt is not None:
        roots = sorted({(-b - exact_sqrt) / denominator, (-b + exact_sqrt) / denominator})
        return [(root, fraction_text(root), Decimal(root.numerator) / Decimal(root.denominator)) for root in roots]
    with localcontext() as ctx:
        ctx.prec = 60
        sqrt_d = (Decimal(discriminant.numerator) / Decimal(discriminant.denominator)).sqrt()
        dec_b = Decimal(b.numerator) / Decimal(b.denominator)
        dec_den = Decimal(denominator.numerator) / Decimal(denominator.denominator)
        raw = [
            (None, f"({fraction_text(-b)} - √({fraction_text(discriminant)}))/{fraction_text(denominator)}", (-dec_b - sqrt_d) / dec_den),
            (None, f"({fraction_text(-b)} + √({fraction_text(discriminant)}))/{fraction_text(denominator)}", (-dec_b + sqrt_d) / dec_den),
        ]
        raw.sort(key=lambda item: item[2])
        return raw


def _ineq_relation(sign: int, relation: str) -> bool:
    return {
        "<": sign < 0,
        "<=": sign <= 0,
        ">": sign > 0,
        ">=": sign >= 0,
        "=": sign == 0,
        "!=": sign != 0,
    }[relation]


def _interval(lower=None, upper=None, lower_inclusive=False, upper_inclusive=False):
    return {
        "lower": lower,
        "upper": upper,
        "lower_inclusive": lower_inclusive,
        "upper_inclusive": upper_inclusive,
    }


def _interval_union_text(intervals: list[dict[str, Any]], points: list[str] | None = None) -> str:
    if not intervals and not points:
        return "∅"
    pieces = []
    for item in intervals:
        left = "[" if item["lower_inclusive"] else "("
        right = "]" if item["upper_inclusive"] else ")"
        lo = "−∞" if item["lower"] is None else item["lower"]
        hi = "+∞" if item["upper"] is None else item["upper"]
        pieces.append(f"{left}{lo}, {hi}{right}")
    if points:
        pieces.extend(points)
    return " ∪ ".join(pieces)


def _algebra_inequality(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"inequality"})
    source = data["inequality"]
    if not isinstance(source, str) or len(source) > MAX_TEXT_LENGTH:
        raise MathInputError("invalid_inequality", "نامعادله باید متن کوتاه باشد.")
    match = re.fullmatch(r"\s*(.*?)\s*(<=|>=|!=|=|<|>)\s*(.*?)\s*", source)
    if not match:
        raise MathInputError("invalid_inequality", "نامعادله باید دقیقاً یک رابطه از <، ≤، >، ≥، = یا ≠ داشته باشد.")
    left_text, relation, right_text = match.groups()
    if "≤" in source or "≥" in source or "≠" in source:
        raise MathInputError("unsupported_relation_glyph", "برای این نسخه از نمادهای ASCII <=، >= و != استفاده کنید.")
    left, left_variable = parse_polynomial(left_text)
    right, right_variable = parse_polynomial(right_text)
    variables = {name for name in (left_variable, right_variable) if name}
    if len(variables) > 1:
        raise MathInputError("multiple_variables", "نامعادله باید تک‌متغیره باشد.", "unsupported_scope")
    variable = next(iter(variables), "x")
    poly = _poly_add(left, _PolynomialParser._scale(right, Fraction(-1)))
    degree = _degree(poly)
    intervals: list[dict[str, Any]] = []
    points: list[str] = []

    if degree <= 0:
        sign = (poly.get(0, Fraction(0)) > 0) - (poly.get(0, Fraction(0)) < 0)
        if _ineq_relation(sign, relation):
            intervals = [_interval()]
        exact = "R" if intervals else "∅"
    elif degree == 1:
        coefficient = poly[1]
        root = -poly.get(0, Fraction(0)) / coefficient
        endpoint = fraction_text(root)
        if relation == "=":
            points = [endpoint]
        elif relation == "!=":
            intervals = [_interval(None, endpoint), _interval(endpoint, None)]
        else:
            sign_direction = (coefficient > 0) - (coefficient < 0)
            wants_positive = relation in {">", ">="}
            inclusive = relation in {"<=", ">="}
            lower_side = wants_positive == (sign_direction < 0)
            intervals = [_interval(None, endpoint, False, inclusive)] if lower_side else [_interval(endpoint, None, inclusive, False)]
        exact = _interval_union_text(intervals, points)
    elif degree == 2:
        a, b, c = poly[2], poly.get(1, Fraction(0)), poly.get(0, Fraction(0))
        discriminant = b * b - 4 * a * c
        a_sign = (a > 0) - (a < 0)
        if discriminant < 0:
            intervals = [_interval()] if _ineq_relation(a_sign, relation) else []
            exact = _interval_union_text(intervals)
        elif discriminant == 0:
            root = -b / (2 * a)
            endpoint = fraction_text(root)
            if relation == "=":
                points = [endpoint]
            elif relation == "!=":
                intervals = [_interval(None, endpoint), _interval(endpoint, None)]
            else:
                outside_sign = a_sign
                if relation == ">":
                    intervals = [_interval(None, endpoint), _interval(endpoint, None)] if outside_sign > 0 else []
                elif relation == ">=":
                    intervals = [_interval()] if outside_sign > 0 else [ _interval(endpoint, endpoint, True, True) ]
                elif relation == "<":
                    intervals = [_interval(None, endpoint), _interval(endpoint, None)] if outside_sign < 0 else []
                elif relation == "<=":
                    intervals = [_interval()] if outside_sign < 0 else [_interval(endpoint, endpoint, True, True)]
            exact = _interval_union_text(intervals, points)
        else:
            roots = _real_quadratic_roots(poly)
            r1, r2 = roots[0][1], roots[1][1]
            if relation == "=":
                points = [r1, r2]
            elif relation == "!=":
                # Exclude both roots, but retain the open interval between them.
                intervals = [_interval(None, r1), _interval(r1, r2), _interval(r2, None)]
            else:
                positive_outside = (relation in {">", ">="}) == (a_sign > 0)
                inclusive = relation in {"<=", ">="}
                if positive_outside:
                    intervals = [_interval(None, r1, False, inclusive), _interval(r2, None, inclusive, False)]
                else:
                    intervals = [_interval(r1, r2, inclusive, inclusive)]
            exact = _interval_union_text(intervals, points)
    else:
        raise MathInputError("inequality_degree_unsupported", "نامعادلهٔ چندجمله‌ای در این نسخه تا درجهٔ دو پشتیبانی می‌شود.", "unsupported_scope")

    return {
        "variable": variable,
        "polynomial_form": polynomial_text(poly, variable),
        "solution_set": exact,
        "intervals": intervals,
        "points": points,
        "steps": ["همهٔ جمله‌ها به یک طرف منتقل شدند.", "ریشه‌های حقیقی و علامت ضریب اصلی مشخص شدند.", "جدول علامت بازه‌ها برای تعیین مجموعهٔ جواب به کار رفت."],
    }


def _sequences(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation == "sequences.arithmetic":
        _keys(data, {"first", "difference", "n"})
        first = as_fraction(data["first"], "first")
        difference = as_fraction(data["difference"], "difference")
        n = _integer(data["n"], "n", minimum=1, maximum=1000000)
        term = first + (n - 1) * difference
        total = Fraction(n, 2) * (2 * first + (n - 1) * difference)
        return {"nth_term": fraction_text(term), "sum_first_n": fraction_text(total),
                "steps": ["جملهٔ nام = جملهٔ اول + (n−۱)×قدر نسبت حسابی.", "مجموع n جمله از فرمول دنبالهٔ حسابی محاسبه شد."]}
    if operation == "sequences.geometric":
        _keys(data, {"first", "ratio", "n"})
        first = as_fraction(data["first"], "first")
        ratio = as_fraction(data["ratio"], "ratio")
        n = _integer(data["n"], "n", minimum=1, maximum=500)
        term = _guard_fraction_size(first * (ratio ** (n - 1)), "جملهٔ nام")
        total = _guard_fraction_size(first * n if ratio == 1 else first * (ratio ** n - 1) / (ratio - 1), "مجموع")
        return {"nth_term": fraction_text(term), "sum_first_n": fraction_text(total),
                "steps": ["جملهٔ nام = جملهٔ اول × قدر نسبت به توان n−۱.", "مجموع با فرمول دنبالهٔ هندسی محاسبه شد."]}
    raise MathInputError("unsupported_sequence_operation", "عملیات دنباله پشتیبانی نمی‌شود.", "unsupported_scope")


def _coordinate_geometry(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation in {"coordinate_geometry.midpoint", "coordinate_geometry.distance", "coordinate_geometry.slope"}:
        _keys(data, {"point1", "point2"})
        p1, p2 = data["point1"], data["point2"]
        if not isinstance(p1, list) or not isinstance(p2, list) or len(p1) != 2 or len(p2) != 2:
            raise MathInputError("invalid_points", "هر نقطه باید دقیقاً دو مختصه داشته باشد.")
        x1, y1 = (as_fraction(v, "point1 coordinate") for v in p1)
        x2, y2 = (as_fraction(v, "point2 coordinate") for v in p2)
        if operation.endswith("midpoint"):
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            return {"exact": [fraction_text(mx), fraction_text(my)], "steps": ["مختصات نقطهٔ میانی از میانگین مختصات متناظر به دست آمد."]}
        if operation.endswith("slope"):
            if x1 == x2:
                return {"line_type": "vertical", "slope": None, "exact": f"x={fraction_text(x1)}", "steps": ["اختلاف مختصات x صفر است؛ خط قائم و شیب تعریف‌نشده است."]}
            slope = (y2 - y1) / (x2 - x1)
            intercept = y1 - slope * x1
            return {"line_type": "non_vertical", "slope": fraction_text(slope), "y_intercept": fraction_text(intercept),
                    "exact": f"y={fraction_text(slope)}x" + (f"+{fraction_text(intercept)}" if intercept >= 0 else fraction_text(intercept)),
                    "steps": ["شیب = تغییر y تقسیم بر تغییر x.", "عرض از مبدأ با جایگذاری یکی از نقطه‌ها به دست آمد."]}
        squared = (x2 - x1) ** 2 + (y2 - y1) ** 2
        root = _sqrt_fraction(squared)
        return {"exact": fraction_text(root) if root is not None else f"√({fraction_text(squared)})",
                "decimal_approximation": fraction_decimal(root) if root is not None else _sqrt_decimal(squared),
                "steps": ["فرمول فاصله در صفحه مختصات به کار رفت."]}
    raise MathInputError("unsupported_coordinate_operation", "عملیات هندسهٔ مختصاتی پشتیبانی نمی‌شود.", "unsupported_scope")


def _vectors(data: dict[str, Any], operation: str) -> dict[str, Any]:
    required = {"a", "b"} if operation != "vectors.magnitude" else {"a"}
    _keys(data, required)
    a = _list_fractions(data["a"], "a", minimum=2, maximum=3)
    if operation == "vectors.magnitude":
        squared = sum((value * value for value in a), Fraction(0))
        root = _sqrt_fraction(squared)
        return {"exact": fraction_text(root) if root is not None else f"√({fraction_text(squared)})",
                "decimal_approximation": fraction_decimal(root) if root is not None else _sqrt_decimal(squared),
                "steps": ["اندازهٔ بردار از ریشهٔ مجموع مربع مؤلفه‌ها به دست آمد."]}
    b = _list_fractions(data["b"], "b", minimum=2, maximum=3)
    if len(a) != len(b):
        raise MathInputError("vector_dimension_mismatch", "ابعاد دو بردار باید برابر باشد.")
    if operation == "vectors.add":
        values = [x + y for x, y in zip(a, b)]
    elif operation == "vectors.subtract":
        values = [x - y for x, y in zip(a, b)]
    elif operation == "vectors.dot":
        value = sum((x * y for x, y in zip(a, b)), Fraction(0))
        return _fraction_result(value, steps=["ضرب داخلی از مجموع حاصل‌ضرب مؤلفه‌های متناظر محاسبه شد."])
    elif operation == "vectors.cross":
        if len(a) == 2:
            scalar = a[0] * b[1] - a[1] * b[0]
            return _fraction_result(scalar, steps=["در دوبعد، مؤلفهٔ عمودِ حاصل‌ضرب برداری محاسبه شد."])
        values = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    else:
        raise MathInputError("unsupported_vector_operation", "عملیات برداری پشتیبانی نمی‌شود.", "unsupported_scope")
    return {"exact": [fraction_text(value) for value in values], "steps": ["عملیات مؤلفه‌به‌مؤلفه با کسرهای دقیق انجام شد."]}


def _matrix_inverse(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"matrix"})
    matrix = data["matrix"]
    if not isinstance(matrix, list) or not 1 <= len(matrix) <= MAX_MATRIX_DIMENSION:
        raise MathInputError("invalid_matrix", f"ماتریس باید مربعی و حداکثر {MAX_MATRIX_DIMENSION}×{MAX_MATRIX_DIMENSION} باشد.")
    n = len(matrix)
    if any(not isinstance(row, list) or len(row) != n for row in matrix):
        raise MathInputError("non_square_matrix", "برای وارون، ماتریس باید مربعی باشد.")
    augmented = [
        [as_fraction(value, "matrix entry") for value in row]
        + [Fraction(int(i == j)) for j in range(n)]
        for i, row in enumerate(matrix)
    ]
    for column in range(n):
        pivot = next((row for row in range(column, n) if augmented[row][column] != 0), None)
        if pivot is None:
            return {"invertible": False, "exact": None, "steps": ["محور غیرصفر پیدا نشد؛ ماتریس تکین است و وارون ندارد."]}
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [value / divisor for value in augmented[column]]
        for row in range(n):
            if row == column:
                continue
            factor = augmented[row][column]
            if factor:
                augmented[row] = [augmented[row][j] - factor * augmented[column][j] for j in range(2 * n)]
    inverse = [[fraction_text(augmented[i][n + j]) for j in range(n)] for i in range(n)]
    return {"invertible": True, "exact": inverse, "steps": ["ماتریس الحاقی [A|I] تشکیل شد.", "حذف گاوسی-ژردن با کسرهای دقیق تا [I|A⁻¹] اجرا شد."]}


def _complex_parts(value: Any, field: str) -> tuple[Fraction, Fraction]:
    if not isinstance(value, dict):
        raise MathInputError("invalid_complex", f"{field} باید شیئی با real و imaginary باشد.")
    _keys(value, {"real", "imaginary"})
    return as_fraction(value["real"], f"{field}.real"), as_fraction(value["imaginary"], f"{field}.imaginary")


def _complex_text(real: Fraction, imaginary: Fraction) -> str:
    if imaginary == 0:
        return fraction_text(real)
    if real == 0:
        if imaginary == 1:
            return "i"
        if imaginary == -1:
            return "-i"
        return f"{fraction_text(imaginary)}i"
    sign = "+" if imaginary > 0 else "-"
    magnitude = abs(imaginary)
    imag_text = "i" if magnitude == 1 else f"{fraction_text(magnitude)}i"
    return f"{fraction_text(real)} {sign} {imag_text}"


def _complex_result(real: Fraction, imaginary: Fraction, steps: list[str]) -> dict[str, Any]:
    real = _guard_fraction_size(real, "قسمت حقیقی")
    imaginary = _guard_fraction_size(imaginary, "قسمت موهومی")
    return {
        "real": fraction_text(real),
        "imaginary": fraction_text(imaginary),
        "exact": _complex_text(real, imaginary),
        "steps": steps,
    }


def _complex_numbers(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation in {"complex.add", "complex.subtract", "complex.multiply", "complex.divide"}:
        _keys(data, {"a", "b"})
        ar, ai = _complex_parts(data["a"], "a")
        br, bi = _complex_parts(data["b"], "b")
        if operation == "complex.add":
            return _complex_result(ar + br, ai + bi, ["قسمت‌های حقیقی و موهومی جداگانه جمع شدند."])
        if operation == "complex.subtract":
            return _complex_result(ar - br, ai - bi, ["قسمت‌های حقیقی و موهومی جداگانه تفریق شدند."])
        if operation == "complex.multiply":
            return _complex_result(ar * br - ai * bi, ar * bi + ai * br, ["از توزیع و رابطهٔ i² = -1 استفاده شد."])
        denominator = br * br + bi * bi
        if denominator == 0:
            raise MathInputError("complex_division_by_zero", "تقسیم بر عدد مختلط صفر مجاز نیست.")
        return _complex_result((ar * br + ai * bi) / denominator, (ai * br - ar * bi) / denominator,
                               ["صورت و مخرج در مزدوج مخرج ضرب شدند."])

    if operation == "complex.conjugate":
        _keys(data, {"value"})
        real, imaginary = _complex_parts(data["value"], "value")
        return _complex_result(real, -imaginary, ["علامت قسمت موهومی تغییر کرد."])

    if operation == "complex.modulus":
        _keys(data, {"value"})
        real, imaginary = _complex_parts(data["value"], "value")
        radicand = _guard_fraction_size(real * real + imaginary * imaginary, "زیر رادیکال")
        exact_root = _sqrt_fraction(radicand)
        if exact_root is not None:
            exact = fraction_text(exact_root)
            approximation = fraction_decimal(exact_root)
        else:
            exact = f"√({fraction_text(radicand)})"
            approximation = _sqrt_decimal(radicand)
        return {"exact": exact, "decimal_approximation": approximation, "radicand": fraction_text(radicand),
                "steps": ["اندازه برابر ریشهٔ دوم مجموع مربع قسمت‌های حقیقی و موهومی است."]}

    if operation == "complex.power_integer":
        _keys(data, {"value", "exponent"})
        real, imaginary = _complex_parts(data["value"], "value")
        exponent = data["exponent"]
        if isinstance(exponent, bool) or not isinstance(exponent, int) or abs(exponent) > 100:
            raise MathInputError("invalid_complex_exponent", "توان باید عدد صحیحی بین ۱۰۰- و ۱۰۰ باشد.")
        if exponent < 0 and real == 0 and imaginary == 0:
            raise MathInputError("complex_zero_negative_power", "توان منفیِ عدد مختلط صفر تعریف نشده است.")

        def multiply(left: tuple[Fraction, Fraction], right: tuple[Fraction, Fraction]) -> tuple[Fraction, Fraction]:
            lr, li = left
            rr, ri = right
            return lr * rr - li * ri, lr * ri + li * rr

        base = (real, imaginary)
        if exponent < 0:
            norm = real * real + imaginary * imaginary
            base = (real / norm, -imaginary / norm)
        power = abs(exponent)
        result = (Fraction(1), Fraction(0))
        while power:
            if power & 1:
                result = multiply(result, base)
            power >>= 1
            if power:
                base = multiply(base, base)
        return _complex_result(result[0], result[1], ["توان صحیح با توان‌رسانی دودویی و حساب کسری دقیق محاسبه شد."])

    raise MathInputError("unsupported_operation", "عملیات اعداد مختلط در این نسخه موجود نیست.", "unsupported_scope")


OPERATIONS: dict[str, tuple[str, Callable[..., dict[str, Any]]]] = {
    "arithmetic.evaluate": ("arithmetic", _arithmetic_evaluate),
    "arithmetic.sqrt": ("arithmetic", _arithmetic_sqrt),
    "fraction.simplify": ("arithmetic", _fraction_simplify),
    "percentage.of": ("arithmetic", _percentage_of),
    "percentage.change": ("arithmetic", _percentage_change),
    "ratio.simplify": ("arithmetic", _ratio_simplify),
    "ratio.split": ("arithmetic", _ratio_split),
    "number_theory.gcd": ("number_theory", lambda data: _number_theory(data, "number_theory.gcd")),
    "number_theory.lcm": ("number_theory", lambda data: _number_theory(data, "number_theory.lcm")),
    "number_theory.is_prime": ("number_theory", lambda data: _number_theory(data, "number_theory.is_prime")),
    "number_theory.factorize": ("number_theory", lambda data: _number_theory(data, "number_theory.factorize")),
    "combinatorics.factorial": ("discrete_math", lambda data: _number_theory(data, "combinatorics.factorial")),
    "combinatorics.permutation": ("discrete_math", lambda data: _number_theory(data, "combinatorics.permutation")),
    "combinatorics.combination": ("discrete_math", lambda data: _number_theory(data, "combinatorics.combination")),
    "statistics.describe": ("statistics", _statistics),
    "probability.classical": ("probability", lambda data: _probability(data, "probability.classical")),
    "probability.complement": ("probability", lambda data: _probability(data, "probability.complement")),
    "probability.union": ("probability", lambda data: _probability(data, "probability.union")),
    "probability.independent_product": ("probability", lambda data: _probability(data, "probability.independent_product")),
    "probability.conditional": ("probability", lambda data: _probability(data, "probability.conditional")),
    "geometry.area": ("geometry", lambda data: _geometry(data, "geometry.area")),
    "geometry.perimeter": ("geometry", lambda data: _geometry(data, "geometry.perimeter")),
    "geometry.volume": ("geometry", lambda data: _geometry(data, "geometry.volume")),
    "geometry.surface_area": ("geometry", lambda data: _geometry(data, "geometry.surface_area")),
    "algebra.polynomial.simplify": ("algebra", lambda data: _algebra(data, "algebra.polynomial.simplify")),
    "algebra.polynomial.evaluate": ("algebra", lambda data: _algebra(data, "algebra.polynomial.evaluate")),
    "algebra.polynomial.solve": ("algebra", lambda data: _algebra(data, "algebra.polynomial.solve")),
    "algebra.inequality.solve": ("algebra", _algebra_inequality),
    "algebra.polynomial.derivative": ("calculus", lambda data: _algebra(data, "algebra.polynomial.derivative")),
    "calculus.polynomial.integral": ("calculus", lambda data: _algebra(data, "calculus.polynomial.integral")),
    "calculus.polynomial.definite_integral": ("calculus", lambda data: _algebra(data, "calculus.polynomial.definite_integral")),
    "sequences.arithmetic": ("discrete_math", lambda data: _sequences(data, "sequences.arithmetic")),
    "sequences.geometric": ("discrete_math", lambda data: _sequences(data, "sequences.geometric")),
    "coordinate_geometry.midpoint": ("geometry", lambda data: _coordinate_geometry(data, "coordinate_geometry.midpoint")),
    "coordinate_geometry.distance": ("geometry", lambda data: _coordinate_geometry(data, "coordinate_geometry.distance")),
    "coordinate_geometry.slope": ("geometry", lambda data: _coordinate_geometry(data, "coordinate_geometry.slope")),
    "vectors.add": ("linear_algebra", lambda data: _vectors(data, "vectors.add")),
    "vectors.subtract": ("linear_algebra", lambda data: _vectors(data, "vectors.subtract")),
    "vectors.dot": ("linear_algebra", lambda data: _vectors(data, "vectors.dot")),
    "vectors.cross": ("linear_algebra", lambda data: _vectors(data, "vectors.cross")),
    "vectors.magnitude": ("linear_algebra", lambda data: _vectors(data, "vectors.magnitude")),
    "linear_algebra.determinant": ("linear_algebra", lambda data: _matrix(data, "linear_algebra.determinant")),
    "linear_algebra.inverse": ("linear_algebra", _matrix_inverse),
    "linear_algebra.solve_system": ("linear_algebra", lambda data: _matrix(data, "linear_algebra.solve_system")),
    "complex.add": ("complex_numbers", lambda data: _complex_numbers(data, "complex.add")),
    "complex.subtract": ("complex_numbers", lambda data: _complex_numbers(data, "complex.subtract")),
    "complex.multiply": ("complex_numbers", lambda data: _complex_numbers(data, "complex.multiply")),
    "complex.divide": ("complex_numbers", lambda data: _complex_numbers(data, "complex.divide")),
    "complex.conjugate": ("complex_numbers", lambda data: _complex_numbers(data, "complex.conjugate")),
    "complex.modulus": ("complex_numbers", lambda data: _complex_numbers(data, "complex.modulus")),
    "complex.power_integer": ("complex_numbers", lambda data: _complex_numbers(data, "complex.power_integer")),
    "trigonometry.special_angle": ("trigonometry", _trigonometry),
}


def solve_math_request(payload: dict[str, Any]) -> dict[str, Any]:
    """Dispatch a closed math operation and return a structured, non-executable result."""
    if not isinstance(payload, dict) or set(payload) != {"operation", "data"}:
        return {
            "engine": "fahmyar_math_workbench",
            "engine_version": ENGINE_VERSION,
            "status": "invalid_input",
            "code": "invalid_request_shape",
            "message": "درخواست باید دقیقاً شامل operation و data باشد.",
        }
    operation = payload.get("operation")
    data = payload.get("data")
    if not isinstance(operation, str) or len(operation) > 80:
        operation = ""
    # Phase B/C symbolic operations use a separate allowlisted AST parser and SymPy kernels.
    # The legacy 52-operation exact-Fraction engine remains unchanged.
    from .advanced_math import ADVANCED_OPERATIONS, ENGINE_SUBVERSION, solve_advanced_request
    if operation in ADVANCED_OPERATIONS:
        advanced_output = solve_advanced_request(operation, data)
        if advanced_output is not None:
            advanced_output["engine_version"] = ENGINE_VERSION
            advanced_output["symbolic_engine_version"] = ENGINE_SUBVERSION
        return advanced_output
    if operation not in OPERATIONS:
        return {
            "engine": "fahmyar_math_workbench",
            "engine_version": ENGINE_VERSION,
            "status": "unsupported_scope",
            "code": "unsupported_operation",
            "operation": operation,
            "message": "این شاخه/عملیات هنوز در دامنهٔ نسخهٔ فعلی نیست؛ نتیجه حدس زده نمی‌شود.",
        }
    domain, handler = OPERATIONS[operation]
    try:
        if not isinstance(data, dict):
            raise MathInputError("invalid_payload", "data باید شیء JSON باشد.")
        result = handler(data)
        return {
            "engine": "fahmyar_math_workbench",
            "engine_version": ENGINE_VERSION,
            "operation": operation,
            "domain": domain,
            "status": "solved",
            "result": result,
            "limitations": ["حل بر اساس عملیات ساختاریافته و دستور زبان محدود انجام شد؛ متن آزاد و همهٔ شاخه‌های ریاضی هنوز پشتیبانی نمی‌شوند."],
        }
    except MathInputError as exc:
        return {
            "engine": "fahmyar_math_workbench",
            "engine_version": ENGINE_VERSION,
            "operation": operation,
            "domain": domain,
            "status": exc.status,
            "code": exc.code,
            "message": exc.message,
        }
    except (ArithmeticError, OverflowError, TypeError, ValueError, KeyError):
        # Never echo user-provided payload or exception details to the client.
        return {
            "engine": "fahmyar_math_workbench",
            "engine_version": ENGINE_VERSION,
            "operation": operation,
            "domain": domain,
            "status": "invalid_input",
            "code": "safe_operation_failure",
            "message": "محاسبه با این ورودی انجام نشد؛ قالب یا محدودهٔ مقدارها را بررسی کنید.",
        }


def supported_math_operations() -> list[dict[str, str]]:
    from .advanced_math import advanced_operation_catalog
    base = [{"operation": operation, "domain": domain, "phase": "B"} for operation, (domain, _handler) in sorted(OPERATIONS.items())]
    return sorted(base + advanced_operation_catalog(), key=lambda item: item["operation"])
