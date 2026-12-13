"""Bounded symbolic mathematics engine for Phase B/C.

Security contract:
- User input is parsed by a tiny allowlisted grammar; never by eval/exec/sympify/parse_expr.
- Only explicitly registered operations are callable.
- Expressions, symbols, matrices, lists, powers and output sizes are bounded.
- Unsupported or unevaluated mathematics is reported as such, never silently guessed.
"""
from __future__ import annotations

import heapq
import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Callable

import sympy as sp
from sympy.calculus.util import continuous_domain, function_range
from sympy.solvers.inequalities import solve_univariate_inequality
from sympy.solvers.ode import checkodesol

ENGINE_SUBVERSION = "phase-bcdef-hybrid-4.0"
MAX_EXPRESSION_CHARS = 420
MAX_TOKENS = 150
MAX_AST_NODES = 180
MAX_EXPR_OPS = 260
MAX_SYMBOLS = 4
MAX_MATRIX_SIDE = 8
MAX_SYSTEM_EQUATIONS = 6
MAX_LIST = 80
MAX_OUTPUT_CHARS = 3500
MAX_SERIES_ORDER = 14
MAX_DERIVATIVE_ORDER = 8
MAX_ODE_ORDER = 4
MAX_GRAPH_NODES = 60
MAX_GRAPH_EDGES = 240

DIGITS = str.maketrans({
    **{chr(0x06F0 + i): str(i) for i in range(10)},
    **{chr(0x0660 + i): str(i) for i in range(10)},
    "\u066b": ".", "\u2212": "-", "\u00d7": "*", "\u00b7": "*",
    "\u22c5": "*", "\u00f7": "/", "\u03c0": "pi",
})

TOKEN_RE = re.compile(
    r"(?P<number>(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
    r"|(?P<ident>[A-Za-z][A-Za-z0-9_]*)"
    r"|(?P<op>\*\*|[+\-*/^(),%])"
)

FUNCTIONS: dict[str, Callable[..., Any]] = {
    "sqrt": sp.sqrt, "abs": sp.Abs, "sin": sp.sin, "cos": sp.cos,
    "tan": sp.tan, "asin": sp.asin, "acos": sp.acos, "atan": sp.atan,
    "sinh": sp.sinh, "cosh": sp.cosh, "tanh": sp.tanh,
    "exp": sp.exp, "log": sp.log, "ln": sp.log,
    "floor": sp.floor, "ceil": sp.ceiling, "erf": sp.erf,
}
CONSTANTS = {"pi": sp.pi, "e": sp.E, "E": sp.E, "I": sp.I}


class AdvancedMathError(ValueError):
    def __init__(self, code: str, message: str, status: str = "invalid_input"):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    start: int
    end: int


class SafeSymbolicParser:
    """Tokenize and construct SymPy nodes without executing Python code."""

    def __init__(self, source: str):
        if not isinstance(source, str) or not source.strip():
            raise AdvancedMathError("empty_expression", "عبارت نمادین خالی است.")
        if len(source) > MAX_EXPRESSION_CHARS:
            raise AdvancedMathError("expression_too_long", "طول عبارت از سقف مجاز بیشتر است.")
        self.source = source.translate(DIGITS).strip()
        self.tokens = self._tokenize(self.source)
        self.position = 0
        self.symbols: dict[str, sp.Symbol] = {}
        self.nodes = 0
        self.domain_denominators: list[sp.Expr] = []

    @staticmethod
    def _tokenize(source: str) -> list[Token]:
        tokens: list[Token] = []
        pos = 0
        while pos < len(source):
            if source[pos].isspace():
                pos += 1
                continue
            match = TOKEN_RE.match(source, pos)
            if not match:
                raise AdvancedMathError("unsupported_character", "نویسه‌ای خارج از دستور زبان مجاز وجود دارد.")
            kind = "number" if match.lastgroup == "number" else "ident" if match.lastgroup == "ident" else "op"
            value = match.group(match.lastgroup)
            if kind == "number":
                mantissa, marker, exponent_text = value.lower().partition("e")
                if sum(ch.isdigit() for ch in mantissa) > 80:
                    raise AdvancedMathError("numeric_literal_too_long", "تعداد رقم‌های عدد از سقف مجاز بیشتر است.")
                if marker and abs(int(exponent_text)) > 100:
                    raise AdvancedMathError("numeric_exponent_too_large", "توان علمی عدد از سقف مجاز بیشتر است.")
            if kind == "op" and value == "^":
                value = "**"
            tokens.append(Token(kind, value, match.end() - len(value), match.end()))
            pos = match.end()
            if len(tokens) > MAX_TOKENS:
                raise AdvancedMathError("too_many_tokens", "تعداد اجزای عبارت از سقف مجاز بیشتر است.")
        if not tokens:
            raise AdvancedMathError("empty_expression", "عبارت نمادین خالی است.")
        # Insert implicit multiplication only at an unambiguous, adjacent token boundary.
        expanded: list[Token] = []
        for index, token in enumerate(tokens):
            if expanded:
                previous = expanded[-1]
                prev_atom = previous.kind in {"number", "ident"} or previous.value == ")"
                next_atom = token.kind in {"number", "ident"} or token.value == "("
                function_call = previous.kind == "ident" and previous.value in FUNCTIONS and token.value == "("
                if prev_atom and next_atom and not function_call:
                    if previous.end != token.start:
                        raise AdvancedMathError("ambiguous_whitespace", "برای ضربِ ضمنی فاصله قابل‌تفسیر نیست؛ علامت * را صریح بنویسید.")
                    expanded.append(Token("op", "*", previous.end, token.start))
            expanded.append(token)
        return expanded

    def peek(self) -> Token | None:
        return self.tokens[self.position] if self.position < len(self.tokens) else None

    def take(self, expected: str | None = None) -> Token:
        token = self.peek()
        if token is None or (expected is not None and token.value != expected):
            raise AdvancedMathError("syntax_error", "ساختار عبارت با دستور زبان مجاز سازگار نیست.")
        self.position += 1
        return token

    def parse(self) -> sp.Expr:
        expression = self._expression(0)
        if self.peek() is not None:
            raise AdvancedMathError("trailing_token", "بخش اضافه یا غیرقابل‌تفسیر در انتهای عبارت وجود دارد.")
        if len(expression.free_symbols) > MAX_SYMBOLS:
            raise AdvancedMathError("too_many_variables", "حداکثر چهار متغیر در هر عبارت پشتیبانی می‌شود.")
        if sp.count_ops(expression, visual=False) > MAX_EXPR_OPS:
            raise AdvancedMathError("expression_too_complex", "پیچیدگی عبارت از سقف مجاز بیشتر است.")
        rendered = sp.sstr(expression)
        if len(rendered) > MAX_OUTPUT_CHARS:
            raise AdvancedMathError("result_too_large", "اندازهٔ نمایش نتیجه از سقف مجاز بیشتر است.")
        return expression

    def _node(self, value: Any) -> Any:
        self.nodes += 1
        if self.nodes > MAX_AST_NODES:
            raise AdvancedMathError("expression_too_complex", "درخت عبارت بیش از حد پیچیده است.")
        return value

    def _expression(self, min_bp: int) -> sp.Expr:
        token = self.take()
        if token.kind == "number":
            try:
                left = self._node(sp.Rational(token.value))
            except Exception as exc:
                raise AdvancedMathError("invalid_number", "عدد واردشده معتبر نیست.") from exc
        elif token.value in {"+", "-"}:
            operand = self._expression(25)
            left = self._node(operand if token.value == "+" else -operand)
        elif token.value == "(":
            left = self._expression(0)
            self.take(")")
        elif token.kind == "ident":
            if token.value in CONSTANTS:
                left = self._node(CONSTANTS[token.value])
            elif token.value in FUNCTIONS and self.peek() and self.peek().value == "(":
                self.take("(")
                args = [self._expression(0)]
                if self.peek() and self.peek().value == ",":
                    self.take(",")
                    args.append(self._expression(0))
                self.take(")")
                if token.value in {"ln", "sqrt", "abs", "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh", "exp", "floor", "ceil"} and len(args) != 1:
                    raise AdvancedMathError("function_arity", "تعداد آرگومان تابع صحیح نیست.")
                if token.value == "log" and len(args) not in {1, 2}:
                    raise AdvancedMathError("function_arity", "log یک یا دو آرگومان می‌پذیرد.")
                left = self._node(FUNCTIONS[token.value](*args))
            else:
                name = token.value
                if len(name) > 3 or not name.isascii() or not name.isalpha():
                    raise AdvancedMathError("unsupported_identifier", "نام متغیر باید حداکثر سه حرف لاتین باشد.")
                left = self._node(self.symbols.setdefault(name, sp.Symbol(name, real=True)))
        else:
            raise AdvancedMathError("syntax_error", "عملوند لازم در عبارت پیدا نشد.")

        while (next_token := self.peek()) is not None:
            op = next_token.value
            binding = {"+": (10, 11), "-": (10, 11), "*": (20, 21), "/": (20, 21), "%": (20, 21), "**": (30, 30)}.get(op)
            if binding is None or binding[0] < min_bp:
                break
            self.take()
            right = self._expression(binding[1])
            if op == "+": left = self._node(left + right)
            elif op == "-": left = self._node(left - right)
            elif op == "*": left = self._node(left * right)
            elif op == "/":
                if right == 0:
                    raise AdvancedMathError("division_by_zero", "تقسیم بر صفر مجاز نیست.")
                self.domain_denominators.append(right)
                left = self._node(left / right)
            elif op == "%":
                left = self._node(sp.Mod(left, right))
            elif op == "**":
                if right.is_number and right.is_real is True:
                    if abs(float(right)) > 24 or (right.is_Rational and right.q > 16):
                        raise AdvancedMathError("power_too_large", "توان از سقف مجاز بیشتر است.")
                    if right.is_negative is True:
                        self.domain_denominators.append(left)
                left = self._node(left ** right)
        return left


def parse_expr_safe(source: str) -> sp.Expr:
    return SafeSymbolicParser(source).parse()


def parse_expr_safe_with_domain(source: str) -> tuple[sp.Expr, list[str]]:
    """Parse an expression and retain nonzero conditions from divisions/poles.

    SymPy may eagerly cancel expressions such as x/x. The parser therefore
    records denominator operands before constructing the simplified tree.
    """
    parser = SafeSymbolicParser(source)
    expression = parser.parse()
    constraints: list[str] = []
    for denominator in parser.domain_denominators:
        numerator, _denominator = sp.fraction(sp.together(denominator))
        if numerator == 0 or not numerator.free_symbols:
            continue
        constraint = f"{sp.sstr(sp.factor(numerator))} != 0"
        if constraint not in constraints:
            constraints.append(constraint)
    return expression, constraints


def _keys(data: dict[str, Any], required: set[str], optional: set[str] = frozenset()) -> None:
    if not isinstance(data, dict) or not required.issubset(data) or set(data) - required - set(optional):
        raise AdvancedMathError("invalid_fields", "فیلدهای ورودی با قرارداد این عملیات سازگار نیستند.")


def _var(name: Any, expressions: list[sp.Expr] | None = None) -> sp.Symbol:
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z]{1,3}", name):
        raise AdvancedMathError("invalid_variable", "نام متغیر باید یک تا سه حرف لاتین باشد.")
    if expressions:
        existing = set().union(*(expr.free_symbols for expr in expressions))
        for symbol in existing:
            if symbol.name == name:
                return symbol
    return sp.Symbol(name, real=True)


def _parse_relation(source: Any) -> tuple[str, sp.Expr, sp.Symbol | None]:
    if not isinstance(source, str) or len(source) > MAX_EXPRESSION_CHARS:
        raise AdvancedMathError("invalid_relation", "رابطه باید متن کوتاه و معتبر باشد.")
    matches = list(re.finditer(r"<=|>=|!=|==|(?<![<>=!])=(?!=)|(?<![<>=!])<(?!=)|(?<![<>=!])>(?!=)", source.translate(DIGITS)))
    if len(matches) != 1:
        raise AdvancedMathError("relation_count", "رابطه باید دقیقاً یک علامت مقایسه داشته باشد.")
    match = matches[0]
    op = "=" if match.group() == "==" else match.group()
    left = parse_expr_safe(source[:match.start()])
    right = parse_expr_safe(source[match.end():])
    symbols = sorted(left.free_symbols | right.free_symbols, key=lambda s: s.name)
    variable = symbols[0] if len(symbols) == 1 else None
    return op, left - right, variable


def _expr_result(expression: Any, *, digits: int = 18) -> dict[str, Any]:
    rendered = sp.sstr(expression)
    if len(rendered) > MAX_OUTPUT_CHARS:
        raise AdvancedMathError("result_too_large", "نمایش نتیجه بیش از سقف مجاز است.")
    result: dict[str, Any] = {
        "exact": rendered,
        "variables": sorted(str(s) for s in getattr(expression, "free_symbols", set())),
        "operation_count": int(sp.count_ops(expression, visual=False)) if isinstance(expression, sp.Basic) else 0,
    }
    if getattr(expression, "is_number", False) and expression.is_finite is not False:
        try:
            result["approximate"] = str(sp.N(expression, digits))
        except Exception:
            pass
    return result


def _set_result(solution: Any) -> dict[str, Any]:
    text = sp.sstr(solution)
    if len(text) > MAX_OUTPUT_CHARS:
        raise AdvancedMathError("result_too_large", "مجموعهٔ جواب بیش از سقف نمایش است.")
    result: dict[str, Any] = {"solution_set": text, "set_type": type(solution).__name__}
    if isinstance(solution, sp.FiniteSet) and len(solution) <= 100:
        result["solutions"] = [sp.sstr(item) for item in sorted(solution, key=sp.default_sort_key)]
    return result


def _symbols_from_list(raw: Any, expressions: list[sp.Expr] | None = None, minimum: int = 1, maximum: int = MAX_SYMBOLS) -> list[sp.Symbol]:
    if not isinstance(raw, list) or not minimum <= len(raw) <= maximum:
        raise AdvancedMathError("invalid_variables", "فهرست متغیرها معتبر نیست.")
    if len(set(raw)) != len(raw):
        raise AdvancedMathError("duplicate_variables", "نام متغیر تکراری است.")
    return [_var(name, expressions) for name in raw]


def _symbolic(data: dict[str, Any], operation: str) -> dict[str, Any]:
    _keys(data, {"expression"})
    expr, source_domain_constraints = parse_expr_safe_with_domain(data["expression"])
    handler = {
        "symbolic.simplify": sp.simplify,
        "symbolic.expand": sp.expand,
        "symbolic.factor": sp.factor,
        "symbolic.cancel": sp.cancel,
        "symbolic.apart": sp.apart,
    }[operation]
    output = handler(expr)
    result = _expr_result(output)
    if operation in {"symbolic.simplify", "symbolic.cancel"}:
        result["domain_constraints"] = source_domain_constraints
        result["equivalence_scope"] = "on_original_domain"
    return result


def _school(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation in {"school.solve_equation", "school.solve_inequality"}:
        key = "equation" if operation.endswith("equation") else "inequality"
        _keys(data, {key}, {"variable", "domain"})
        relation, delta, detected = _parse_relation(data[key])
        raw_variable = data.get("variable")
        if raw_variable is None and detected is None:
            raise AdvancedMathError("variable_required", "نام متغیر را صریح وارد کنید.")
        variable = _var(raw_variable if raw_variable is not None else detected.name, [delta])
        if (delta.free_symbols - {variable}):
            raise AdvancedMathError("multiple_variables", "این عملیات تک‌متغیره است؛ برای چند متغیر از solve_system استفاده کنید.", "unsupported_scope")
        domain_name = data.get("domain", "real")
        if domain_name != "real":
            raise AdvancedMathError("unsupported_domain", "در این نسخه حل مجموعه‌ای فقط روی اعداد حقیقی تأیید شده است.", "unsupported_scope")
        domain = sp.S.Reals
        if operation.endswith("equation"):
            return _set_result(sp.solveset(delta, variable, domain=domain))
        if relation == "=":
            raise AdvancedMathError("inequality_required", "برای این عملیات باید نامعادله وارد شود.")
        rel_cls = {"<": sp.StrictLessThan, "<=": sp.LessThan, ">": sp.StrictGreaterThan, ">=": sp.GreaterThan, "!=": sp.Unequality}.get(relation)
        if rel_cls is None:
            raise AdvancedMathError("unsupported_relation", "علامت نامعادله پشتیبانی نمی‌شود.")
        rel = rel_cls(delta, 0)
        solution = solve_univariate_inequality(rel, variable, relational=False, domain=domain)
        return _set_result(solution)
    if operation == "school.solve_system":
        _keys(data, {"equations", "variables"})
        equations = data["equations"]
        if not isinstance(equations, list) or not 1 <= len(equations) <= MAX_SYSTEM_EQUATIONS:
            raise AdvancedMathError("invalid_system", "تعداد معادلات سیستم مجاز نیست.")
        parsed = [_parse_relation(item) for item in equations]
        if any(op != "=" for op, _, _ in parsed):
            raise AdvancedMathError("equation_required", "تمام سطرهای سیستم باید معادله باشند.")
        expressions = [item[1] for item in parsed]
        variables = _symbols_from_list(data["variables"], expressions, minimum=1, maximum=3)
        solutions = sp.solve(expressions, variables, dict=True, simplify=False)
        return {"solutions": [{str(k): sp.sstr(v) for k, v in sol.items()} for sol in solutions], "solution_count": len(solutions)}
    if operation == "school.function_domain":
        _keys(data, {"expression", "variable"})
        expr = parse_expr_safe(data["expression"])
        variable = _var(data["variable"], [expr])
        if expr.free_symbols - {variable}:
            raise AdvancedMathError("multiple_variables", "دامنهٔ تابع در این عملیات فقط برای یک متغیر پشتیبانی می‌شود.", "unsupported_scope")
        return _set_result(continuous_domain(expr, variable, sp.S.Reals))
    if operation == "school.function_range":
        _keys(data, {"expression", "variable"}, {"domain"})
        expr = parse_expr_safe(data["expression"])
        variable = _var(data["variable"], [expr])
        if expr.free_symbols - {variable}:
            raise AdvancedMathError("multiple_variables", "برد تابع در این عملیات فقط برای یک متغیر پشتیبانی می‌شود.", "unsupported_scope")
        domain = sp.S.Reals
        if "domain" in data:
            bounds = data["domain"]
            if not isinstance(bounds, list) or len(bounds) != 2:
                raise AdvancedMathError("invalid_domain_bounds", "دامنه باید شامل دو کران باشد.")
            low = _finite_real_numeric(parse_expr_safe(str(bounds[0])), "کران پایین")
            high = _finite_real_numeric(parse_expr_safe(str(bounds[1])), "کران بالا")
            if (high-low).is_positive is not True:
                raise AdvancedMathError("invalid_domain_bounds", "کران بالای دامنه باید بزرگ‌تر از کران پایین باشد.")
            domain = sp.Interval(low, high)
        return _set_result(function_range(expr, variable, domain))
    if operation == "school.evaluate_function":
        _keys(data, {"expression", "substitutions"})
        expr = parse_expr_safe(data["expression"])
        substitutions = data["substitutions"]
        if not isinstance(substitutions, dict) or not 1 <= len(substitutions) <= MAX_SYMBOLS:
            raise AdvancedMathError("invalid_substitutions", "جایگذاری‌ها معتبر نیستند.")
        mapping = {_var(k, [expr]): parse_expr_safe(str(v)) for k, v in substitutions.items()}
        return _expr_result(expr.subs(mapping))
    raise AdvancedMathError("unsupported_operation", "عملیات مدرسه‌ای پشتیبانی نمی‌شود.", "unsupported_scope")


def _calculus(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation == "calculus.limit":
        _keys(data, {"expression", "variable", "point"}, {"direction"})
        expr = parse_expr_safe(data["expression"])
        variable = _var(data["variable"], [expr])
        point_text = str(data["point"]).lower()
        point = sp.oo if point_text in {"inf", "+inf", "oo", "infinity"} else -sp.oo if point_text in {"-inf", "-oo", "-infinity"} else parse_expr_safe(str(data["point"]))
        direction = data.get("direction", "both")
        if direction == "both":
            left = sp.limit(expr, variable, point, dir="-")
            right = sp.limit(expr, variable, point, dir="+")
            same = left == right or sp.simplify(left - right) == 0
            return {"left_limit": sp.sstr(left), "right_limit": sp.sstr(right), "two_sided_exists": bool(same), "limit": sp.sstr(left) if same else None}
        if direction not in {"+", "-"}:
            raise AdvancedMathError("invalid_direction", "جهت حد باید +، - یا both باشد.")
        return _expr_result(sp.limit(expr, variable, point, dir=direction))
    if operation == "calculus.derivative":
        _keys(data, {"expression", "variable"}, {"order"})
        expr = parse_expr_safe(data["expression"])
        variable = _var(data["variable"], [expr])
        order = _strict_integer(data.get("order", 1), "مرتبهٔ مشتق", 1, MAX_DERIVATIVE_ORDER)
        if not 1 <= order <= MAX_DERIVATIVE_ORDER:
            raise AdvancedMathError("invalid_order", "مرتبهٔ مشتق خارج از محدوده است.")
        return _expr_result(sp.diff(expr, variable, order))
    if operation == "calculus.integral":
        _keys(data, {"expression", "variable"}, {"lower", "upper"})
        expr = parse_expr_safe(data["expression"])
        variable = _var(data["variable"], [expr])
        if ("lower" in data) != ("upper" in data):
            raise AdvancedMathError("incomplete_bounds", "کران پایین و بالا باید با هم وارد شوند.")
        if "lower" in data:
            lower, upper = parse_expr_safe(str(data["lower"])), parse_expr_safe(str(data["upper"]))
            result = sp.integrate(expr, (variable, lower, upper))
            return {"integral_type": "definite", **_expr_result(result)}
        result = sp.integrate(expr, variable)
        unevaluated = bool(result.has(sp.Integral))
        return {
            "integral_type": "indefinite",
            "evaluation_complete": not unevaluated,
            "constant_of_integration": "C (arbitrary real constant)",
            "display_expression": f"{sp.sstr(result)} + C",
            **_expr_result(result),
        }
    if operation == "calculus.series":
        _keys(data, {"expression", "variable"}, {"point", "order"})
        expr = parse_expr_safe(data["expression"])
        variable = _var(data["variable"], [expr])
        order = _strict_integer(data.get("order", 6), "مرتبهٔ سری", 2, MAX_SERIES_ORDER)
        if not 2 <= order <= MAX_SERIES_ORDER:
            raise AdvancedMathError("invalid_series_order", "مرتبهٔ بسط سری باید بین ۲ و ۱۴ باشد.")
        point = parse_expr_safe(str(data.get("point", "0")))
        result = sp.series(expr, variable, point, order)
        return {"series": sp.sstr(result), "order": order, "variable": str(variable), "point": sp.sstr(point)}
    raise AdvancedMathError("unsupported_calculus_operation", "عملیات حسابان پشتیبانی نمی‌شود.", "unsupported_scope")


def _multivariable(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation in {"multivariable.gradient", "multivariable.hessian", "multivariable.laplacian"}:
        _keys(data, {"expression", "variables"})
        expr = parse_expr_safe(data["expression"])
        variables = _symbols_from_list(data["variables"], [expr], maximum=3)
        if operation.endswith("gradient"):
            values = [sp.diff(expr, var) for var in variables]
            return {"variables": [str(v) for v in variables], "components": [sp.sstr(v) for v in values]}
        if operation.endswith("hessian"):
            matrix = sp.hessian(expr, variables)
            return {"variables": [str(v) for v in variables], "matrix": [[sp.sstr(matrix[i, j]) for j in range(matrix.cols)] for i in range(matrix.rows)]}
        return _expr_result(sum(sp.diff(expr, var, 2) for var in variables))
    if operation == "multivariable.jacobian":
        _keys(data, {"expressions", "variables"})
        if not isinstance(data["expressions"], list) or not 1 <= len(data["expressions"]) <= 6:
            raise AdvancedMathError("invalid_vector_field", "بردار تابع باید ۱ تا ۶ مؤلفه داشته باشد.")
        expressions = [parse_expr_safe(item) for item in data["expressions"]]
        variables = _symbols_from_list(data["variables"], expressions, maximum=4)
        matrix = sp.Matrix(expressions).jacobian(variables)
        return {"matrix": [[sp.sstr(matrix[i, j]) for j in range(matrix.cols)] for i in range(matrix.rows)], "rows": matrix.rows, "columns": matrix.cols}
    if operation in {"multivariable.divergence", "multivariable.curl"}:
        _keys(data, {"components", "variables"})
        components = [parse_expr_safe(item) for item in data["components"]]
        variables = _symbols_from_list(data["variables"], components, maximum=3)
        if len(components) != len(variables) or len(variables) not in {2, 3}:
            raise AdvancedMathError("dimension_mismatch", "بعد بردار و فهرست متغیرها باید برابر و ۲ یا ۳ باشد.")
        if operation.endswith("divergence"):
            return _expr_result(sum(sp.diff(component, variable) for component, variable in zip(components, variables)))
        if len(variables) != 3:
            raise AdvancedMathError("curl_dimension", "عملگر curl در این نسخه فقط برای سه بعد تعریف شده است.")
        x, y, z = variables
        p, q, r = components
        values = [sp.diff(r, y) - sp.diff(q, z), sp.diff(p, z) - sp.diff(r, x), sp.diff(q, x) - sp.diff(p, y)]
        return {"components": [sp.sstr(v) for v in values], "variables": [str(v) for v in variables]}
    if operation == "multivariable.double_integral":
        _keys(data, {"expression", "variables", "bounds"})
        expr = parse_expr_safe(data["expression"])
        variables = _symbols_from_list(data["variables"], [expr], minimum=2, maximum=2)
        bounds = data["bounds"]
        if not isinstance(bounds, list) or len(bounds) != 2:
            raise AdvancedMathError("invalid_bounds", "دو مجموعه کران لازم است.")
        limits = []
        for variable, bound in zip(variables, bounds):
            if not isinstance(bound, list) or len(bound) != 2:
                raise AdvancedMathError("invalid_bounds", "هر متغیر باید کران پایین و بالا داشته باشد.")
            limits.append((variable, parse_expr_safe(str(bound[0])), parse_expr_safe(str(bound[1]))))
        return _expr_result(sp.integrate(expr, *limits))
    if operation == "multivariable.critical_points":
        _keys(data, {"expression", "variables"})
        expr = parse_expr_safe(data["expression"])
        variables = _symbols_from_list(data["variables"], [expr], maximum=3)
        equations = [sp.diff(expr, var) for var in variables]
        solutions = sp.solve(equations, variables, dict=True, simplify=False)
        output = []
        for solution in solutions[:40]:
            point = {str(k): sp.sstr(v) for k, v in solution.items()}
            matrix = sp.hessian(expr, variables).subs(solution)
            output.append({"point": point, "hessian": [[sp.sstr(matrix[i, j]) for j in range(matrix.cols)] for i in range(matrix.rows)]})
        return {"critical_points": output, "count": len(output), "classification": "hessian_reported_only"}
    raise AdvancedMathError("unsupported_multivariable_operation", "عملیات چندمتغیره پشتیبانی نمی‌شود.", "unsupported_scope")


def _linear_ode(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"independent", "dependent", "terms", "rhs"}, {"initial_conditions"})
    # Keep the same SymPy symbol assumptions as parse_expr_safe. Using
    # _var(real=True) here made an otherwise identical RHS symbol compare as
    # a different free symbol and rejected valid independent-variable terms.
    independent_name = data["independent"]
    _var(independent_name)  # validate the bounded identifier
    independent = sp.Symbol(independent_name)
    dependent_name = data["dependent"]
    if not isinstance(dependent_name, str) or not re.fullmatch(r"[A-Za-z]{1,3}", dependent_name):
        raise AdvancedMathError("invalid_dependent", "نام تابع وابسته معتبر نیست.")
    function = sp.Function(dependent_name)
    y = function(independent)
    terms = data["terms"]
    if not isinstance(terms, list) or not 1 <= len(terms) <= 6:
        raise AdvancedMathError("invalid_ode_terms", "فهرست جمله‌های معادله دیفرانسیل معتبر نیست.")
    lhs = sp.Integer(0)
    highest = 0
    for term in terms:
        if not isinstance(term, dict) or set(term) != {"order", "coefficient"}:
            raise AdvancedMathError("invalid_ode_term", "هر جمله باید مرتبه و ضریب داشته باشد.")
        order = _strict_integer(term["order"], "مرتبهٔ ODE", 0, MAX_ODE_ORDER)
        if not 0 <= order <= MAX_ODE_ORDER:
            raise AdvancedMathError("ode_order_limit", "مرتبهٔ معادله دیفرانسیل از سقف مجاز بیشتر است.")
        coefficient = parse_expr_safe(str(term["coefficient"]))
        if coefficient.free_symbols - {independent}:
            raise AdvancedMathError("ode_coefficient_variables", "ضریب معادله دیفرانسیل فقط می‌تواند تابع متغیر مستقل باشد.")
        derivative = y if order == 0 else sp.diff(y, independent, order)
        lhs += coefficient * derivative
        highest = max(highest, order)
    rhs = parse_expr_safe(str(data["rhs"]))
    if rhs.free_symbols - {independent}:
        raise AdvancedMathError("ode_rhs_variables", "طرف راست معادله فقط می‌تواند تابع متغیر مستقل باشد.")
    equation = sp.Eq(lhs, rhs)
    ics = None
    raw_ics = data.get("initial_conditions")
    if raw_ics is not None:
        if not isinstance(raw_ics, list) or len(raw_ics) > MAX_ODE_ORDER:
            raise AdvancedMathError("invalid_initial_conditions", "شرایط اولیه معتبر نیست.")
        ics = {}
        for item in raw_ics:
            if not isinstance(item, dict) or set(item) != {"order", "point", "value"}:
                raise AdvancedMathError("invalid_initial_condition", "هر شرط اولیه باید مرتبه، نقطه و مقدار داشته باشد.")
            order = _strict_integer(item["order"], "مرتبهٔ شرط اولیه", 0, highest)
            if not 0 <= order <= highest:
                raise AdvancedMathError("invalid_initial_order", "مرتبهٔ شرط اولیه با معادله سازگار نیست.")
            point = parse_expr_safe(str(item["point"]))
            value = parse_expr_safe(str(item["value"]))
            derivative = y if order == 0 else sp.diff(y, independent, order)
            condition_key = derivative.subs(independent, point)
            if condition_key in ics:
                raise AdvancedMathError("duplicate_initial_condition", "شرط اولیهٔ تکراری مجاز نیست.")
            ics[condition_key] = value
    solution = sp.dsolve(equation, y, ics=ics)
    verified = checkodesol(equation, solution, func=y)[0]
    if verified is not True:
        raise AdvancedMathError("ode_verification_incomplete", "حل به‌دست‌آمده با جایگذاری مستقل تأیید نشد؛ نتیجه به‌عنوان پاسخ قطعی ارائه نمی‌شود.", "unsupported_scope")
    return {"equation": sp.sstr(equation), "solution": sp.sstr(solution), "verified_by_substitution": True, "order": highest, "constants_are_arbitrary_when_unconstrained": ics is None}


def _linear_algebra_advanced(data: dict[str, Any], operation: str) -> dict[str, Any]:
    _keys(data, {"matrix"}, {"variable"})
    raw = data["matrix"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_MATRIX_SIDE:
        raise AdvancedMathError("invalid_matrix", "ابعاد ماتریس از سقف مجاز خارج است.")
    if any(not isinstance(row, list) or not 1 <= len(row) <= MAX_MATRIX_SIDE for row in raw):
        raise AdvancedMathError("invalid_matrix", "ابعاد ماتریس معتبر نیست.")
    if len({len(row) for row in raw}) != 1:
        raise AdvancedMathError("ragged_matrix", "همهٔ ردیف‌های ماتریس باید هم‌اندازه باشند.")
    matrix = sp.Matrix([[parse_expr_safe(str(value)) for value in row] for row in raw])
    if operation not in {"linear_algebra.rank", "linear_algebra.rref", "linear_algebra.nullspace"} and matrix.rows != matrix.cols:
        raise AdvancedMathError("square_matrix_required", "این عملیات به ماتریس مربعی نیاز دارد.")
    if operation == "linear_algebra.eigenvalues":
        values = matrix.eigenvals()
        return {"eigenvalues": [{"value": sp.sstr(value), "multiplicity": int(multiplicity)} for value, multiplicity in values.items()]}
    if operation == "linear_algebra.eigenvectors":
        values = matrix.eigenvects()
        return {"eigenspaces": [{"eigenvalue": sp.sstr(value), "algebraic_multiplicity": int(mult), "basis": [[sp.sstr(item) for item in vector] for vector in basis]} for value, mult, basis in values]}
    if operation == "linear_algebra.rank":
        return {"rank": int(matrix.rank()), "rows": matrix.rows, "columns": matrix.cols}
    if operation == "linear_algebra.rref":
        reduced, pivots = matrix.rref()
        return {"matrix": [[sp.sstr(reduced[i, j]) for j in range(reduced.cols)] for i in range(reduced.rows)], "pivot_columns_zero_based": list(pivots)}
    if operation == "linear_algebra.nullspace":
        basis = matrix.nullspace()
        return {"basis": [[sp.sstr(item) for item in vector] for vector in basis], "dimension": len(basis)}
    if operation == "linear_algebra.diagonalize":
        result = matrix.diagonalize(reals_only=False)
        p, d = result
        return {"P": [[sp.sstr(p[i, j]) for j in range(p.cols)] for i in range(p.rows)], "D": [[sp.sstr(d[i, j]) for j in range(d.cols)] for i in range(d.rows)], "check": "A = P*D*P^-1"}
    if operation == "linear_algebra.characteristic_polynomial":
        variable = _var(data.get("variable", "t"))
        return _expr_result(matrix.charpoly(variable).as_expr())
    if operation == "linear_algebra.trace":
        return _expr_result(matrix.trace())
    raise AdvancedMathError("unsupported_matrix_operation", "عملیات ماتریسی پشتیبانی نمی‌شود.", "unsupported_scope")


def _finite_real_numeric(value: sp.Expr, field: str) -> sp.Expr:
    if value.is_number is not True or value.is_real is not True or value.is_finite is not True:
        raise AdvancedMathError("finite_real_required", f"{field} باید عدد حقیقی متناهی باشد.")
    return value


def _strict_integer(value: Any, field: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise AdvancedMathError("integer_out_of_range", f"{field} باید عدد صحیح در محدودهٔ مجاز باشد.")
    return value


def _statistics_advanced(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation == "statistics.linear_regression":
        _keys(data, {"x", "y"})
        xs, ys = data["x"], data["y"]
        if not isinstance(xs, list) or not isinstance(ys, list) or len(xs) != len(ys) or not 2 <= len(xs) <= MAX_LIST:
            raise AdvancedMathError("invalid_samples", "نمونه‌های x و y باید هم‌اندازه و حداقل دو مقدار داشته باشند.")
        xvals = [_finite_real_numeric(parse_expr_safe(str(v)), "نمونهٔ x") for v in xs]
        yvals = [_finite_real_numeric(parse_expr_safe(str(v)), "نمونهٔ y") for v in ys]
        n = len(xs)
        xbar, ybar = sp.Add(*xvals) / n, sp.Add(*yvals) / n
        denominator = sp.simplify(sum((value - xbar) ** 2 for value in xvals))
        if denominator == 0:
            raise AdvancedMathError("zero_x_variance", "رگرسیون خطی با واریانس صفرِ x تعریف نمی‌شود.")
        slope = sp.simplify(sum((xvals[i] - xbar) * (yvals[i] - ybar) for i in range(n)) / denominator)
        intercept = sp.simplify(ybar - slope * xbar)
        residuals = [sp.simplify(yvals[i] - (slope * xvals[i] + intercept)) for i in range(n)]
        sse = sp.simplify(sum(r ** 2 for r in residuals))
        sst = sp.simplify(sum((value - ybar) ** 2 for value in yvals))
        r2 = sp.simplify(1 - sse / sst) if sst != 0 else sp.S.One
        return {"slope": sp.sstr(slope), "intercept": sp.sstr(intercept), "equation": f"y = {sp.sstr(slope)}*x + {sp.sstr(intercept)}", "r_squared": sp.sstr(r2), "sample_size": n, "residual_sum_squares": sp.sstr(sse)}
    _keys(data, {"x", "y"})
    xs, ys = data["x"], data["y"]
    if not isinstance(xs, list) or not isinstance(ys, list) or len(xs) != len(ys) or len(xs) < 2 or len(xs) > MAX_LIST:
        raise AdvancedMathError("invalid_samples", "دو نمونه باید هم‌اندازه و حداقل دو مقدار داشته باشند.")
    xvals = [_finite_real_numeric(parse_expr_safe(str(v)), "نمونهٔ x") for v in xs]
    yvals = [_finite_real_numeric(parse_expr_safe(str(v)), "نمونهٔ y") for v in ys]
    n = len(xs)
    xbar, ybar = sp.Add(*xvals) / n, sp.Add(*yvals) / n
    covariance = sp.simplify(sum((xvals[i]-xbar)*(yvals[i]-ybar) for i in range(n)) / (n - 1))
    if operation == "statistics.covariance":
        return _expr_result(covariance)
    sx2 = sp.simplify(sum((v-xbar)**2 for v in xvals) / (n-1))
    sy2 = sp.simplify(sum((v-ybar)**2 for v in yvals) / (n-1))
    if sx2 == 0 or sy2 == 0:
        raise AdvancedMathError("zero_variance", "همبستگی با واریانس صفر تعریف نمی‌شود.")
    return _expr_result(sp.simplify(covariance / sp.sqrt(sx2*sy2)))


def _probability_distribution(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"distribution", "parameters"}, {"at"})
    family = data["distribution"]
    params = data["parameters"]
    if not isinstance(params, dict):
        raise AdvancedMathError("invalid_parameters", "پارامترهای توزیع باید شیء JSON باشند.")
    at = parse_expr_safe(str(data["at"])) if "at" in data else None
    if family == "binomial":
        _keys(params, {"n", "p"})
        n = _strict_integer(params["n"], "n", 0, 200); p = _finite_real_numeric(parse_expr_safe(str(params["p"])), "p")
        if not 0 <= p <= 1:
            raise AdvancedMathError("invalid_binomial_parameters", "پارامترهای دوجمله‌ای معتبر نیستند.")
        mean, variance = n*p, n*p*(1-p)
        output = {"mean": sp.sstr(mean), "variance": sp.sstr(variance), "family": family}
        if at is not None:
            if at.is_integer is not True:
                raise AdvancedMathError("integer_value_required", "مقدار k در توزیع گسسته باید عدد صحیح باشد.")
            k = int(at)
            if k < 0 or k > n:
                output["pmf"] = "0"
            else:
                output["pmf"] = sp.sstr(sp.binomial(n, k)*p**k*(1-p)**(n-k))
        return output
    if family == "poisson":
        _keys(params, {"rate"})
        rate = _finite_real_numeric(parse_expr_safe(str(params["rate"])), "نرخ پواسون")
        if rate.is_positive is not True:
            raise AdvancedMathError("invalid_poisson_rate", "نرخ پواسون باید مثبت و عددی باشد.")
        output = {"mean": sp.sstr(rate), "variance": sp.sstr(rate), "family": family}
        if at is not None:
            if at.is_integer is not True:
                raise AdvancedMathError("integer_value_required", "مقدار k در توزیع گسسته باید عدد صحیح باشد.")
            k = int(at)
            output["pmf"] = sp.sstr(sp.exp(-rate)*rate**k/sp.factorial(k)) if k >= 0 else "0"
        return output
    if family == "normal":
        _keys(params, {"mean", "standard_deviation"})
        mean = _finite_real_numeric(parse_expr_safe(str(params["mean"])), "میانگین")
        sd = _finite_real_numeric(parse_expr_safe(str(params["standard_deviation"])), "انحراف معیار")
        if sd.is_positive is not True:
            raise AdvancedMathError("invalid_standard_deviation", "انحراف معیار باید مثبت و مشخص باشد.")
        output = {"mean": sp.sstr(mean), "variance": sp.sstr(sd**2), "family": family}
        if at is not None:
            z = (at-mean)/sd
            output["cdf"] = sp.sstr(sp.Rational(1,2)*(1+sp.erf(z/sp.sqrt(2))))
        return output
    if family == "uniform":
        _keys(params, {"lower", "upper"})
        lower = _finite_real_numeric(parse_expr_safe(str(params["lower"])), "کران پایین")
        upper = _finite_real_numeric(parse_expr_safe(str(params["upper"])), "کران بالا")
        if (upper-lower).is_positive is not True:
            raise AdvancedMathError("invalid_uniform_bounds", "کران بالا باید از کران پایین بزرگ‌تر باشد.")
        output = {"mean": sp.sstr((lower+upper)/2), "variance": sp.sstr((upper-lower)**2/12), "family": family}
        if at is not None:
            output["cdf"] = sp.sstr(sp.Piecewise((0, at < lower), ((at-lower)/(upper-lower), at <= upper), (1, True)))
        return output
    if family == "exponential":
        _keys(params, {"rate"})
        rate = _finite_real_numeric(parse_expr_safe(str(params["rate"])), "نرخ نمایی")
        if rate.is_positive is not True:
            raise AdvancedMathError("invalid_exponential_rate", "نرخ نمایی باید مثبت باشد.")
        output = {"mean": sp.sstr(1/rate), "variance": sp.sstr(1/rate**2), "family": family}
        if at is not None:
            output["cdf"] = sp.sstr(sp.Piecewise((0, at < 0), (1-sp.exp(-rate*at), True)))
        return output
    raise AdvancedMathError("unsupported_distribution", "این خانوادهٔ توزیع در نسخهٔ فعلی نیست.", "unsupported_scope")


def _optimization(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation == "optimization.stationary_points":
        _keys(data, {"expression", "variable"})
        expr = parse_expr_safe(data["expression"])
        variable = _var(data["variable"], [expr])
        derivative = sp.diff(expr, variable)
        points = sp.solveset(derivative, variable, domain=sp.S.Reals)
        output = []
        if isinstance(points, sp.FiniteSet):
            for point in sorted(points, key=sp.default_sort_key)[:50]:
                output.append({"point": sp.sstr(point), "value": sp.sstr(expr.subs(variable, point)), "second_derivative": sp.sstr(sp.diff(expr, variable, 2).subs(variable, point))})
        return {"stationary_points": output, "solution_set": sp.sstr(points), "classification": "not_asserted_without_sign_analysis"}
    if operation in {"optimization.minimize_interval", "optimization.maximize_interval"}:
        _keys(data, {"expression", "variable", "lower", "upper"})
        expr = parse_expr_safe(data["expression"])
        variable = _var(data["variable"], [expr])
        lower = parse_expr_safe(str(data["lower"]))
        upper = parse_expr_safe(str(data["upper"]))
        if lower.is_number is not True or upper.is_number is not True or (upper-lower).is_positive is not True:
            raise AdvancedMathError("invalid_interval", "بازه باید عددی و کران بالا بزرگ‌تر باشد.")
        derivative = sp.diff(expr, variable)
        stationary = sp.solveset(derivative, variable, domain=sp.Interval(lower, upper))
        if stationary is sp.S.EmptySet:
            stationary_points = []
        elif isinstance(stationary, sp.FiniteSet):
            stationary_points = list(stationary)
        else:
            raise AdvancedMathError("non_finite_critical_set", "مجموعهٔ نقاط بحرانی در این بازه متناهی یا قابل‌طبقه‌بندی نیست.", "unsupported_scope")
        candidates = [lower, upper, *stationary_points]
        values = [(point, sp.simplify(expr.subs(variable, point))) for point in candidates]
        if any(value.is_real is not True or value.is_number is not True for _, value in values):
            raise AdvancedMathError("non_numeric_objective", "مقدار تابع در نقاط کاندیدا عدد حقیقی مشخص نیست.")
        want_minimum = operation.endswith("minimize_interval")
        best = values[0]
        for candidate in values[1:]:
            difference = sp.simplify(candidate[1] - best[1])
            if difference == 0:
                continue
            comparison = difference.is_negative if want_minimum else difference.is_positive
            opposite = difference.is_positive if want_minimum else difference.is_negative
            if comparison is True:
                best = candidate
            elif opposite is True:
                continue
            else:
                raise AdvancedMathError("undecidable_exact_order", "مقایسهٔ دقیق مقادیر کاندیدا قطعی نیست؛ نتیجه حدس زده نمی‌شود.", "unsupported_scope")
        return {"extreme_type": "minimum" if want_minimum else "maximum", "x": sp.sstr(best[0]), "value": sp.sstr(best[1]), "candidates": [{"x": sp.sstr(x), "value": sp.sstr(v)} for x, v in values], "comparison_method": "exact_symbolic_order"}
    raise AdvancedMathError("unsupported_optimization", "عملیات بهینه‌سازی پشتیبانی نمی‌شود.", "unsupported_scope")


def _discrete_graph(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"nodes", "edges", "start", "goal"})
    nodes, edges = data["nodes"], data["edges"]
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= MAX_GRAPH_NODES or any(not isinstance(node, str) or len(node) > 40 for node in nodes) or len(set(nodes)) != len(nodes):
        raise AdvancedMathError("invalid_graph_nodes", "فهرست رأس‌های گراف معتبر نیست.")
    if not isinstance(edges, list) or len(edges) > MAX_GRAPH_EDGES:
        raise AdvancedMathError("invalid_graph_edges", "فهرست یال‌های گراف معتبر نیست.")
    node_set = set(nodes)
    if data["start"] not in node_set or data["goal"] not in node_set:
        raise AdvancedMathError("unknown_graph_node", "مبدأ یا مقصد در گراف وجود ندارد.")
    graph: dict[Any, list[tuple[Any, Fraction]]] = {node: [] for node in nodes}
    for edge in edges:
        if not isinstance(edge, list) or len(edge) not in {2, 3}:
            raise AdvancedMathError("invalid_edge", "هر یال باید [مبدأ، مقصد] یا [مبدأ، مقصد، وزن] باشد.")
        source, target = edge[0], edge[1]
        try:
            weight = Fraction(str(edge[2])) if len(edge) == 3 else Fraction(1)
        except (ValueError, ZeroDivisionError):
            raise AdvancedMathError("invalid_edge_weight", "وزن یال باید عدد گویا باشد.")
        if source not in node_set or target not in node_set or weight < 0:
            raise AdvancedMathError("invalid_edge_weight", "وزن یال باید نامنفی و رأس‌ها معتبر باشند.")
        graph[source].append((target, weight))
        graph[target].append((source, weight))
    queue = [(Fraction(0), data["start"], [data["start"]])]
    best: dict[Any, Fraction] = {}
    while queue:
        distance, node, path = heapq.heappop(queue)
        if node in best and distance >= best[node]:
            continue
        best[node] = distance
        if node == data["goal"]:
            return {"path": path, "distance": str(distance), "algorithm": "dijkstra_undirected_nonnegative"}
        for neighbor, weight in graph[node]:
            if neighbor not in best:
                heapq.heappush(queue, (distance+weight, neighbor, path+[neighbor]))
    return {"path": None, "distance": None, "algorithm": "dijkstra_undirected_nonnegative"}


def advanced_operation_catalog() -> list[dict[str, str]]:
    return [{"operation": operation, "domain": domain, "phase": phase} for operation, (domain, phase, _handler) in sorted(ADVANCED_OPERATIONS.items())]


ADVANCED_OPERATIONS: dict[str, tuple[str, str, Callable[[dict[str, Any]], dict[str, Any]]]] = {}

def _register(operation: str, domain: str, phase: str, handler: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
    ADVANCED_OPERATIONS[operation] = (domain, phase, handler)

for _op in ("simplify", "expand", "factor", "cancel", "apart"):
    _register(f"symbolic.{_op}", "symbolic_algebra", "B", lambda data, op=f"symbolic.{_op}": _symbolic(data, op))
for _op in ("solve_equation", "solve_inequality", "solve_system", "function_domain", "function_range", "evaluate_function"):
    _register(f"school.{_op}", "school_mathematics", "B", lambda data, op=f"school.{_op}": _school(data, op))
for _op in ("limit", "derivative", "integral", "series"):
    _register(f"calculus.{_op}", "calculus", "C", lambda data, op=f"calculus.{_op}": _calculus(data, op))
for _op in ("gradient", "jacobian", "hessian", "divergence", "curl", "laplacian", "double_integral", "critical_points"):
    _register(f"multivariable.{_op}", "multivariable_calculus", "C", lambda data, op=f"multivariable.{_op}": _multivariable(data, op))
_register("differential_equations.solve_linear_ode", "ordinary_differential_equations", "C", _linear_ode)
for _op in ("eigenvalues", "eigenvectors", "rank", "rref", "nullspace", "diagonalize", "characteristic_polynomial", "trace"):
    _register(f"linear_algebra.{_op}", "linear_algebra", "C", lambda data, op=f"linear_algebra.{_op}": _linear_algebra_advanced(data, op))
for _op in ("linear_regression", "covariance", "correlation"):
    _register(f"statistics.{_op}", "inferential_statistics", "C", lambda data, op=f"statistics.{_op}": _statistics_advanced(data, op))
_register("probability.distribution_summary", "probability_distributions", "C", _probability_distribution)
for _op in ("stationary_points", "minimize_interval", "maximize_interval"):
    _register(f"optimization.{_op}", "optimization", "C", lambda data, op=f"optimization.{_op}": _optimization(data, op))
_register("discrete.shortest_path", "graph_theory", "B", _discrete_graph)

# Phase D adds explicit, bounded numerical and verification kernels. These are
# deterministic algorithms; the symbolic parser remains the sole expression entry.
def _phase_d_handler(operation: str, data: dict[str, Any]) -> dict[str, Any]:
    from .phase_d import run_phase_d
    return run_phase_d(operation, data)

for _op in (
    "bisection", "newton", "simpson_integral", "trapezoid_integral",
    "rk4_ivp", "newton_system",
):
    _register(f"numerical.{_op}", "numerical_methods", "D", lambda data, op=f"numerical.{_op}": _phase_d_handler(op, data))
for _op in ("modular_power", "modular_inverse", "chinese_remainder", "divisors"):
    _register(f"number_theory.{_op}", "number_theory_advanced", "D", lambda data, op=f"number_theory.{_op}": _phase_d_handler(op, data))
_register("combinatorics.integer_partitions", "combinatorics", "D", lambda data: _phase_d_handler("combinatorics.integer_partitions", data))
for _op in ("dijkstra", "minimum_spanning_tree"):
    _register(f"graph.{_op}", "graph_theory", "D", lambda data, op=f"graph.{_op}": _phase_d_handler(op, data))
_register("logic.truth_table", "propositional_logic", "D", lambda data: _phase_d_handler("logic.truth_table", data))
for _op in ("mean_z_interval", "proportion_wilson_interval", "one_sample_z_test"):
    _register(f"statistics.{_op}", "inferential_statistics", "D", lambda data, op=f"statistics.{_op}": _phase_d_handler(op, data))
_register("proof.verify_identity", "bounded_symbolic_verification", "D", lambda data: _phase_d_handler("proof.verify_identity", data))
_register("geometry.triangle_classify", "geometry", "D", lambda data: _phase_d_handler("geometry.triangle_classify", data))


def solve_advanced_request(operation: str, data: dict[str, Any]) -> dict[str, Any] | None:
    entry = ADVANCED_OPERATIONS.get(operation)
    if entry is None:
        return None
    domain, phase, handler = entry
    try:
        if not isinstance(data, dict):
            raise AdvancedMathError("invalid_payload", "data باید شیء JSON باشد.")
        result = handler(data)
        return {
            "engine": "fahmyar_math_workbench", "engine_version": ENGINE_SUBVERSION,
            "operation": operation, "domain": domain, "phase": phase,
            "status": "solved", "result": result,
            "limitations": ["حل نمادین در دامنهٔ محدود و با سقف ورودی انجام شد؛ برای مسئله‌های پیچیده، بررسی انسانی و آزمون مستقل لازم است."],
        }
    except AdvancedMathError as exc:
        return {"engine": "fahmyar_math_workbench", "engine_version": ENGINE_SUBVERSION,
                "operation": operation, "domain": domain, "phase": phase,
                "status": exc.status, "code": exc.code, "message": exc.message}
    except Exception:
        return {"engine": "fahmyar_math_workbench", "engine_version": ENGINE_SUBVERSION,
                "operation": operation, "domain": domain, "phase": phase,
                "status": "invalid_input", "code": "safe_symbolic_operation_failure",
                "message": "این عملیات با ورودی فعلی به نتیجهٔ قابل‌تأیید نرسید؛ دامنه و قالب را بررسی کنید."}


# Phase E adds bounded advanced discrete, numerical, geometric and inferential kernels.
def _phase_e_handler(operation: str, data: dict[str, Any]) -> dict[str, Any]:
    from .phase_e import run_phase_e
    return run_phase_e(operation, data)

for _op in ("chinese_remainder_general", "euler_totient", "mobius", "miller_rabin_64"):
    _register(f"number_theory.{_op}", "advanced_number_theory", "E", lambda data, op=f"number_theory.{_op}": _phase_e_handler(op, data))
for _op in ("topological_sort", "strongly_connected_components", "maximum_flow"):
    _register(f"graph.{_op}", "advanced_graph_theory", "E", lambda data, op=f"graph.{_op}": _phase_e_handler(op, data))
for _op in ("polygon_area", "point_in_polygon"):
    _register(f"geometry.{_op}", "computational_geometry", "E", lambda data, op=f"geometry.{_op}": _phase_e_handler(op, data))
_register("numerical.adaptive_simpson_integral", "numerical_analysis", "E", lambda data: _phase_e_handler("numerical.adaptive_simpson_integral", data))
_register("numerical.linear_solve", "numerical_linear_algebra", "E", lambda data: _phase_e_handler("numerical.linear_solve", data))
for _op in ("mean_t_interval", "one_sample_t_test", "welch_t_test"):
    _register(f"statistics.{_op}", "advanced_inference", "E", lambda data, op=f"statistics.{_op}": _phase_e_handler(op, data))

# Phase F includes bounded plot sampling; all plotted points are data, never code.
def _phase_f_handler(operation: str, data: dict[str, Any]) -> dict[str, Any]:
    from .phase_f import run_phase_f
    return run_phase_f(operation, data)

_register("visualization.sample_function_2d", "mathematical_visualization", "F", lambda data: _phase_f_handler("visualization.sample_function_2d", data))
