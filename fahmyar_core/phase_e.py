"""Phase E: bounded advanced discrete mathematics, numerical analysis and inference.

Every operation is finite, explicit and fail-closed. No user-supplied code is run.
"""
from __future__ import annotations

from collections import defaultdict, deque
from decimal import Decimal
from math import gcd, isfinite, sqrt
from statistics import mean, variance
from typing import Any


def _err(code: str, message: str, status: str = "invalid_input"):
    from .advanced_math import AdvancedMathError
    raise AdvancedMathError(code, message, status)


def _keys(data: dict[str, Any], required: set[str], optional: set[str] = frozenset()) -> None:
    if not isinstance(data, dict) or not required.issubset(data) or set(data) - required - optional:
        _err("invalid_fields", "فیلدهای ورودی با قرارداد این عملیات سازگار نیستند.")


_DIGIT_TRANSLATION = str.maketrans({
    **{chr(0x06F0+i): str(i) for i in range(10)},
    **{chr(0x0660+i): str(i) for i in range(10)},
})


def _int(value: Any, field: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        _err("integer_required", f"{field} باید عدد صحیح باشد.")
    try:
        text = str(value).translate(_DIGIT_TRANSLATION).strip()
        if not text or len(text) > 40 or any(c in text for c in ".eE"):
            raise ValueError
        out = int(text)
    except (TypeError, ValueError):
        _err("integer_required", f"{field} باید عدد صحیح باشد.")
    if not minimum <= out <= maximum:
        _err("integer_out_of_range", f"{field} باید بین {minimum} و {maximum} باشد.")
    return out


def _number(value: Any, field: str, *, abs_limit: Decimal = Decimal("1e100")) -> float:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        _err("invalid_number", f"{field} باید عددی متناهی باشد.")
    try:
        d = Decimal(str(value).translate(_DIGIT_TRANSLATION).strip())
    except Exception:
        _err("invalid_number", f"{field} قالب عددی معتبر ندارد.")
    if not d.is_finite() or abs(d) > abs_limit:
        _err("invalid_number", f"{field} باید عددی متناهی و در محدوده باشد.")
    result = float(d)
    if not isfinite(result):
        _err("invalid_number", f"{field} خارج از محدودهٔ عددی است.")
    return result


def _real_bound(value: Any, field: str) -> float:
    from .advanced_math import parse_expr_safe
    from .phase_d import _eval_real
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        _err("invalid_number", f"{field} باید یک مقدار حقیقی عددی باشد.")
    try:
        expression = parse_expr_safe(str(value))
    except Exception:
        _err("invalid_number", f"{field} عبارت عددی معتبر ندارد.")
    if expression.free_symbols:
        _err("bound_must_be_constant", f"{field} نباید متغیر آزاد داشته باشد.")
    return _eval_real(expression, {}, field)


def _list(value: Any, field: str, minimum: int, maximum: int) -> list:
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        _err("invalid_list", f"{field} باید فهرستی با {minimum} تا {maximum} عضو باشد.")
    return value


def _node_id(value: Any) -> str | int:
    if isinstance(value, bool) or not isinstance(value, (str, int)) or (isinstance(value, str) and (not value or len(value) > 48)):
        _err("invalid_node_id", "شناسهٔ هر گره باید رشته یا عدد صحیح کوتاه باشد.")
    return value


def _general_crt(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data, {"remainders", "moduli"})
    residues = _list(data["remainders"], "remainders", 1, 16)
    moduli = _list(data["moduli"], "moduli", 1, 16)
    if len(residues) != len(moduli):
        _err("length_mismatch", "تعداد باقی‌مانده‌ها و پیمانه‌ها باید برابر باشد.")
    x, modulus = 0, 1
    steps = []
    for i, (raw_a, raw_n) in enumerate(zip(residues, moduli)):
        a = _int(raw_a, f"remainders[{i}]", -(10**18), 10**18)
        n = _int(raw_n, f"moduli[{i}]", 1, 10**18)
        g = gcd(modulus, n)
        diff = a - x
        if diff % g:
            return {
                "consistent": False,
                "solution": None,
                "combined_modulus": None,
                "conflict_index": i,
                "gcd_previous_modulus_current": g,
                "reason": "باقی‌مانده‌ها با شرط gcd سازگار نیستند؛ دستگاه جواب مشترک ندارد.",
                "method": "generalized_chinese_remainder_theorem",
            }
        reduced_n = n // g
        if reduced_n == 1:
            multiplier = 0
        else:
            inverse = pow((modulus // g) % reduced_n, -1, reduced_n)
            multiplier = ((diff // g) * inverse) % reduced_n
        x = (x + modulus * multiplier) % (modulus * reduced_n)
        modulus *= reduced_n
        steps.append({"index": i, "gcd": g, "solution_after_step": x, "modulus_after_step": modulus})
    return {"consistent": True, "solution": x, "combined_modulus": modulus, "steps": steps,
            "interpretation": "تمام جواب‌ها برابر solution به پیمانهٔ combined_modulus هستند.",
            "method": "generalized_chinese_remainder_theorem"}


def _factorize(n: int) -> list[tuple[int, int]]:
    factors: list[tuple[int, int]] = []
    count = 0
    p = 2
    while p * p <= n:
        count += 1
        if count > 1_000_100:
            _err("factorization_budget_exceeded", "بودجهٔ محاسبهٔ تجزیه تمام شد.", "unsupported_scope")
        if n % p == 0:
            e = 0
            while n % p == 0:
                n //= p
                e += 1
            factors.append((p, e))
        p = 3 if p == 2 else p + 2
    if n > 1:
        factors.append((n, 1))
    return factors


def _number_theory(operation: str, data: dict[str, Any]) -> dict[str, Any]:
    if operation == "number_theory.euler_totient":
        _keys(data, {"n"})
        n = _int(data["n"], "n", 1, 10**12)
        factors = _factorize(n)
        phi = n
        for p, _ in factors:
            phi = phi // p * (p - 1)
        return {"n": n, "phi": phi, "prime_factorization": [{"prime": p, "exponent": e} for p, e in factors],
                "method": "euler_product_formula"}
    if operation == "number_theory.mobius":
        _keys(data, {"n"})
        n = _int(data["n"], "n", 1, 10**12)
        factors = _factorize(n)
        square_free = all(e == 1 for _, e in factors)
        value = 0 if not square_free else (-1) ** len(factors)
        return {"n": n, "mobius": value, "prime_factorization": [{"prime": p, "exponent": e} for p, e in factors],
                "method": "mobius_from_prime_factorization"}
    if operation == "number_theory.miller_rabin_64":
        _keys(data, {"n"})
        n = _int(data["n"], "n", 0, 2**64 - 1)
        if n < 2:
            return {"n": n, "is_prime": False, "deterministic_for_domain": True, "method": "deterministic_miller_rabin_64"}
        small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
        for p in small_primes:
            if n == p:
                return {"n": n, "is_prime": True, "deterministic_for_domain": True, "method": "deterministic_miller_rabin_64"}
            if n % p == 0:
                return {"n": n, "is_prime": False, "deterministic_for_domain": True, "method": "deterministic_miller_rabin_64"}
        d, s = n - 1, 0
        while d % 2 == 0:
            d //= 2
            s += 1
        bases = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)
        for base in bases:
            a = base % n
            if a in (0, 1):
                continue
            x = pow(a, d, n)
            if x in (1, n - 1):
                continue
            for _ in range(s - 1):
                x = (x * x) % n
                if x == n - 1:
                    break
            else:
                return {"n": n, "is_prime": False, "deterministic_for_domain": True,
                        "witness_base": base, "method": "deterministic_miller_rabin_64"}
        return {"n": n, "is_prime": True, "deterministic_for_domain": True, "method": "deterministic_miller_rabin_64"}
    _err("unsupported_operation", "عملیات نظریهٔ اعداد فاز E ثبت نشده است.", "unsupported_scope")


def _prepare_graph(data: dict[str, Any], *, max_nodes: int = 100, max_edges: int = 500, allow_terminals: bool = False):
    _keys(data, {"nodes", "edges"}, {"source", "sink"} if allow_terminals else set())
    nodes = [_node_id(n) for n in _list(data["nodes"], "nodes", 1, max_nodes)]
    if len(set(nodes)) != len(nodes):
        _err("duplicate_nodes", "شناسهٔ گره‌ها باید یکتا باشد.")
    node_set = set(nodes)
    edges = _list(data["edges"], "edges", 0, max_edges)
    parsed = []
    for i, edge in enumerate(edges):
        if not isinstance(edge, list) or len(edge) != 3:
            _err("invalid_edge", f"یال شمارهٔ {i} باید [مبدأ، مقصد، وزن/ظرفیت] باشد.")
        u, v = _node_id(edge[0]), _node_id(edge[1])
        if u not in node_set or v not in node_set:
            _err("unknown_graph_node", "هر دو سر یال باید در فهرست گره‌ها باشند.")
        w = _int(edge[2], f"edges[{i}].weight", 0, 10**12)
        parsed.append((u, v, w))
    return nodes, parsed


def _graph(operation: str, data: dict[str, Any]) -> dict[str, Any]:
    nodes, edges = _prepare_graph(data, allow_terminals=(operation == "graph.maximum_flow"))
    if operation == "graph.topological_sort":
        outgoing = {n: [] for n in nodes}
        indegree = {n: 0 for n in nodes}
        for u, v, _ in edges:
            outgoing[u].append(v)
            indegree[v] += 1
        queue = deque(n for n in nodes if indegree[n] == 0)
        order = []
        while queue:
            u = queue.popleft()
            order.append(u)
            for v in outgoing[u]:
                indegree[v] -= 1
                if indegree[v] == 0:
                    queue.append(v)
        if len(order) != len(nodes):
            return {"acyclic": False, "topological_order": None,
                    "nodes_in_or_downstream_of_cycle": [n for n in nodes if indegree[n] > 0],
                    "method": "kahn_topological_sort"}
        return {"acyclic": True, "topological_order": order, "method": "kahn_topological_sort"}

    if operation == "graph.strongly_connected_components":
        out = {n: [] for n in nodes}
        rev = {n: [] for n in nodes}
        for u, v, _ in edges:
            out[u].append(v)
            rev[v].append(u)
        visited, finish = set(), []
        for start in nodes:
            if start in visited:
                continue
            stack = [(start, False)]
            while stack:
                node, expanded = stack.pop()
                if expanded:
                    finish.append(node)
                    continue
                if node in visited:
                    continue
                visited.add(node)
                stack.append((node, True))
                for nxt in reversed(out[node]):
                    if nxt not in visited:
                        stack.append((nxt, False))
        visited.clear()
        components = []
        for start in reversed(finish):
            if start in visited:
                continue
            component, stack = [], [start]
            visited.add(start)
            while stack:
                node = stack.pop()
                component.append(node)
                for nxt in rev[node]:
                    if nxt not in visited:
                        visited.add(nxt)
                        stack.append(nxt)
            components.append(component)
        return {"components": components, "component_count": len(components), "method": "kosaraju_two_pass_dfs"}

    if operation == "graph.maximum_flow":
        _keys(data, {"nodes", "edges", "source", "sink"})
        source, sink = _node_id(data["source"]), _node_id(data["sink"])
        if source not in set(nodes) or sink not in set(nodes) or source == sink:
            _err("invalid_flow_terminals", "مبدأ و مقصد جریان باید گره‌های متفاوت و معتبر باشند.")
        # Residual adjacency entries: [to, residual_capacity, reverse_index].
        residual = {n: [] for n in nodes}
        for u, v, capacity in edges:
            if u == v:
                continue
            forward = [v, capacity, len(residual[v])]
            backward = [u, 0, len(residual[u])]
            residual[u].append(forward)
            residual[v].append(backward)
        flow = 0
        while True:
            level = {n: -1 for n in nodes}
            level[source] = 0
            q = deque([source])
            while q:
                u = q.popleft()
                for v, cap, _ in residual[u]:
                    if cap > 0 and level[v] < 0:
                        level[v] = level[u] + 1
                        q.append(v)
            if level[sink] < 0:
                break
            cursor = {n: 0 for n in nodes}
            def send(u, pushed):
                if u == sink or pushed == 0:
                    return pushed
                while cursor[u] < len(residual[u]):
                    edge = residual[u][cursor[u]]
                    v, cap, rev = edge
                    if cap > 0 and level[v] == level[u] + 1:
                        sent = send(v, min(pushed, cap))
                        if sent:
                            edge[1] -= sent
                            residual[v][rev][1] += sent
                            return sent
                    cursor[u] += 1
                return 0
            while True:
                pushed = send(source, 10**30)
                if not pushed:
                    break
                flow += pushed
                if flow > 10**30:
                    _err("flow_overflow", "مقدار جریان از سقف مجاز عبور کرد.", "unsupported_scope")
        reachable = {source}
        q = deque([source])
        while q:
            u = q.popleft()
            for v, cap, _ in residual[u]:
                if cap > 0 and v not in reachable:
                    reachable.add(v)
                    q.append(v)
        cut = [{"from": u, "to": v, "capacity": c} for u, v, c in edges if u in reachable and v not in reachable]
        return {"max_flow": flow, "min_cut_source_side": [n for n in nodes if n in reachable],
                "min_cut_edges": cut, "method": "dinic_maximum_flow", "capacity_semantics": "directed_nonnegative_integer"}

    _err("unsupported_operation", "عملیات گراف فاز E ثبت نشده است.", "unsupported_scope")


def _orientation(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _decimal_point(raw: Any, label: str) -> tuple[Decimal, Decimal]:
    if not isinstance(raw, list) or len(raw) != 2:
        _err("invalid_point", f"{label} باید یک جفت مختصات باشد.")
    coords=[]
    for i, item in enumerate(raw):
        if isinstance(item, bool) or not isinstance(item, (str, int)):
            _err("invalid_coordinate", f"مختصهٔ {label}[{i}] معتبر نیست.")
        try: d=Decimal(str(item).translate(_DIGIT_TRANSLATION))
        except Exception: _err("invalid_coordinate", f"مختصهٔ {label}[{i}] معتبر نیست.")
        if not d.is_finite() or abs(d)>Decimal("1e50"):
            _err("invalid_coordinate", f"مختصهٔ {label}[{i}] خارج از محدوده است.")
        coords.append(d)
    return coords[0], coords[1]


def _polygon_vertices(data: dict[str, Any], *, allow_point: bool = False):
    _keys(data, {"vertices"}, {"point"} if allow_point else set())
    raw=_list(data["vertices"], "vertices", 3, 150)
    vertices=[_decimal_point(p, f"vertices[{i}]") for i,p in enumerate(raw)]
    if len(set(vertices)) < 3:
        _err("degenerate_polygon", "چندضلعی باید دست‌کم سه رأس متمایز داشته باشد.")
    if vertices[0] == vertices[-1]:
        vertices=vertices[:-1]
    n=len(vertices)
    if n<3 or len(set(vertices))!=n:
        _err("degenerate_polygon", "رأس‌ها باید یکتا باشند؛ رأس آغاز را دوباره در انتها وارد نکنید.")
    # Reject self-intersections; adjacent edges may only share their common endpoint.
    def on_segment(a,b,p):
        return _orientation(a,b,p)==0 and min(a[0],b[0])<=p[0]<=max(a[0],b[0]) and min(a[1],b[1])<=p[1]<=max(a[1],b[1])
    def intersects(a,b,c,d):
        o1,o2,o3,o4=_orientation(a,b,c),_orientation(a,b,d),_orientation(c,d,a),_orientation(c,d,b)
        if ((o1>0 and o2<0 or o1<0 and o2>0) and (o3>0 and o4<0 or o3<0 and o4>0)):
            return True
        return any((o==0 and on_segment(x,y,p)) for o,x,y,p in [(o1,a,b,c),(o2,a,b,d),(o3,c,d,a),(o4,c,d,b)])
    for i in range(n):
        a,b=vertices[i],vertices[(i+1)%n]
        for j in range(i+1,n):
            # Neighbouring edges and first/last pair share endpoints by design.
            if j==i or j==(i+1)%n or (j+1)%n==i:
                continue
            c,d=vertices[j],vertices[(j+1)%n]
            if intersects(a,b,c,d):
                _err("self_intersecting_polygon", "چندضلعی خودمتقاطع است؛ این عملیات فقط چندضلعی ساده را می‌پذیرد.")
    return vertices


def _geometry(operation: str, data: dict[str, Any]) -> dict[str, Any]:
    from decimal import localcontext
    with localcontext() as context:
        context.prec = 200
        vertices=_polygon_vertices(data, allow_point=(operation == "geometry.point_in_polygon"))
        n=len(vertices)
        twice=sum(vertices[i][0]*vertices[(i+1)%n][1]-vertices[(i+1)%n][0]*vertices[i][1] for i in range(n))
        signed=twice/Decimal(2)
        if operation=="geometry.polygon_area":
            return {"signed_area_exact": str(signed), "area_exact": str(abs(signed)), "orientation": "counterclockwise" if signed>0 else "clockwise" if signed<0 else "degenerate",
                    "vertex_count": n, "method": "exact_decimal_shoelace_with_simple_polygon_validation"}
        if operation=="geometry.point_in_polygon":
            p=_decimal_point(data["point"],"point")
            inside=False
            boundary=False
            for i in range(n):
                a,b=vertices[i],vertices[(i+1)%n]
                cross=_orientation(a,b,p)
                if cross==0 and min(a[0],b[0])<=p[0]<=max(a[0],b[0]) and min(a[1],b[1])<=p[1]<=max(a[1],b[1]):
                    boundary=True
                    break
                if (a[1]>p[1]) != (b[1]>p[1]):
                    # Compare without division so the crossing predicate stays exact.
                    lhs=(b[0]-a[0])*(p[1]-a[1])
                    rhs=(p[0]-a[0])*(b[1]-a[1])
                    crosses_right = lhs>rhs if b[1]>a[1] else lhs<rhs
                    if crosses_right:
                        inside=not inside
            location="boundary" if boundary else "inside" if inside else "outside"
            return {"location": location, "inside_or_boundary": bool(boundary or inside), "method": "exact_decimal_ray_crossing_and_boundary_test"}
    _err("unsupported_operation", "عملیات هندسهٔ فاز E ثبت نشده است.", "unsupported_scope")


def _adaptive_simpson(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data,{"expression","variable","lower","upper"},{"tolerance","max_depth"})
    import sympy as sp
    from .phase_d import _expr,_symbol,_eval_real,_decimal,_integer
    var=_symbol(data["variable"])
    expr=_expr(data["expression"])
    if expr.free_symbols-{var}:
        _err("unexpected_variables","انتگرال‌گیر تطبیقی فقط یک متغیر می‌پذیرد.")
    left=_real_bound(data["lower"],"lower"); right=_real_bound(data["upper"],"upper")
    if not isfinite(left) or not isfinite(right) or left==right or abs(right-left)>1e8:
        _err("invalid_interval","کران‌های انتگرال باید متناهی، متفاوت و محدود باشند.")
    tol=float(_decimal(data.get("tolerance","1e-9"),"tolerance",minimum=Decimal("1e-12"),maximum=Decimal("0.1")))
    depth=_integer(data.get("max_depth",16),"max_depth",4,18)
    if right<left:
        left,right=right,left
        sign=-1.0
    else: sign=1.0
    evals=0
    def f(x):
        nonlocal evals
        evals+=1
        if evals>50000:
            _err("evaluation_budget_exceeded","بودجهٔ ارزیابی تابع در انتگرال تطبیقی تمام شد.","unsupported_scope")
        return _eval_real(expr,{var:x},"تابع زیر انتگرال")
    a,b=left,right; m=(a+b)/2
    fa,fm,fb=f(a),f(m),f(b)
    whole=(b-a)*(fa+4*fm+fb)/6
    def recurse(a,b,fa,fm,fb,whole,eps,remaining):
        mid=(a+b)/2; lm=(a+mid)/2; rm=(mid+b)/2
        flm,frm=f(lm),f(rm)
        lval=(mid-a)*(fa+4*flm+fm)/6
        rval=(b-mid)*(fm+4*frm+fb)/6
        delta=lval+rval-whole
        estimate=abs(delta)/15
        if estimate<=eps:
            return lval+rval+delta/15,estimate,0
        if remaining<=0:
            _err("adaptive_simpson_not_converged","حد عمق بازگشت تمام شد؛ همگرایی با تلورانس درخواستی تأیید نشد.","unsupported_scope")
        lv,le,ld=recurse(a,mid,fa,flm,fm,lval,eps/2,remaining-1)
        rv,re,rd=recurse(mid,b,fm,frm,fb,rval,eps/2,remaining-1)
        return lv+rv,le+re,ld+rd+1
    value,error,subdivisions=recurse(a,b,fa,fm,fb,whole,tol,depth)
    return {"value_approx":format(sign*value,".16g"),"estimated_absolute_error":format(error,".6g"),
            "tolerance":format(tol,".3g"),"evaluations":evals,"subdivisions":subdivisions,
            "method":"adaptive_simpson_recursive","converged":True,
            "note":"برآورد خطا بر پایهٔ اختلاف تقریب‌های سیمپسون است و کران تضمین‌شده برای توابع نامنظم یا تکین نیست."}


def _linear_solve(data: dict[str, Any]) -> dict[str, Any]:
    _keys(data,{"matrix","vector"})
    raw=data["matrix"]
    if not isinstance(raw,list) or not 1<=len(raw)<=8 or any(not isinstance(row,list) or len(row)!=len(raw) for row in raw):
        _err("square_matrix_required","ماتریس باید مربعی و حداکثر ۸×۸ باشد.")
    n=len(raw)
    if not isinstance(data["vector"],list) or len(data["vector"])!=n:
        _err("dimension_mismatch","طول بردار سمت راست باید با ابعاد ماتریس برابر باشد.")
    A=[[_number(x,f"matrix[{i}][{j}]") for j,x in enumerate(row)] for i,row in enumerate(raw)]
    b=[_number(x,f"vector[{i}]") for i,x in enumerate(data["vector"])]
    original=[row[:] for row in A]; original_b=b[:]
    norm_a=max(sum(abs(v) for v in row) for row in A)
    pivots=[]
    for col in range(n):
        pivot=max(range(col,n),key=lambda r:abs(A[r][col]))
        if abs(A[pivot][col])<1e-14:
            _err("singular_matrix","ماتریس تکین یا از نظر عددی نزدیک به تکین است.","unsupported_scope")
        pivots.append(abs(A[pivot][col]))
        A[col],A[pivot]=A[pivot],A[col]
        b[col],b[pivot]=b[pivot],b[col]
        pivot_value=A[col][col]
        for j in range(col,n): A[col][j]/=pivot_value
        b[col]/=pivot_value
        for row in range(n):
            if row==col: continue
            factor=A[row][col]
            if factor:
                for j in range(col,n): A[row][j]-=factor*A[col][j]
                b[row]-=factor*b[col]
    x=b
    residual=max(abs(sum(original[i][j]*x[j] for j in range(n))-original_b[i]) for i in range(n))
    # Infinity-norm condition estimate, with inverse columns obtained from the same solver kernel.
    inverse_rows=[[0.0]*n for _ in range(n)]
    for col in range(n):
        M=[row[:] for row in original]
        rhs=[1.0 if i==col else 0.0 for i in range(n)]
        for k in range(n):
            p=max(range(k,n),key=lambda r:abs(M[r][k]))
            if abs(M[p][k])<1e-14:
                _err("singular_matrix","ماتریس برای برآورد شرط عددی تکین است.","unsupported_scope")
            M[k],M[p]=M[p],M[k]; rhs[k],rhs[p]=rhs[p],rhs[k]
            pv=M[k][k]
            for j in range(k,n): M[k][j]/=pv
            rhs[k]/=pv
            for r in range(n):
                if r==k: continue
                fac=M[r][k]
                for j in range(k,n): M[r][j]-=fac*M[k][j]
                rhs[r]-=fac*rhs[k]
        for row in range(n): inverse_rows[row][col]=rhs[row]
    norm_inv=max(sum(abs(v) for v in row) for row in inverse_rows)
    cond=norm_a*norm_inv
    return {"solution_approx":[format(v,".15g") for v in x],"residual_inf":format(residual,".6g"),
            "condition_estimate_inf":format(cond,".6g"),"ill_conditioned_warning":bool(cond>1e12),
            "pivot_magnitudes":[format(v,".6g") for v in pivots],"method":"gaussian_elimination_partial_pivoting",
            "note":"برآورد عدد شرط، تخمینی مبتنی بر نرم بی‌نهایت است؛ جواب عددی برای ماتریس بدشرط ممکن است دقت کمی داشته باشد."}


def _student_t_cdf(t: float, df: float) -> float:
    import mpmath as mp
    if t==0: return 0.5
    x=df/(df+t*t)
    regularized=mp.betainc(df/2.0,0.5,0,x,regularized=True)
    c=float(regularized/2)
    return c if t<0 else 1-c


def _student_t_critical(probability: float, df: float) -> float:
    if not 0.5 < probability < 1:
        _err("invalid_probability","احتمال یک‌طرفه باید بین ۰٫۵ و ۱ باشد.")
    lo,hi=0.0,1.0
    while _student_t_cdf(hi,df)<probability and hi<1e6:
        hi*=2
    if hi>=1e6 and _student_t_cdf(hi,df)<probability:
        _err("quantile_not_bracketed","صدک t در محدودهٔ مجاز محصور نشد.","unsupported_scope")
    for _ in range(90):
        mid=(lo+hi)/2
        if _student_t_cdf(mid,df)<probability: lo=mid
        else: hi=mid
    return (lo+hi)/2


def _statistics(operation: str, data: dict[str, Any]) -> dict[str, Any]:
    if operation=="statistics.mean_t_interval":
        _keys(data,{"sample_mean","sample_standard_deviation","sample_size","confidence"})
        m=_number(data["sample_mean"],"sample_mean")
        sd=_number(data["sample_standard_deviation"],"sample_standard_deviation")
        n=_int(data["sample_size"],"sample_size",2,10**7)
        conf=_number(data["confidence"],"confidence")
        if sd<0 or conf not in {0.90,0.95,0.99}:
            _err("invalid_statistical_parameters","انحراف معیار باید نامنفی و سطح اطمینان یکی از ۰٫۹۰، ۰٫۹۵ یا ۰٫۹۹ باشد.")
        df=n-1
        critical=_student_t_critical((1+conf)/2,df)
        margin=critical*sd/sqrt(n)
        return {"lower":format(m-margin,".15g"),"upper":format(m+margin,".15g"),"margin_of_error":format(margin,".15g"),
                "degrees_of_freedom":df,"t_critical":format(critical,".12g"),"confidence":conf,"method":"one_sample_student_t_interval",
                "assumptions":["نمونهٔ مستقل و تصادفی است.","انحراف معیار جامعه نامعلوم و با انحراف معیار نمونه برآورد شده است.","برای نمونهٔ کوچک، نرمال‌بودن تقریبی جامعه لازم است."]}
    if operation=="statistics.one_sample_t_test":
        _keys(data,{"sample_mean","hypothesized_mean","sample_standard_deviation","sample_size","alternative"})
        m=_number(data["sample_mean"],"sample_mean"); mu=_number(data["hypothesized_mean"],"hypothesized_mean")
        sd=_number(data["sample_standard_deviation"],"sample_standard_deviation"); n=_int(data["sample_size"],"sample_size",2,10**7)
        alternative=data["alternative"]
        if sd<=0 or alternative not in {"two-sided","greater","less"}:
            _err("invalid_statistical_parameters","انحراف معیار نمونه باید مثبت و فرض مقابل معتبر باشد.")
        df=n-1; t=(m-mu)/(sd/sqrt(n)); cdf=_student_t_cdf(t,df)
        p=2*min(cdf,1-cdf) if alternative=="two-sided" else 1-cdf if alternative=="greater" else cdf
        return {"t_statistic":format(t,".15g"),"degrees_of_freedom":df,"p_value_approx":format(min(1,max(0,p)),".15g"),
                "alternative":alternative,"method":"one_sample_student_t_test","warning":"p-value احتمال درست‌بودن فرض صفر نیست؛ تفسیر به طراحی نمونه و مفروضات بستگی دارد."}
    if operation=="statistics.welch_t_test":
        _keys(data,{"sample_a","sample_b","alternative"})
        a=[_number(v,f"sample_a[{i}]") for i,v in enumerate(_list(data["sample_a"],"sample_a",2,2000))]
        b=[_number(v,f"sample_b[{i}]") for i,v in enumerate(_list(data["sample_b"],"sample_b",2,2000))]
        alt=data["alternative"]
        if alt not in {"two-sided","greater","less"}:
            _err("invalid_alternative","alternative باید two-sided، greater یا less باشد.")
        ma,mb=mean(a),mean(b); va,vb=variance(a),variance(b); aa,bb=va/len(a),vb/len(b); se=sqrt(aa+bb)
        if se==0:
            _err("zero_standard_error","خطای استاندارد صفر است؛ آزمون t ولچ تعریف‌پذیر نیست.","unsupported_scope")
        t=(ma-mb)/se
        df=(aa+bb)**2/(aa*aa/(len(a)-1)+bb*bb/(len(b)-1))
        cdf=_student_t_cdf(t,df)
        p=2*min(cdf,1-cdf) if alt=="two-sided" else 1-cdf if alt=="greater" else cdf
        return {"mean_a":format(ma,".15g"),"mean_b":format(mb,".15g"),"t_statistic":format(t,".15g"),
                "degrees_of_freedom_approx":format(df,".12g"),"p_value_approx":format(min(1,max(0,p)),".15g"),
                "alternative":alt,"method":"welch_two_sample_t_test","assumptions":["نمونه‌ها مستقل‌اند.","واریانس‌های دو جامعه برابر فرض نشده‌اند.","نمونه‌ها برای تقریب t مناسب‌اند."],
                "warning":"p-value احتمال درست‌بودن فرض صفر نیست و با تفسیر آماری/طراحی مطالعه باید همراه شود."}
    _err("unsupported_operation","عملیات آماری فاز E ثبت نشده است.","unsupported_scope")


def run_phase_e(operation: str, data: dict[str, Any]) -> dict[str, Any]:
    if operation == "number_theory.chinese_remainder_general": return _general_crt(data)
    if operation in {"number_theory.euler_totient","number_theory.mobius","number_theory.miller_rabin_64"}: return _number_theory(operation,data)
    if operation in {"graph.topological_sort","graph.strongly_connected_components","graph.maximum_flow"}: return _graph(operation,data)
    if operation in {"geometry.polygon_area","geometry.point_in_polygon"}: return _geometry(operation,data)
    if operation == "numerical.adaptive_simpson_integral": return _adaptive_simpson(data)
    if operation == "numerical.linear_solve": return _linear_solve(data)
    if operation in {"statistics.mean_t_interval","statistics.one_sample_t_test","statistics.welch_t_test"}: return _statistics(operation,data)
    _err("unsupported_operation","عملیات فاز E در این نسخه ثبت نشده است.","unsupported_scope")
