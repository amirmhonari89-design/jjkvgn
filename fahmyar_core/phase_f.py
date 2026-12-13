"""Phase F: safe visualization sampling and deterministic Persian intent proposals.

Natural-language interpretation is template-based and advisory only. It never
runs a solver, never calls an LLM, and always requires explicit user confirmation.
"""
from __future__ import annotations

from decimal import Decimal, localcontext
import re
from typing import Any

DIGITS = str.maketrans({
    **{chr(0x06F0+i): str(i) for i in range(10)},
    **{chr(0x0660+i): str(i) for i in range(10)},
    "\u066b": ".", "\u2212": "-", "\u00d7": "*", "\u00f7": "/",
})


def _err(code: str, message: str, status: str = "invalid_input"):
    from .advanced_math import AdvancedMathError
    raise AdvancedMathError(code, message, status)


def _sample_function(data: dict[str, Any]) -> dict[str, Any]:
    required={"expression","variable","lower","upper"}
    optional={"samples"}
    if not isinstance(data,dict) or not required.issubset(data) or set(data)-required-optional:
        _err("invalid_fields","فیلدهای ورودی با قرارداد رسم تابع سازگار نیستند.")
    from .advanced_math import parse_expr_safe
    from .phase_d import _symbol,_decimal,_integer,_eval_real
    from .advanced_math import AdvancedMathError
    import sympy as sp
    variable=_symbol(data["variable"])
    expression=parse_expr_safe(data["expression"])
    if expression.free_symbols-{variable}:
        _err("unexpected_variables","برای نمودار دوبعدی فقط متغیر انتخاب‌شده مجاز است.")
    from .phase_e import _real_bound
    lower=Decimal(str(_real_bound(data["lower"],"lower")))
    upper=Decimal(str(_real_bound(data["upper"],"upper")))
    if lower>=upper or max(abs(lower),abs(upper))>Decimal("1e6"):
        _err("invalid_interval","بازهٔ نمودار باید صعودی و در محدودهٔ مجاز باشد.")
    count=_integer(data.get("samples",160),"samples",20,400)
    points=[]; valid_y=[]
    with localcontext() as ctx:
        ctx.prec=50
        for i in range(count+1):
            x=lower+(upper-lower)*Decimal(i)/Decimal(count)
            try:
                y=_eval_real(expression,{variable:sp.Rational(str(x))},"مقدار تابع")
                if abs(y)>1e6:
                    points.append({"x":format(x,".16g"),"y":None})
                else:
                    points.append({"x":format(x,".16g"),"y":format(y,".16g")})
                    valid_y.append(y)
            except AdvancedMathError:
                # A non-real, undefined, or overflow sample is a visible chart gap.
                points.append({"x":format(x,".16g"),"y":None})
    if len(valid_y)<2:
        _err("insufficient_real_samples","در این بازه دست‌کم دو نمونهٔ حقیقی محدود برای رسم پیدا نشد.","unsupported_scope")
    return {"variable":str(variable),"expression":sp.sstr(expression),"bounds":[str(lower),str(upper)],
            "points":points,"valid_samples":len(valid_y),"requested_samples":count+1,
            "y_range_observed":[format(min(valid_y),".16g"),format(max(valid_y),".16g")],
            "method":"bounded_server_side_sampling","note":"نمودار از نمونه‌برداری محدود ساخته می‌شود؛ نقاط تکین/غیرحقیقی به‌صورت شکاف نمایش داده می‌شوند و این نمونه‌برداری اثبات پیوستگی نیست."}


def _validate_expression(expression: str) -> bool:
    from .advanced_math import parse_expr_safe
    try:
        parse_expr_safe(expression)
        return True
    except Exception:
        return False


def interpret_fa_text(text: str) -> dict[str, Any]:
    """Return a bounded operation proposal; no computation is executed here."""
    if not isinstance(text,str) or not 3<=len(text.strip())<=500:
        return {"status":"not_interpreted","requires_confirmation":True,"candidates":[],
                "message":"متن باید بین ۳ تا ۵۰۰ نویسه باشد."}
    source=text.translate(DIGITS).replace("ي","ی").replace("ك","ک").strip()
    patterns=[
        ("solve_equation",re.compile(r"^(?:معادله\s+)?(?P<expr>[^\n؛]{3,180}?)\s+(?:را\s+)?(?:حل\s+کن|حل\s+کنید|حل\s+شود)[.!؟۔]?$")),
        ("derivative",re.compile(r"^مشتق\s+(?P<expr>[^\n؛]{1,160}?)(?:\s+را)?\s+(?:نسبت\s+به\s+(?P<var>[A-Za-z])\s+)?(?:بگیر|حساب\s+کن|محاسبه\s+کن)[.!؟۔]?$")),
        ("integral",re.compile(r"^انتگرال\s+(?P<expr>[^\n؛]{1,160}?)(?:\s+را)?\s+(?:نسبت\s+به\s+(?P<var>[A-Za-z])\s+)?(?:بگیر|حساب\s+کن|محاسبه\s+کن)[.!؟۔]?$")),
        ("simplify",re.compile(r"^(?:عبارت\s+)?(?P<expr>[^\n؛]{1,160}?)(?:\s+را)?\s+ساده\s+کن[.!؟۔]?$")),
    ]
    for key,pattern in patterns:
        match=pattern.fullmatch(source)
        if not match:
            continue
        expression=(match.group("expr") or "").strip().rstrip("،؛")
        if key=="solve_equation":
            if expression.count("=")!=1:
                continue
            from .advanced_math import parse_expr_safe
            try:
                left,right=expression.split("=",1)
                parsed_left,parsed_right=parse_expr_safe(left),parse_expr_safe(right)
                symbols=sorted(parsed_left.free_symbols|parsed_right.free_symbols,key=lambda v:str(v))
                if len(symbols)!=1:
                    continue
                data={"equation":f"{left}={right}","variable":str(symbols[0])}
                operation="school.solve_equation"
            except Exception:
                continue
        else:
            if not _validate_expression(expression):
                continue
            variable=(match.groupdict().get("var") or "x")
            if key=="derivative":
                operation="calculus.derivative"; data={"expression":expression,"variable":variable,"order":1}
            elif key=="integral":
                operation="calculus.integral"; data={"expression":expression,"variable":variable}
            else:
                operation="symbolic.simplify"; data={"expression":expression}
        return {"status":"proposal_ready","requires_confirmation":True,"operation":operation,"data":data,
                "matched_template":key,
                "message":"یک الگوی محدود شناسایی شد. پیش از اجرا، عملیات و فیلدهای استخراج‌شده را بازبینی و صریحاً تأیید کن. هنوز هیچ محاسبه‌ای انجام نشده است."}
    return {"status":"not_interpreted","requires_confirmation":True,"candidates":[],
            "message":"این متن با الگوهای دقیق و محدود فعلی تطبیق ندارد؛ برای جلوگیری از حدس، عملیاتی پیشنهاد نشد. از فرم ساختاریافته استفاده کن."}


def run_phase_f(operation: str, data: dict[str, Any]) -> dict[str, Any]:
    if operation=="visualization.sample_function_2d":
        return _sample_function(data)
    _err("unsupported_operation","عملیات فاز F در این نسخه ثبت نشده است.","unsupported_scope")
