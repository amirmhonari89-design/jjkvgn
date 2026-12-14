"""Stateless conversational proposal -> confirmation -> solve -> verify flow."""
from __future__ import annotations
import hashlib, json, re, uuid
from typing import Any
from .phase_f import interpret_fa_text, DIGITS
from .typed_ir import (IR_SCHEMA_VERSION, Constraint, SourceSpan, TypedMathIR,
                       Variable, Known, validate_typed_ir)
from .planner import plan_math_request
from .math_workbench import solve_math_request, supported_math_operations, ENGINE_VERSION
from .verification import verify_math_result
from . import __version__

NORMALIZATION = str.maketrans({
    **{chr(0x06F0+i): str(i) for i in range(10)},
    **{chr(0x0660+i): str(i) for i in range(10)},
    "ي":"ی", "ك":"ک", "−":"-", "×":"*", "÷":"/", "٫":".", "٬":",",
})

VERIFIABLE_CHAT_OPERATIONS = {
    "school.solve_equation", "arithmetic.evaluate", "symbolic.simplify", "symbolic.expand",
    "symbolic.factor", "symbolic.cancel", "calculus.derivative", "calculus.integral",
}

class ProposalError(ValueError):
    def __init__(self, code: str, message: str):
        self.code, self.message = code, message
        super().__init__(code)

def normalize_math_text(text: str) -> str:
    if not isinstance(text, str) or len(text) > 500:
        raise ProposalError("text_out_of_bounds", "متن باید حداکثر ۵۰۰ نویسه باشد.")
    return text.translate(NORMALIZATION).strip()

def _candidate_from_text(source: str) -> dict[str, Any]:
    """Deterministic Persian templates; unsupported natural language abstains."""
    # The existing Phase-F parser remains the first, backwards-compatible path.
    parsed = interpret_fa_text(source)
    if parsed.get("status") == "proposal_ready":
        return parsed
    # Additional tightly-bounded equation phrasings. No free-form guessing.
    patterns = [
        re.compile(r"^(?:لطفا\s+)?(?:معادله\s+)?(?P<expr>[^\n؛]{3,180}?)\s+(?:را\s+)?(?:حل\s+کن|حل\s+کنید|حل\s+نمایید)[.!؟۔]?$"),
        re.compile(r"^(?:لطفا\s+)?حل\s+کن(?:ید)?\s*[:：]?\s*(?P<expr>[^\n؛]{3,180})[.!؟۔]?$"),
        re.compile(r"^(?:لطفا\s+)?معادله\s*[:：]?\s*(?P<expr>[^\n؛]{3,180})[.!؟۔]?$"),
    ]
    for pattern in patterns:
        match = pattern.fullmatch(source)
        if not match:
            continue
        expression = match.group("expr").strip().rstrip("،؛")
        if expression.count("=") != 1:
            continue
        try:
            from .advanced_math import parse_expr_safe
            left, right = expression.split("=", 1)
            a, b = parse_expr_safe(left), parse_expr_safe(right)
            symbols = sorted(a.free_symbols | b.free_symbols, key=str)
            if len(symbols) != 1:
                continue
            return {"status":"proposal_ready", "requires_confirmation":True,
                "operation":"school.solve_equation",
                "data":{"equation":f"{left}={right}", "variable":str(symbols[0])},
                "matched_template":"equation_solve_v2",
                "message":"معادله با الگوی محدود شناسایی شد؛ پیش از اجرا داده‌ها را بازبینی و تأیید کن."}
        except Exception:
            continue
    # A bounded arithmetic grammar is independent of sentence templates. It accepts
    # explicit operators and a small, documented Persian number vocabulary.
    from .natural_language_math import parse_natural_arithmetic
    arithmetic = parse_natural_arithmetic(source)
    if arithmetic is not None:
        return {"status":"proposal_ready", "requires_confirmation":True,
            "operation":"arithmetic.evaluate",
            "data":{"expression":arithmetic["expression"]},
            "matched_template":"natural_arithmetic_grammar_v1",
            "parser_version":arithmetic["parser"],
            "message":"عبارت حسابی از متن استخراج شد. پیش از محاسبه، عبارت استانداردشده را بازبینی و تأیید کن."}
    return {"status":"not_interpreted", "requires_confirmation":True,
            "candidates":[], "message":"این درخواست هنوز در دستور زبان محدود فهم‌یار پشتیبانی نمی‌شود؛ برای جلوگیری از حدس، محاسبه‌ای انتخاب نشد."}

def _source_span(source: str, expression: str) -> SourceSpan | None:
    needle = expression.strip()
    if not needle:
        return None
    start = source.find(needle)
    if start < 0:
        # Some templates normalize digits or remove optional words; retain no false span.
        return None
    return SourceSpan("chat_input", start, start + len(needle))

def build_typed_ir(source: str, parsed: dict[str, Any]) -> TypedMathIR:
    operation = parsed.get("operation")
    data = parsed.get("data") if isinstance(parsed.get("data"), dict) else {}
    expression = data.get("equation") or data.get("expression")
    symbols: list[str] = []
    if isinstance(expression, str):
        try:
            from .advanced_math import parse_expr_safe
            if "=" in expression and expression.count("=") == 1:
                left, right = expression.split("=", 1)
                parsed_exprs = [parse_expr_safe(left), parse_expr_safe(right)]
            else:
                parsed_exprs = [parse_expr_safe(expression)]
            symbols = sorted({str(s) for e in parsed_exprs for s in e.free_symbols})
        except Exception:
            symbols = []
    variables = tuple(Variable(f"var_{i+1}", symbol,
        "complex" if data.get("domain") == "complex" else "real")
        for i, symbol in enumerate(symbols))
    id_by_symbol = {v.symbol: v.id for v in variables}
    variable_refs = tuple(v.id for v in variables)
    span = _source_span(source, str(expression)) if expression else None
    if operation == "school.solve_equation":
        kind = "equation"
        constraint_expr = str(data.get("equation", ""))
        intent = "solve_equation"
    elif operation == "arithmetic.evaluate":
        kind, constraint_expr, intent = "expression", str(data.get("expression", "")), "evaluate_arithmetic"
    elif operation == "calculus.derivative":
        kind, constraint_expr, intent = "expression", str(data.get("expression", "")), "differentiate"
    elif operation == "calculus.integral":
        kind, constraint_expr, intent = "expression", str(data.get("expression", "")), "integrate"
    else:
        kind, constraint_expr, intent = "expression", str(data.get("expression", "")), "simplify"
    knowns: list[Known] = []
    if isinstance(expression, str):
        for i, token in enumerate(re.findall(r"(?<![A-Za-z_])(?:\d+(?:\.\d+)?)", expression)[:20]):
            knowns.append(Known(f"known_{i+1}", token))
    constraint = Constraint("constraint_1", kind, constraint_expr, variable_refs, span)
    spans = (span,) if span else ()
    assumptions = ("real_variables_by_default",) if variables else ()
    return TypedMathIR(IR_SCHEMA_VERSION, intent, variables, tuple(knowns), variable_refs,
                       (constraint,), assumptions, spans, (), None, False)


def _validate_ir_matches_operation(ir: TypedMathIR, operation: str, data: dict[str, Any]) -> bool:
    """Bind IR content back to the exact structured solver request."""
    expected_text = data.get("equation") if operation == "school.solve_equation" else data.get("expression")
    if not isinstance(expected_text, str) or len(ir.constraints) != 1:
        return False
    constraint = ir.constraints[0]
    expected_kind = "equation" if operation == "school.solve_equation" else "expression"
    if constraint.kind != expected_kind or constraint.expression != expected_text:
        return False
    try:
        from .advanced_math import parse_expr_safe
        if expected_kind == "equation":
            if expected_text.count("=") != 1: return False
            left, right = expected_text.split("=", 1)
            expressions = (parse_expr_safe(left), parse_expr_safe(right))
        else:
            expressions = (parse_expr_safe(expected_text),)
        symbols = sorted({str(symbol) for expr in expressions for symbol in expr.free_symbols})
    except Exception:
        return False
    ir_symbols = sorted(v.symbol for v in ir.variables)
    if symbols != ir_symbols or len(ir.variables) != len(symbols):
        return False
    by_symbol = {v.symbol: v.id for v in ir.variables}
    expected_refs = tuple(by_symbol[name] for name in symbols)
    if tuple(sorted(constraint.variable_refs)) != tuple(sorted(expected_refs)):
        return False
    if set(ir.unknowns) != set(expected_refs):
        return False
    if operation == "school.solve_equation" and data.get("variable"):
        if data["variable"] not in by_symbol:
            return False
    expected_intent = ("solve_equation" if operation == "school.solve_equation" else
        "evaluate_arithmetic" if operation == "arithmetic.evaluate" else
        "differentiate" if operation == "calculus.derivative" else
        "integrate" if operation == "calculus.integral" else "simplify")
    return ir.intent == expected_intent

def _proposal_fingerprint(operation: str, data: dict[str, Any], ir: dict[str, Any]) -> str:
    canonical = json.dumps({"operation":operation,"data":data,"ir":ir}, sort_keys=True,
                           ensure_ascii=False, separators=(",",":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _ir_v2_proposal_fingerprint(
    operation: str,
    ir_data: dict[str, Any],
    field_bindings: dict[str, Any],
    constants: dict[str, Any],
    source_lengths: dict[str, int] | None = None,
) -> str:
    canonical = json.dumps(
        {
            "operation": operation,
            "ir": ir_data,
            "field_bindings": field_bindings,
            "constants": constants,
            "source_lengths": source_lengths or {},
            "schema": "2.0",
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _propose_two_unknown_age_ir_v2(candidate: dict[str, Any]) -> dict[str, Any]:
    """Build a reviewable school.solve_system proposal from one bounded grammar."""
    from .planner import plan_typed_ir_v2_operation_request
    from .typed_ir_v2 import typed_math_ir_v2_from_dict

    operation = "school.solve_system"
    field_bindings = {
        "equations": [
            {"ref": "c_age_difference"},
            {"ref": "c_total_age"},
        ],
        "variables": [
            {"ref": "v_age_a"},
            {"ref": "v_age_b"},
        ],
    }
    constants: dict[str, Any] = {}
    ir_data = candidate.get("ir")
    source_lengths = candidate.get("source_lengths")
    if not isinstance(ir_data, dict) or not isinstance(source_lengths, dict):
        return {
            "status": "invalid_input",
            "message": "ساختار مسئله قابل بازخوانی نیست؛ هیچ محاسبه‌ای انجام نشد.",
            "execution_performed": False,
            "persistence": "disabled",
        }
    try:
        ir = typed_math_ir_v2_from_dict(ir_data, source_lengths=source_lengths)
    except ValueError:
        return {
            "status": "invalid_input",
            "message": "ساختار Typed Math IR v2 معتبر نیست؛ اجرا متوقف شد.",
            "execution_performed": False,
            "persistence": "disabled",
        }
    plan = plan_typed_ir_v2_operation_request(
        ir, operation, field_bindings, constants, source_lengths=source_lengths
    )
    if plan.get("status") != "planned":
        return {
            "status": "not_interpreted",
            "message": "ساختار استخراج‌شده هنوز قرارداد اجرای دستگاه معادلات را نمی‌گذراند.",
            "candidate": candidate,
            "planner_status": plan.get("status"),
            "execution_performed": False,
            "persistence": "disabled",
        }
    return {
        "status": "proposal_ready",
        "proposal_id": _ir_v2_proposal_fingerprint(
            operation, ir_data, field_bindings, constants, source_lengths
        ),
        "operation": operation,
        "ir": ir_data,
        "source_lengths": source_lengths,
        "field_bindings": field_bindings,
        "constants": constants,
        "plan": {
            "status": plan["status"],
            "planner_dag": plan.get("planner_dag"),
            "solver_plan": plan.get("solver_plan"),
            "verification_plan": plan.get("verification_plan"),
            "input_contract": plan.get("input_contract"),
        },
        "problem_structure": candidate.get("problem_structure"),
        "requires_confirmation": True,
        "execution_performed": False,
        "persistence": "disabled",
        "provider": "none",
        "message": "دو معادله و دو مجهول استخراج و پیش‌بررسی شدند؛ برای اجرا باید این ساختار را صریحاً تأیید کنی.",
    }


def execute_chat_ir_v2_proposal(payload: dict[str, Any]) -> dict[str, Any]:
    """Execute a confirmed, fingerprint-bound IR v2 system and expose only verified answers."""
    from .math_isolation import (
        MathIsolationBusy, MathIsolationError, MathIsolationInputError,
        MathIsolationTimeout, execute_isolated_math_request, public_execution_controls,
    )
    from .math_result_policy import assess_math_result, verification_payload
    from .planner import plan_typed_ir_v2_operation_request
    from .typed_ir_v2 import typed_math_ir_v2_from_dict
    from .typed_ir_v2_operation_adapter import adapt_ir_v2_to_operation_input

    if not isinstance(payload, dict) or payload.get("confirmed") is not True:
        raise ProposalError("confirmation_required", "برای اجرا باید پیشنهاد را صریحاً تأیید کنی.")
    operation = payload.get("operation")
    ir_data = payload.get("ir")
    field_bindings = payload.get("field_bindings")
    constants = payload.get("constants", {})
    source_lengths = payload.get("source_lengths")
    if (
        operation != "school.solve_system"
        or not isinstance(ir_data, dict)
        or not isinstance(field_bindings, dict)
        or not isinstance(constants, dict)
        or not isinstance(source_lengths, dict)
    ):
        raise ProposalError("invalid_ir_v2_proposal", "پیشنهاد IR v2 خارج از دامنهٔ گفت‌وگوی فعال است.")
    expected_id = _ir_v2_proposal_fingerprint(
        operation, ir_data, field_bindings, constants, source_lengths
    )
    if payload.get("proposal_id") != expected_id:
        raise ProposalError("proposal_integrity_mismatch", "پیشنهاد پس از پیش‌نمایش تغییر کرده است؛ دوباره آن را بررسی کن.")
    try:
        ir = typed_math_ir_v2_from_dict(ir_data, source_lengths=source_lengths)
    except ValueError as exc:
        raise ProposalError("ir_validation_failed", "ساختار IR v2 معتبر نیست؛ اجرا متوقف شد.") from exc

    adapted = adapt_ir_v2_to_operation_input(
        ir, operation, field_bindings, constants, source_lengths=source_lengths
    )
    if adapted.status != "ADAPTED" or adapted.data is None:
        raise ProposalError("semantic_adapter_rejected", "تبدیل معنایی ورودی معتبر نبود؛ اجرا متوقف شد.")
    plan = plan_typed_ir_v2_operation_request(
        ir, operation, field_bindings, constants, source_lengths=source_lengths
    )
    if plan.get("status") != "planned":
        raise ProposalError("planner_rejected", "Planner دستگاه معادلات را نپذیرفت؛ محاسبه انجام نشد.")

    try:
        output, verification, execution_controls = execute_isolated_math_request(
            {"operation": operation, "data": adapted.data}
        )
    except MathIsolationBusy as exc:
        raise ProposalError("math_worker_busy", "ظرفیت پردازش ریاضی تکمیل است؛ درخواست اجرا نشد.") from exc
    except MathIsolationTimeout as exc:
        raise ProposalError("math_worker_timeout", "محاسبه از سقف زمان مجاز عبور کرد؛ نتیجه‌ای منتشر نشد.") from exc
    except (MathIsolationError, MathIsolationInputError) as exc:
        raise ProposalError("math_worker_unavailable", "پردازش ایزولهٔ موتور ریاضی در دسترس نیست؛ نتیجه‌ای منتشر نشد.") from exc

    decision = assess_math_result(output, verification)
    verdict = verification_payload(verification)
    answer = output.get("result") if decision.answer_allowed else None
    explanation = []
    if decision.pipeline_status == "verified":
        explanation = [
            "دو معادلهٔ استخراج‌شده در محیط اجرای ایزوله حل شدند.",
            "مرحلهٔ راستی‌آزمایی، مجموعهٔ جواب را کنترل و با نتیجهٔ حل‌گر مقایسه کرد.",
        ]
    else:
        explanation = [
            "حل‌گر اجرا شد، اما پاسخ از سیاست راستی‌آزمایی عبور نکرد و منتشر نمی‌شود."
        ]
    return {
        "schema_version": "2.0",
        "request_id": uuid.uuid4().hex[:24],
        "operation": operation,
        "pipeline_status": decision.pipeline_status,
        "solver_status": output.get("status", "unknown"),
        "solver_diagnostic": {
            "code": output.get("code"),
            "message": output.get("message"),
        },
        "verification": verdict,
        "answer_policy": decision.to_dict(),
        "answer": answer,
        "explanation": explanation,
        "limitations": list(output.get("limitations", [])),
        "unit_context": adapted.unit_context or {},
        "execution_isolation": public_execution_controls(execution_controls),
        "execution_performed": True,
        "persistence": "disabled",
        "provider": "none",
    }


def propose_chat_turn(text: str) -> dict[str, Any]:
    normalized = normalize_math_text(text)
    from .persian_word_problems import parse_persian_word_problem
    word_problem = parse_persian_word_problem(normalized)
    if word_problem.get("status") != "not_interpreted":
        if word_problem.get("matched_template") == "age_difference_and_total":
            return _propose_two_unknown_age_ir_v2(word_problem)
        return word_problem
    parsed = _candidate_from_text(normalized)
    if parsed.get("status") != "proposal_ready":
        return {"status":"not_interpreted", "message":parsed.get("message"),
                "requires_confirmation":True, "execution_performed":False,
                "persistence":"disabled", "provider":"none"}
    operation, data = parsed["operation"], parsed["data"]
    if operation not in VERIFIABLE_CHAT_OPERATIONS:
        return {"status":"unsupported", "message":"این عملیات هنوز در مسیر گفت‌وگوی راستی‌آزمایی‌شده فعال نیست.",
                "requires_confirmation":False, "execution_performed":False, "persistence":"disabled"}
    ir = build_typed_ir(normalized, parsed)
    validation = validate_typed_ir(ir, normalized)
    if not validation.valid:
        return {"status":"invalid_input", "message":"ساختار میانی مسئله معتبر نیست؛ اجرا متوقف شد.",
                "validation_errors":list(validation.errors), "execution_performed":False, "persistence":"disabled"}
    plan = plan_math_request({"operation":operation,"data":data})
    if plan.get("status") != "planned":
        return {"status":plan.get("status","invalid_input"),
                "message":plan.get("message","پیش‌بررسی ورودی موفق نبود."),
                "plan":plan, "execution_performed":False, "persistence":"disabled"}
    ir_dict = ir.to_dict()
    proposal_id = _proposal_fingerprint(operation, data, ir_dict)
    return {"status":"proposal_ready", "proposal_id":proposal_id,
            "message":parsed.get("message"), "matched_template":parsed.get("matched_template"),
            "operation":operation, "data":data, "ir":ir_dict,
            "ir_validation":{"status":"PASS", "warnings":list(validation.warnings)},
            "plan":{"status":plan.get("status"), "solver_plan":plan.get("solver_plan"),
                    "verification_plan":plan.get("verification_plan"),
                    "planner_dag":plan.get("planner_dag"), "ir":plan.get("ir")},
            "requires_confirmation":True, "execution_performed":False,
            "persistence":"disabled", "provider":"none"}

def execute_chat_proposal(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict) or payload.get("confirmed") is not True:
        raise ProposalError("confirmation_required", "برای اجرا باید دکمهٔ تأیید را صریحاً انتخاب کنی.")
    operation, data, ir_data = payload.get("operation"), payload.get("data"), payload.get("ir")
    if operation not in VERIFIABLE_CHAT_OPERATIONS or not isinstance(data, dict) or not isinstance(ir_data, dict):
        raise ProposalError("invalid_proposal", "پیشنهاد قابل اجرا نیست یا خارج از دامنه است.")
    expected_id = _proposal_fingerprint(operation, data, ir_data)
    if payload.get("proposal_id") != expected_id:
        raise ProposalError("proposal_integrity_mismatch", "پیشنهاد پس از پیش‌نمایش تغییر کرده است؛ دوباره آن را بررسی کن.")
    # Revalidate the proposal against the schema and source-independent semantic constraints.
    try:
        variables = tuple(Variable(**v) for v in ir_data.get("variables", []))
        knowns = tuple(Known(**{**k, "source_span":SourceSpan(**k["source_span"]) if k.get("source_span") else None})
                       for k in ir_data.get("knowns", []))
        constraints = tuple(Constraint(**{**c, "variable_refs":tuple(c.get("variable_refs", [])),
            "source_span":SourceSpan(**c["source_span"]) if c.get("source_span") else None})
            for c in ir_data.get("constraints", []))
        spans = tuple(SourceSpan(**s) for s in ir_data.get("source_spans", []))
        ir = TypedMathIR(ir_data["schema_version"], ir_data["intent"], variables, knowns,
            tuple(ir_data.get("unknowns", [])), constraints, tuple(ir_data.get("assumptions", [])),
            spans, tuple(ir_data.get("ambiguity_flags", [])), ir_data.get("confidence"),
            ir_data.get("raw_text_present", False))
    except Exception as exc:
        raise ProposalError("ir_decode_failed", "ساختار Math IR قابل بازخوانی نیست.") from exc
    validation = validate_typed_ir(ir)
    if not validation.valid or ir.ambiguity_flags or not _validate_ir_matches_operation(ir, operation, data):
        raise ProposalError("ir_validation_failed", "اعتبارسنجی مستقل IR موفق نبود؛ اجرا متوقف شد.")
    plan = plan_math_request({"operation":operation,"data":data})
    if plan.get("status") != "planned":
        raise ProposalError("planner_rejected", "قرارداد ورودی عملیات رد شد؛ هیچ محاسبه‌ای انجام نشد.")
    from .math_isolation import (
        MathIsolationBusy, MathIsolationError, MathIsolationInputError, MathIsolationTimeout,
        execute_isolated_math_request, public_execution_controls,
    )
    try:
        output, verification, execution_controls = execute_isolated_math_request(
            {"operation": operation, "data": data}
        )
    except MathIsolationBusy as exc:
        raise ProposalError("math_worker_busy", "ظرفیت پردازش ریاضی تکمیل است؛ درخواست اجرا نشد.") from exc
    except MathIsolationTimeout as exc:
        raise ProposalError("math_worker_timeout", "محاسبه از سقف زمان مجاز عبور کرد؛ نتیجه‌ای منتشر نشد.") from exc
    except (MathIsolationError, MathIsolationInputError) as exc:
        raise ProposalError("math_worker_unavailable", "پردازش ایزولهٔ موتور ریاضی در دسترس نیست؛ نتیجه‌ای منتشر نشد.") from exc
    solver_status = output.get("status", "unknown")
    from .math_result_policy import assess_math_result

    decision = assess_math_result(output, verification)
    pipeline_status = decision.pipeline_status
    answer = output.get("result") if decision.answer_allowed else None
    explanation = []
    if pipeline_status == "verified":
        if operation == "school.solve_equation":
            explanation = ["حل‌گر قطعی جواب را تولید کرد.", "راستی‌آزمای مستقل مجموعهٔ جواب را از معادلهٔ اصلی دوباره محاسبه و با خروجی حل‌گر مقایسه کرد."]
        elif operation == "arithmetic.evaluate":
            explanation = ["عبارت فارسی به یک عبارت حسابی ساختاریافته تبدیل شد.", "موتور حساب با محاسبات دقیق، نتیجه را تولید کرد.", "راستی‌آزمای نمادین جداگانه، برابری عبارت ورودی و نتیجه را بررسی کرد."]
        elif operation == "calculus.derivative":
            explanation = ["حل‌گر نمادین مشتق را تولید کرد.", "راستی‌آزمای مستقل مشتق اصلی را دوباره محاسبه و اختلاف نمادین را صفر یافت."]
        elif operation == "calculus.integral":
            explanation = ["حل‌گر نمادین پادمشتق را تولید کرد.", "راستی‌آزمای مستقل مشتق پادمشتق را با تابع اصلی مقایسه کرد."]
        elif operation in {"symbolic.simplify", "symbolic.cancel"} and output.get("result", {}).get("domain_constraints"):
            constraints = "؛ ".join(output["result"]["domain_constraints"])
            explanation = ["حل‌گر نمادین عبارت را ساده کرد.",
                           "راستی‌آزمای مستقل، هم‌ارزی دقیق را فقط روی دامنهٔ مجاز عبارت ورودی تأیید کرد.",
                           f"محدودیت دامنه باید حفظ شود: {constraints}."]
        else:
            explanation = ["حل‌گر نمادین عبارت را تبدیل کرد.", "راستی‌آزمای مستقل اختلاف نمادین عبارت اولیه و خروجی را صفر یافت."]
    limitations = list(output.get("limitations", []))
    if pipeline_status != "verified":
        limitations.append("پاسخ به دلیل نبود تأیید مستقل نمایش داده نشد.")
    return {"schema_version":"1.0", "request_id":uuid.uuid4().hex[:24],
        "pipeline_status":pipeline_status, "solver_status":solver_status,
        "solver_diagnostic":{"code":output.get("code"), "message":output.get("message")},
        "verification":verification, "answer":answer,
        "explanation":explanation, "limitations":limitations,
        "provenance":{"product_version":__version__, "math_engine_version":ENGINE_VERSION,
          "operation":operation, "ir_schema_version":IR_SCHEMA_VERSION,
          "planner_version":plan.get("planner_version", "0.2.0"), "provider":"none",
          "persistence":"disabled", "execution_isolation":public_execution_controls(execution_controls)},
        "execution_performed":True, "persistence":"disabled"}

def chat_capabilities() -> dict[str, Any]:
    from .provider_gateway import provider_status
    return {"chat_version":"0.2.0", "mode":"bounded_grammar_parser",
        "operations":sorted(VERIFIABLE_CHAT_OPERATIONS), "provider":"none", "provider_gateway":provider_status(),
        "external_data_transfer":False, "persistence":"disabled",
        "confirmation_required":True,
        "math_execution_isolation":"one_shot_resource_bounded_process",
        "math_worker_slots_per_process":2,
        "math_worker_cpu_limit_seconds":8,
        "math_worker_memory_limit_mib":768,
        "math_worker_wall_timeout_seconds":12,
        "math_worker_overload_policy":"reject_without_queue",
        "notes":["فهم زبان طبیعی محدود و دستورزبان‌محور است؛ این نسخه درک عمومی زبان یا حل همهٔ مسئله‌ها را ادعا نمی‌کند.",
                  "فقط عملیات دارای verifier مستقل در مسیر گفت‌وگو اجرا می‌شوند.",
                  "محاسبه و verifier در worker ایزوله و محدود از نظر منابع اجرا می‌شوند.",
                  "سایر عملیات از میزکار ساختاریافتهٔ موجود قابل استفاده‌اند."]}
