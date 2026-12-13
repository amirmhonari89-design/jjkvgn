"""Phase D: bounded numerical, proof-checking, logic, statistics and discrete kernels.

This module deliberately has no public dynamic-code execution path. It imports the
safe symbolic parser lazily so the symbolic grammar remains the single expression
front door. Numerical answers are explicitly approximate and carry method/error data.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, InvalidOperation
from heapq import heappop, heappush
from math import comb, erfc, exp, isfinite, sqrt
from statistics import NormalDist
from typing import Any
import re


def _err(code: str, message: str, status: str = "invalid_input"):
    from .advanced_math import AdvancedMathError
    raise AdvancedMathError(code, message, status)


def _keys(data: dict[str, Any], required: set[str], optional: set[str] = frozenset()) -> None:
    if not isinstance(data, dict) or not required.issubset(data) or set(data) - required - set(optional):
        _err("invalid_fields", "فیلدهای ورودی با قرارداد این عملیات سازگار نیستند.")


def _decimal(value: Any, field: str, *, minimum: Decimal | None = None,
             maximum: Decimal | None = None) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float) or value is None or not isinstance(value, (str, int)):
        _err("invalid_number", f"{field} باید عدد صحیح یا متن عددی دقیق باشد.")
    text = str(value).strip()
    if not text or len(text) > 80:
        _err("invalid_number", f"{field} قالب عددی معتبر ندارد.")
    try:
        number = Decimal(text)
    except InvalidOperation:
        _err("invalid_number", f"{field} قالب عددی معتبر ندارد.")
    if not number.is_finite():
        _err("non_finite_number", f"{field} باید متناهی باشد.")
    if abs(number) > Decimal("1e100"):
        _err("number_too_large", f"{field} از سقف اندازهٔ عددی بیشتر است.", "unsupported_scope")
    if minimum is not None and number < minimum:
        _err("number_below_minimum", f"{field} کمتر از حد مجاز است.")
    if maximum is not None and number > maximum:
        _err("number_above_maximum", f"{field} بیشتر از حد مجاز است.")
    return number


def _integer(value: Any, field: str, minimum: int, maximum: int) -> int:
    number = _decimal(value, field)
    if number != number.to_integral_value():
        _err("integer_required", f"{field} باید عدد صحیح باشد.")
    result = int(number)
    if not minimum <= result <= maximum:
        _err("integer_out_of_range", f"{field} باید بین {minimum} و {maximum} باشد.")
    return result


def _expr(source: Any):
    from .advanced_math import parse_expr_safe
    if not isinstance(source, str):
        _err("expression_required", "عبارت باید متن باشد.")
    return parse_expr_safe(source)


def _symbol(name: Any):
    import sympy as sp
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z]", name):
        _err("invalid_variable", "نام متغیر باید یک حرف انگلیسی باشد.")
    return sp.Symbol(name, real=True)


def _eval_real(expression, substitutions: dict, field: str = "مقدار تابع") -> float:
    import sympy as sp
    try:
        # Preserve the decimal value of Python floats during substitution.
        # Direct SymPy substitution of a binary float can round large values
        # to ~15 digits and erase a small but meaningful residual through
        # catastrophic cancellation (e.g. 1e12*x - 1e24 + 1/2 at x=1e12).
        exact_substitutions = {}
        for symbol, raw_value in substitutions.items():
            if isinstance(raw_value, bool):
                _err("invalid_numeric_substitution", f"{field} به مقدار عددی معتبر نیاز دارد.")
            if isinstance(raw_value, (int, float, Decimal, str)):
                if isinstance(raw_value, float) and not isfinite(raw_value):
                    _err("non_real_or_undefined", f"{field} در این نقطه مقدار حقیقی و متناهی ندارد.", "unsupported_scope")
                exact_substitutions[symbol] = sp.Rational(str(raw_value))
            else:
                exact_substitutions[symbol] = raw_value
        value = sp.N(expression.subs(exact_substitutions), 40)
        if value.is_real is not True or value.has(sp.nan, sp.zoo, sp.oo, -sp.oo):
            _err("non_real_or_undefined", f"{field} در این نقطه مقدار حقیقی و متناهی ندارد.", "unsupported_scope")
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        _err("numeric_evaluation_failed", f"{field} در این نقطه قابل محاسبه نیست.", "unsupported_scope")
    if not isfinite(result) or abs(result) > 1e100:
        _err("numeric_overflow", f"{field} از محدودهٔ عددی خارج شده است.", "unsupported_scope")
    return result


def _numeric_root(data: dict[str, Any], operation: str) -> dict[str, Any]:
    _keys(data, {"expression", "variable", "lower", "upper"} if operation == "numerical.bisection" else {"expression", "variable", "initial"}, {"tolerance", "max_iterations"})
    import sympy as sp
    variable = _symbol(data["variable"])
    expression = _expr(data["expression"])
    if expression.free_symbols - {variable}:
        _err("unexpected_variables", "برای این حل‌گر فقط متغیر انتخاب‌شده مجاز است.")
    derivative = sp.diff(expression, variable)
    tolerance = float(_decimal(data.get("tolerance", "1e-10"), "tolerance", minimum=Decimal("1e-14"), maximum=Decimal("0.1")))
    max_iterations = _integer(data.get("max_iterations", 80), "max_iterations", 1, 120)

    if operation == "numerical.bisection":
        left = float(_decimal(data["lower"], "lower"))
        right = float(_decimal(data["upper"], "upper"))
        if not isfinite(left) or not isfinite(right) or left >= right:
            _err("invalid_interval", "بازه باید متناهی و کران پایین کوچک‌تر از کران بالا باشد.")
        f_left = _eval_real(expression, {variable: left})
        f_right = _eval_real(expression, {variable: right})
        if f_left == 0:
            return {"root_approx": format(left, ".15g"), "residual": "0", "iterations": 0, "bracket": [format(left, ".15g"), format(right, ".15g")], "method": "bisection"}
        if f_right == 0:
            return {"root_approx": format(right, ".15g"), "residual": "0", "iterations": 0, "bracket": [format(left, ".15g"), format(right, ".15g")], "method": "bisection"}
        if f_left * f_right > 0:
            _err("root_not_bracketed", "مقادیر تابع در دو سر بازه هم‌علامت‌اند؛ وجود ریشه در بازه تضمین نشده است.", "unsupported_scope")
        midpoint = left
        iterations = 0
        converged = False
        for iterations in range(1, max_iterations + 1):
            midpoint = (left + right) / 2.0
            f_mid = _eval_real(expression, {variable: midpoint})
            if abs(f_mid) <= tolerance or (right - left) / 2.0 <= tolerance:
                converged = True
                break
            if f_left * f_mid < 0:
                right, f_right = midpoint, f_mid
            else:
                left, f_left = midpoint, f_mid
        residual = _eval_real(expression, {variable: midpoint})
        if not converged:
            _err("iteration_limit", f"روش دونیم‌سازی به حد تکرار رسید؛ باقیماندهٔ نهایی {format(residual, '.6g')} است.", "unsupported_scope")
        return {"root_approx": format(midpoint, ".15g"), "residual": format(residual, ".6g"), "iterations": iterations, "bracket": [format(left, ".15g"), format(right, ".15g")], "method": "bisection", "tolerance": format(tolerance, ".3g"), "converged": True}

    x = float(_decimal(data["initial"], "initial"))
    for iteration in range(1, max_iterations + 1):
        fx = _eval_real(expression, {variable: x})
        if abs(fx) <= tolerance:
            return {"root_approx": format(x, ".15g"), "residual": format(fx, ".6g"), "iterations": iteration - 1, "method": "newton", "tolerance": format(tolerance, ".3g")}
        dfx = _eval_real(derivative, {variable: x}, "مشتق تابع")
        if abs(dfx) < 1e-14:
            _err("small_derivative", "مشتق در نقطهٔ جاری بسیار کوچک است؛ روش نیوتن متوقف شد.", "unsupported_scope")
        next_x = x - fx / dfx
        if not isfinite(next_x) or abs(next_x) > 1e12:
            _err("iteration_diverged", "تکرار نیوتن از محدودهٔ امن خارج شد.", "unsupported_scope")
        if abs(next_x - x) <= tolerance:
            x = next_x
            fx = _eval_real(expression, {variable: x})
            if abs(fx) <= tolerance:
                return {"root_approx": format(x, ".15g"), "residual": format(fx, ".6g"), "iterations": iteration, "method": "newton", "tolerance": format(tolerance, ".3g"), "converged": True}
            _err("stagnation_without_convergence", f"گام نیوتن کوچک شده اما باقیماندهٔ {format(fx, '.6g')} هنوز از تلورانس بیشتر است.", "unsupported_scope")
        x = next_x
    fx = _eval_real(expression, {variable: x})
    _err("iteration_limit", f"حداکثر تکرار رسید؛ باقیماندهٔ نهایی {format(fx, '.6g')} است.", "unsupported_scope")


def _composite_integral(expression, variable, lower: float, upper: float, n: int, method: str) -> float:
    h = (upper - lower) / n
    values = [_eval_real(expression, {variable: lower + i * h}) for i in range(n + 1)]
    if method == "simpson":
        return h / 3.0 * (values[0] + values[-1] + 4.0 * sum(values[1:-1:2]) + 2.0 * sum(values[2:-1:2]))
    return h * (0.5 * values[0] + sum(values[1:-1]) + 0.5 * values[-1])


def _numeric_integral(data: dict[str, Any], operation: str) -> dict[str, Any]:
    _keys(data, {"expression", "variable", "lower", "upper"}, {"subintervals"})
    import sympy as sp
    variable = _symbol(data["variable"])
    expression = _expr(data["expression"])
    if expression.free_symbols - {variable}:
        _err("unexpected_variables", "انتگرال‌گیر فقط یک متغیر را می‌پذیرد.")
    lower = float(_decimal(data["lower"], "lower"))
    upper = float(_decimal(data["upper"], "upper"))
    if not isfinite(lower) or not isfinite(upper) or lower == upper or abs(upper - lower) > 1e8:
        _err("invalid_interval", "کران‌ها باید متناهی، متفاوت و در بازهٔ مجاز باشند.")
    n = _integer(data.get("subintervals", 200), "subintervals", 2, 2048)
    if operation == "numerical.simpson_integral" and n % 2:
        _err("even_subintervals_required", "روش سیمپسون به تعداد بازه‌های زوج نیاز دارد.")
    method = "simpson" if operation.endswith("simpson_integral") else "trapezoid"
    coarse = _composite_integral(expression, variable, lower, upper, n, method)
    if method == "simpson" and n % 2:
        _err("even_subintervals_required", "روش سیمپسون به تعداد بازه‌های زوج نیاز دارد.")
    fine = _composite_integral(expression, variable, lower, upper, n * 2, method)
    divisor = 15.0 if method == "simpson" else 3.0
    return {"value_approx": format(fine, ".15g"), "estimated_error": format(abs(fine - coarse) / divisor, ".6g"), "method": "composite_simpson" if method == "simpson" else "composite_trapezoid", "subintervals_used": n * 2, "bounds": [format(lower, ".15g"), format(upper, ".15g")], "estimate_note": "خطای برآوردی از اختلاف شبکهٔ n و 2n است؛ کران تضمین‌شدهٔ ریاضی نیست."}


def _rk4(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"rhs", "independent", "dependent", "x0", "y0", "x_end", "steps"})
    x_symbol, y_symbol = _symbol(data["independent"]), _symbol(data["dependent"])
    if x_symbol == y_symbol:
        _err("duplicate_variables", "متغیر مستقل و وابسته باید متفاوت باشند.")
    expression = _expr(data["rhs"])
    if expression.free_symbols - {x_symbol, y_symbol}:
        _err("unexpected_variables", "طرف راست ODE فقط می‌تواند به x و y انتخابی وابسته باشد.")
    x0 = float(_decimal(data["x0"], "x0"))
    y = float(_decimal(data["y0"], "y0"))
    x_end = float(_decimal(data["x_end"], "x_end"))
    if max(abs(x0), abs(y), abs(x_end)) > 1e12:
        _err("initial_state_out_of_range", "شرایط اولیه و بازهٔ حل باید در محدودهٔ عددی امن باشند.", "unsupported_scope")
    steps = _integer(data["steps"], "steps", 1, 1200)
    h = (x_end - x0) / steps
    if abs(h) > 1e5:
        _err("step_too_large", "گام زمانی از سقف مجاز بزرگ‌تر است.")

    def f(x, yv):
        return _eval_real(expression, {x_symbol: x, y_symbol: yv}, "سمت راست معادلهٔ دیفرانسیل")

    x, trajectory = x0, []
    stride = max(1, steps // 80)
    trajectory.append([format(x, ".12g"), format(y, ".12g")])
    for i in range(1, steps + 1):
        k1 = f(x, y)
        k2 = f(x + h / 2, y + h * k1 / 2)
        k3 = f(x + h / 2, y + h * k2 / 2)
        k4 = f(x + h, y + h * k3)
        y = y + h * (k1 + 2*k2 + 2*k3 + k4) / 6
        x = x0 + i * h
        if not isfinite(y) or abs(y) > 1e12:
            _err("solution_diverged", "حل عددی ODE از محدودهٔ امن خارج شد.", "unsupported_scope")
        if i % stride == 0 or i == steps:
            trajectory.append([format(x, ".12g"), format(y, ".12g")])
    return {"x_end": format(x, ".15g"), "y_end_approx": format(y, ".15g"), "steps": steps, "method": "classical_rk4", "trajectory_sample": trajectory, "note": "روش عددی مرتبهٔ چهارم؛ نتیجه تقریبی است و با تغییر گام باید همگرایی بررسی شود."}


def _gaussian_solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    n = len(vector)
    a = [row[:] + [vector[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-13:
            _err("singular_jacobian", "ژاکوبین در نقطهٔ جاری تکین یا بدشرط است.", "unsupported_scope")
        a[col], a[pivot] = a[pivot], a[col]
        scale = a[col][col]
        for j in range(col, n + 1):
            a[col][j] /= scale
        for r in range(n):
            if r == col:
                continue
            factor = a[r][col]
            for j in range(col, n + 1):
                a[r][j] -= factor * a[col][j]
    return [a[i][n] for i in range(n)]


def _newton_system(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"equations", "variables", "initial"}, {"tolerance", "max_iterations"})
    import sympy as sp
    variables_raw = data["variables"]
    equations_raw = data["equations"]
    if not isinstance(variables_raw, list) or not isinstance(equations_raw, list) or len(variables_raw) not in {2, 3} or len(equations_raw) != len(variables_raw):
        _err("invalid_system_size", "دستگاه باید دو یا سه معادله و به همان تعداد متغیر داشته باشد.")
    variables = [_symbol(v) for v in variables_raw]
    if len(set(variables)) != len(variables):
        _err("duplicate_variables", "نام متغیرها باید یکتا باشد.")
    expressions = [_expr(item) for item in equations_raw]
    if any(expr.free_symbols - set(variables) for expr in expressions):
        _err("unexpected_variables", "عبارت‌ها دارای متغیری خارج از فهرست دستگاه هستند.")
    initial = data["initial"]
    if not isinstance(initial, dict) or set(initial) != {str(v) for v in variables}:
        _err("invalid_initial_point", "initial باید برای هر متغیر دقیقاً یک مقدار داشته باشد.")
    point = [float(_decimal(initial[str(v)], f"initial.{v}")) for v in variables]
    tolerance = float(_decimal(data.get("tolerance", "1e-9"), "tolerance", minimum=Decimal("1e-13"), maximum=Decimal("0.01")))
    max_iterations = _integer(data.get("max_iterations", 35), "max_iterations", 1, 60)
    jacobian = sp.Matrix(expressions).jacobian(variables)
    for iteration in range(max_iterations + 1):
        subs = dict(zip(variables, point))
        residuals = [_eval_real(expr, subs, "معادلهٔ دستگاه") for expr in expressions]
        norm = max(abs(v) for v in residuals)
        if norm <= tolerance:
            return {"solution_approx": {str(v): format(point[i], ".15g") for i, v in enumerate(variables)}, "residual_inf_norm": format(norm, ".6g"), "iterations": iteration, "method": "damped_newton_full_step"}
        if iteration == max_iterations:
            break
        jac = [[_eval_real(jacobian[i, j], subs, "ژاکوبین") for j in range(len(variables))] for i in range(len(variables))]
        delta = _gaussian_solve(jac, residuals)
        # Bounded backtracking prevents a single Newton step from escaping the local basin.
        accepted = False
        factor = 1.0
        for _ in range(10):
            candidate = [point[i] - factor * delta[i] for i in range(len(point))]
            if all(isfinite(v) and abs(v) <= 1e10 for v in candidate):
                cand_subs = dict(zip(variables, candidate))
                try:
                    cand_norm = max(abs(_eval_real(expr, cand_subs)) for expr in expressions)
                except Exception:
                    cand_norm = float("inf")
                if cand_norm < norm:
                    point, accepted = candidate, True
                    break
            factor *= 0.5
        if not accepted:
            _err("newton_no_descent", "گام امنی برای کاهش باقیمانده پیدا نشد؛ روش متوقف شد.", "unsupported_scope")
    _err("iteration_limit", "روش نیوتن دستگاه به حد تکرار رسید و همگرایی تأیید نشد.", "unsupported_scope")


def _number_theory(data: dict[str, Any], operation: str) -> dict[str, Any]:
    from math import gcd, prod
    if operation == "number_theory.modular_power":
        _keys(data, {"base", "exponent", "modulus"})
        base = _integer(data["base"], "base", -(10**100), 10**100)
        exponent = _integer(data["exponent"], "exponent", 0, 10**7)
        modulus = _integer(data["modulus"], "modulus", 1, 10**100)
        return {"value": str(pow(base, exponent, modulus)), "algorithm": "binary_modular_exponentiation"}
    if operation == "number_theory.modular_inverse":
        _keys(data, {"value", "modulus"})
        value = _integer(data["value"], "value", -(10**100), 10**100)
        modulus = _integer(data["modulus"], "modulus", 2, 10**100)
        if gcd(value, modulus) != 1:
            _err("inverse_not_exists", "وارون پیمانه‌ای وجود ندارد؛ ب.م.م مقدار و پیمانه باید ۱ باشد.", "unsupported_scope")
        return {"inverse": str(pow(value, -1, modulus)), "verification": "(value * inverse) mod modulus = 1"}
    if operation == "number_theory.chinese_remainder":
        _keys(data, {"remainders", "moduli"})
        residues, moduli = data["remainders"], data["moduli"]
        if not isinstance(residues, list) or not isinstance(moduli, list) or len(residues) != len(moduli) or not 2 <= len(residues) <= 8:
            _err("invalid_congruence_system", "سامانه باید ۲ تا ۸ هم‌نهشتی هم‌اندازه داشته باشد.")
        a = [_integer(v, "remainder", -(10**20), 10**20) for v in residues]
        m = [_integer(v, "modulus", 2, 10**20) for v in moduli]
        for i in range(len(m)):
            if any(gcd(m[i], m[j]) != 1 for j in range(i)):
                _err("non_coprime_moduli", "این نسخه فقط پیمانه‌های دوبه‌دو نسبت‌به‌هم اول را می‌پذیرد.", "unsupported_scope")
        total = prod(m)
        x = sum(a_i * (total // m_i) * pow(total // m_i, -1, m_i) for a_i, m_i in zip(a, m)) % total
        return {"least_nonnegative_solution": str(x), "combined_modulus": str(total), "verified_residues": [str(x % mi) for mi in m], "method": "chinese_remainder_pairwise_coprime"}
    if operation == "number_theory.divisors":
        _keys(data, {"value"})
        value = _integer(data["value"], "value", 1, 10**12)
        small, large = [], []
        for d in range(1, int(sqrt(value)) + 1):
            if value % d == 0:
                small.append(d)
                if d * d != value:
                    large.append(value // d)
            if len(small) + len(large) > 20000:
                _err("too_many_divisors", "تعداد مقسوم‌علیه‌ها از سقف نمایش بیشتر است.", "unsupported_scope")
        divisors = small + list(reversed(large))
        return {"count": len(divisors), "divisors": [str(v) for v in divisors]}
    if operation == "combinatorics.integer_partitions":
        _keys(data, {"n"})
        n = _integer(data["n"], "n", 0, 500)
        dp = [0] * (n + 1)
        dp[0] = 1
        for part in range(1, n + 1):
            for total in range(part, n + 1):
                dp[total] += dp[total - part]
        return {"partition_count": str(dp[n]), "n": n, "method": "integer_partition_dynamic_programming"}
    _err("unsupported_operation", "عملیات نظریهٔ اعداد در این نسخه موجود نیست.", "unsupported_scope")


def _graph(data: dict[str, Any], operation: str) -> dict[str, Any]:
    _keys(data, {"nodes", "edges", "start", "goal"} if operation == "graph.dijkstra" else {"nodes", "edges"})
    nodes, edges = data["nodes"], data["edges"]
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= 60:
        _err("invalid_graph_nodes", "فهرست گره‌ها باید ۱ تا ۶۰ شناسه داشته باشد.")
    if any(not isinstance(n, str) or not n or len(n) > 40 for n in nodes) or len(set(nodes)) != len(nodes):
        _err("invalid_graph_nodes", "فهرست گره‌ها باید شناسه‌های متنی کوتاه و یکتا داشته باشد.")
    if not isinstance(edges, list) or len(edges) > 240:
        _err("invalid_graph_edges", "گراف حداکثر ۲۴۰ یال می‌پذیرد.")
    index = {name: i for i, name in enumerate(nodes)}
    parsed = []
    for edge in edges:
        if (not isinstance(edge, list) or len(edge) != 3
                or not isinstance(edge[0], str) or not isinstance(edge[1], str)
                or edge[0] not in index or edge[1] not in index):
            _err("invalid_graph_edge", "هر یال باید [مبدأ، مقصد، وزن] معتبر باشد.")
        weight = _decimal(edge[2], "edge.weight", minimum=Decimal("0"), maximum=Decimal("1e12"))
        parsed.append((edge[0], edge[1], float(weight)))
    if operation == "graph.dijkstra":
        _keys(data, {"nodes", "edges", "start", "goal"})
        if data["start"] not in index or data["goal"] not in index:
            _err("unknown_graph_node", "مبدأ و مقصد باید در فهرست گره‌ها باشند.")
        adjacency = defaultdict(list)
        for a, b, w in parsed:
            adjacency[a].append((b, w))
        queue, best, previous = [(0.0, data["start"])], {data["start"]: 0.0}, {}
        while queue:
            distance, node = heappop(queue)
            if distance != best.get(node):
                continue
            if node == data["goal"]:
                path = [node]
                while node in previous:
                    node = previous[node]
                    path.append(node)
                path.reverse()
                return {"path": path, "distance": format(distance, ".15g"), "directed": True, "algorithm": "dijkstra_nonnegative"}
            for neighbor, weight in adjacency[node]:
                candidate = distance + weight
                if candidate < best.get(neighbor, float("inf")):
                    best[neighbor] = candidate
                    previous[neighbor] = node
                    heappush(queue, (candidate, neighbor))
        return {"path": None, "distance": None, "directed": True, "algorithm": "dijkstra_nonnegative"}
    # Kruskal minimum spanning forest, treating every edge as undirected.
    parent = {node: node for node in nodes}
    rank = {node: 0 for node in nodes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    chosen, total = [], 0.0
    for a, b, weight in sorted(parsed, key=lambda e: (e[2], e[0], e[1])):
        ra, rb = find(a), find(b)
        if ra == rb:
            continue
        if rank[ra] < rank[rb]:
            ra, rb = rb, ra
        parent[rb] = ra
        if rank[ra] == rank[rb]:
            rank[ra] += 1
        chosen.append([a, b, format(weight, ".15g")])
        total += weight
    components = len({find(n) for n in nodes})
    return {"edges": chosen, "total_weight": format(total, ".15g"), "connected": components == 1, "components": components, "algorithm": "kruskal_minimum_spanning_forest"}


class _LogicParser:
    TOKENS = re.compile(r"\s*(<->|->|[!~&|^()]|[A-Za-z][A-Za-z0-9_]*)")
    PRECEDENCE = {"<->": 1, "->": 2, "|": 3, "^": 4, "&": 5}

    def __init__(self, source: str):
        if not isinstance(source, str) or not source.strip() or len(source) > 240:
            _err("invalid_logic_expression", "فرمول منطقی باید متنی و حداکثر ۲۴۰ نویسه باشد.")
        source = source.strip()
        self.tokens, pos = [], 0
        while pos < len(source):
            match = self.TOKENS.match(source, pos)
            if not match:
                _err("invalid_logic_token", "نماد ناشناخته در فرمول منطقی وجود دارد.")
            self.tokens.append(match.group(1))
            pos = match.end()
            if len(self.tokens) > 80:
                _err("logic_expression_too_large", "تعداد نمادهای فرمول منطقی از سقف بیشتر است.")
        self.i = 0
        self.variables = set(t for t in self.tokens if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", t))
        if len(self.variables) > 8:
            _err("too_many_logic_variables", "جدول ارزش حداکثر ۸ متغیر می‌پذیرد.", "unsupported_scope")

    def parse(self):
        node = self.expression(0)
        if self.i != len(self.tokens):
            _err("logic_syntax_error", "فرمول منطقی از نظر نحوی کامل نیست.")
        return node

    def expression(self, minimum):
        if self.i >= len(self.tokens):
            _err("logic_missing_operand", "عملوند منطقی جا افتاده است.")
        token = self.tokens[self.i]
        self.i += 1
        if token in {"!", "~"}:
            left = ("not", self.expression(6))
        elif token == "(":
            left = self.expression(0)
            if self.i >= len(self.tokens) or self.tokens[self.i] != ")":
                _err("logic_unbalanced_parentheses", "پرانتزهای فرمول منطقی متوازن نیستند.")
            self.i += 1
        elif re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", token):
            left = ("var", token)
        else:
            _err("logic_unexpected_operator", "جایگاه عملگر منطقی معتبر نیست.")
        while self.i < len(self.tokens):
            op = self.tokens[self.i]
            prec = self.PRECEDENCE.get(op, -1)
            if prec < minimum:
                break
            self.i += 1
            right = self.expression(prec + (0 if op == "->" else 1))
            left = (op, left, right)
        return left


def _logic_eval(node, values):
    op = node[0]
    if op == "var":
        return values[node[1]]
    if op == "not":
        return not _logic_eval(node[1], values)
    a, b = _logic_eval(node[1], values), _logic_eval(node[2], values)
    return {"&": lambda: a and b, "|": lambda: a or b, "^": lambda: a != b,
            "->": lambda: (not a) or b, "<->": lambda: a == b}[op]()


def _truth_table(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"expression"})
    parser = _LogicParser(data["expression"])
    ast = parser.parse()
    variables = sorted(parser.variables)
    rows = []
    for mask in range(1 << len(variables)):
        values = {name: bool(mask & (1 << (len(variables) - 1 - index))) for index, name in enumerate(variables)}
        rows.append({**values, "result": _logic_eval(ast, values)})
    outputs = [row["result"] for row in rows]
    return {"variables": variables, "rows": rows, "tautology": all(outputs), "contradiction": not any(outputs), "satisfiable": any(outputs), "row_count": len(rows), "operator_precedence": "! > & > ^ > | > -> > <->"}


def _statistics(data: dict[str, Any], operation: str) -> dict[str, Any]:
    if operation == "statistics.mean_z_interval":
        _keys(data, {"sample_mean", "population_sigma", "sample_size", "confidence"})
        mean = float(_decimal(data["sample_mean"], "sample_mean"))
        sigma = _decimal(data["population_sigma"], "population_sigma", minimum=Decimal("0"))
        n = _integer(data["sample_size"], "sample_size", 1, 10**9)
        confidence = float(_decimal(data["confidence"], "confidence"))
        if confidence not in {0.90, 0.95, 0.99}:
            _err("unsupported_confidence", "این نسخه سطح اطمینان ۰٫۹۰، ۰٫۹۵ یا ۰٫۹۹ را می‌پذیرد.", "unsupported_scope")
        if sigma == 0:
            return {"lower": format(mean, ".15g"), "upper": format(mean, ".15g"), "margin_of_error": "0", "z_critical": "0", "confidence": confidence, "note": "انحراف معیار جامعه صفر است."}
        z = NormalDist().inv_cdf((1 + confidence) / 2)
        margin = z * float(sigma) / sqrt(n)
        return {"lower": format(mean - margin, ".15g"), "upper": format(mean + margin, ".15g"), "margin_of_error": format(margin, ".15g"), "z_critical": format(z, ".12g"), "confidence": confidence, "method": "two_sided_z_interval_known_population_sigma", "assumptions": ["نمونه‌گیری مستقل و تصادفی", "انحراف معیار جامعه معلوم است", "توزیع جامعه نرمال یا حجم نمونه برای تقریب مناسب است"]}
    if operation == "statistics.proportion_wilson_interval":
        _keys(data, {"successes", "sample_size", "confidence"})
        n = _integer(data["sample_size"], "sample_size", 1, 10**9)
        k = _integer(data["successes"], "successes", 0, n)
        confidence = float(_decimal(data["confidence"], "confidence"))
        if confidence not in {0.90, 0.95, 0.99}:
            _err("unsupported_confidence", "این نسخه سطح اطمینان ۰٫۹۰، ۰٫۹۵ یا ۰٫۹۹ را می‌پذیرد.", "unsupported_scope")
        z = NormalDist().inv_cdf((1 + confidence) / 2)
        p = k / n
        z2 = z * z
        denominator = 1 + z2 / n
        center = (p + z2 / (2*n)) / denominator
        half = z * sqrt((p*(1-p)/n) + z2/(4*n*n)) / denominator
        return {"lower": format(max(0.0, center-half), ".15g"), "upper": format(min(1.0, center+half), ".15g"), "sample_proportion": format(p, ".15g"), "z_critical": format(z, ".12g"), "confidence": confidence, "method": "wilson_score_interval"}
    if operation == "statistics.one_sample_z_test":
        _keys(data, {"sample_mean", "hypothesized_mean", "population_sigma", "sample_size", "alternative"})
        mean = float(_decimal(data["sample_mean"], "sample_mean"))
        mu0 = float(_decimal(data["hypothesized_mean"], "hypothesized_mean"))
        sigma = float(_decimal(data["population_sigma"], "population_sigma", minimum=Decimal("1e-100")))
        n = _integer(data["sample_size"], "sample_size", 1, 10**9)
        alternative = data["alternative"]
        if alternative not in {"two-sided", "greater", "less"}:
            _err("invalid_alternative", "alternative باید two-sided، greater یا less باشد.")
        z = (mean - mu0) / (sigma / sqrt(n))
        if alternative == "two-sided":
            p = erfc(abs(z) / sqrt(2))
        elif alternative == "greater":
            p = 0.5 * erfc(z / sqrt(2))
        else:
            p = 0.5 * erfc(-z / sqrt(2))
        return {"z_statistic": format(z, ".15g"), "p_value_approx": format(min(1.0, max(0.0, p)), ".15g"), "alternative": alternative, "method": "one_sample_z_test_known_population_sigma", "warning": "تفسیر آماری به طراحی نمونه‌گیری و مفروضات توزیع وابسته است؛ p-value احتمال فرض صفر نیست."}
    _err("unsupported_operation", "عملیات آماری در این نسخه موجود نیست.", "unsupported_scope")


def _verify_identity(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"left", "right"})
    import sympy as sp
    left, right = _expr(data["left"]), _expr(data["right"])
    residual = sp.simplify(sp.together(left - right))
    verified = residual == 0 or residual.equals(0) is True
    return {"verified": bool(verified), "residual": sp.sstr(residual), "method": "symbolic_simplification_of_difference", "scope": "identity on the common natural domain", "limitations": ["این بررسی اثبات‌گر صوری عمومی نیست.", "شرایط دامنه و نقاط حذف‌شدهٔ عبارت‌ها باید جداگانه بررسی شوند.", "نتیجهٔ false فقط نشان می‌دهد اختلاف در ساده‌سازی صفر نشده است و به‌تنهایی ضدنمونه تولید نمی‌کند."]}


def _triangle(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"sides"})
    sides = data["sides"]
    if not isinstance(sides, list) or len(sides) != 3:
        _err("three_sides_required", "دقیقاً سه ضلع وارد کنید.")
    from decimal import localcontext
    exact_sides = sorted(_decimal(v, "side", minimum=Decimal("1e-100"), maximum=Decimal("1e100")) for v in sides)
    a_exact, b_exact, c_exact = exact_sides
    with localcontext() as context:
        context.prec = 220
        if a_exact + b_exact <= c_exact:
            _err("not_a_triangle", "این سه مقدار نامساوی مثلث را برآورده نمی‌کنند.")
        side_type = "equilateral" if a_exact == c_exact else "isosceles" if a_exact == b_exact or b_exact == c_exact else "scalene"
        compare = a_exact*a_exact + b_exact*b_exact - c_exact*c_exact
        angle_type = "right" if compare == 0 else "acute" if compare > 0 else "obtuse"
        perimeter = a_exact + b_exact + c_exact
    a, b, c = (float(v) for v in exact_sides)
    scale = max(a, b, c)
    scaled_a, scaled_b, scaled_c = a/scale, b/scale, c/scale
    scaled_semiperimeter = (scaled_a+scaled_b+scaled_c)/2
    scaled_area = sqrt(max(0.0, scaled_semiperimeter*(scaled_semiperimeter-scaled_a)*(scaled_semiperimeter-scaled_b)*(scaled_semiperimeter-scaled_c)))
    area = (scale * scale) * scaled_area
    return {"side_classification": side_type, "angle_classification": angle_type, "perimeter": format(float(perimeter), ".15g"), "area_approx": format(area, ".15g"), "sorted_sides": [format(v, ".15g") for v in (a,b,c)], "method": "exact_decimal_triangle_classification_and_heron_area_approximation"}


def run_phase_d(operation: str, data: dict[str, Any]) -> dict[str, Any]:
    """Execute one explicitly registered Phase D operation."""
    if operation in {"numerical.bisection", "numerical.newton"}:
        return _numeric_root(data, operation)
    if operation in {"numerical.simpson_integral", "numerical.trapezoid_integral"}:
        return _numeric_integral(data, operation)
    if operation == "numerical.rk4_ivp":
        return _rk4(data)
    if operation == "numerical.newton_system":
        return _newton_system(data)
    if operation in {"number_theory.modular_power", "number_theory.modular_inverse", "number_theory.chinese_remainder", "number_theory.divisors", "combinatorics.integer_partitions"}:
        return _number_theory(data, operation)
    if operation in {"graph.dijkstra", "graph.minimum_spanning_tree"}:
        return _graph(data, operation)
    if operation == "logic.truth_table":
        return _truth_table(data)
    if operation in {"statistics.mean_z_interval", "statistics.proportion_wilson_interval", "statistics.one_sample_z_test"}:
        return _statistics(data, operation)
    if operation == "proof.verify_identity":
        return _verify_identity(data)
    if operation == "geometry.triangle_classify":
        return _triangle(data)
    _err("unsupported_operation", "عملیات فاز D در این نسخه ثبت نشده است.", "unsupported_scope")
