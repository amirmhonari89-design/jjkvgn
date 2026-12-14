"""Conservative Persian word-problem candidate parser.

This parser creates a redacted Typed Math IR v2 proposal only. It never runs a
solver, stores the original prompt, or guesses when units/relations are unclear.
The accepted grammar is intentionally small and versioned.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
import re
import unicodedata
from typing import Any

from .typed_ir_v2 import (
    IR_SCHEMA_V2_VERSION, IRV2Constraint, IRV2Entity, IRV2Quantity,
    IRV2Relation, IRV2SourceSpan, IRV2Variable, TypedMathIRV2,
    format_exact_number, unit_dimension, validate_typed_ir_v2,
)

PARSER_VERSION = "fa-word-problem-grammar/0.3.0"
MAX_SOURCE_CHARS = 500
_DIGITS = str.maketrans({
    **{chr(0x06F0+i): str(i) for i in range(10)},
    **{chr(0x0660+i): str(i) for i in range(10)},
    "ي":"ی", "ى":"ی", "ك":"ک", "−":"-",
    "٫":".",
})
_UNIT_PATTERN = r"(?:کیلومتر|سانتی متر|میلی متر|متر|کیلوگرم|گرم|ساعت|دقیقه|ثانیه|نفر|سیب|کتاب|مداد|عدد)"
_UNIT_MAP = {
    "متر":"m", "سانتی متر":"cm", "میلی متر":"mm", "کیلومتر":"km",
    "کیلوگرم":"kg", "گرم":"g", "ساعت":"h", "دقیقه":"min", "ثانیه":"s",
    "نفر":"person", "سیب":"item", "کتاب":"item", "مداد":"item", "عدد":"item",
}
_NUM = r"(?P<{name}>\d+(?:\.\d+)?)"
_UNIT = r"(?P<{name}>{unit})"
_PATTERNS = {
    "sum": re.compile(
        rf"^(?:مجموع|جمع)\s+{_NUM.format(name='a')}\s*(?:{_UNIT.format(name='ua',unit=_UNIT_PATTERN)})?\s+(?:و|با)\s+{_NUM.format(name='b')}\s*(?:{_UNIT.format(name='ub',unit=_UNIT_PATTERN)})?\s*(?:چیست|چقدر(?:\s*می\s*شود|\s*میشود)?)?[.!؟?]?$"
    ),
    "difference": re.compile(
        rf"^تفاضل\s+{_NUM.format(name='a')}\s*(?:{_UNIT.format(name='ua',unit=_UNIT_PATTERN)})?\s+از\s+{_NUM.format(name='b')}\s*(?:{_UNIT.format(name='ub',unit=_UNIT_PATTERN)})?\s*(?:چیست|چقدر(?:\s*می\s*شود|\s*میشود)?)?[.!؟?]?$"
    ),
    "product": re.compile(
        rf"^(?:حاصل\s*)?ضرب\s+{_NUM.format(name='a')}\s+(?:در|ضربدر)\s+{_NUM.format(name='b')}\s*(?:چیست|چقدر(?:\s*می\s*شود|\s*میشود)?)?[.!؟?]?$"
    ),
    "percentage": re.compile(
        rf"^{_NUM.format(name='percent')}\s*درصد\s+(?:از\s+)?{_NUM.format(name='base')}\s*(?:چقدر(?:\s*می\s*شود|\s*میشود)?|چیست)?[.!؟?]?$"
    ),
    "ratio": re.compile(
        rf"^نسبت\s+{_NUM.format(name='a')}\s+به\s+{_NUM.format(name='b')}\s*(?:را\s+)?(?:ساده\s*کن|ساده\s*کنید)?[.!؟?]?$"
    ),
    "two_entities": re.compile(
        rf"^(?P<name_a>[\u0600-\u06FF]{{2,24}})\s+{_NUM.format(name='a')}\s+(?P<ua>{_UNIT_PATTERN})\s+دارد\s+و\s+(?P<name_b>[\u0600-\u06FF]{{2,24}})\s+{_NUM.format(name='b')}\s+(?P<ub>{_UNIT_PATTERN})\s+دارد[؛،.]?\s*(?:روی\s*هم|در\s*مجموع|مجموعاً)\s*(?:چند|چقدر)\s*(?:{_UNIT_PATTERN}\s*)?(?:دارد|دارند)?[.!؟?]?$"
    ),
    "two_unknowns": re.compile(
        rf"^عدد\\s+اول\\s+{_NUM.format(name='difference')}\\s*(?:واحد\\s+)?(?P<direction>بیشتر|کمتر)\\s+از\\s+عدد\\s+دوم\\s+است\\s+و\\s+مجموع\\s+(?:آن\\s+ها|آنها|شان)\\s+{_NUM.format(name='total')}\\s+است(?:[.!؟?]\\s*(?:دو\\s+عدد\\s+را\\s+پیدا\\s+کن|دو\\s+عدد\\s+چیست))?[.!؟?]?$"
    ),
    "two_unknowns_sum_then_difference": re.compile(
        rf"^(?:مجموع|جمع)\\s+دو\\s+عدد\\s+{_NUM.format(name='total')}\\s+است\\s+و\\s+عدد\\s+اول\\s+{_NUM.format(name='difference')}\\s*(?:واحد\\s+)?(?P<direction>بیشتر|کمتر)\\s+از\\s+عدد\\s+دوم\\s+است(?:[.!؟?]\\s*(?:دو\\s+عدد\\s+را\\s+پیدا\\s+کن|دو\\s+عدد\\s+چیست))?[.!؟?]?$"
    ),}


def _normalize(source: str) -> str:
    text = unicodedata.normalize("NFKC", source).translate(_DIGITS)
    text = text.replace("\u200c", " ").replace("\u200d", " ")
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _canonical_decimal(value: str) -> str:
    return format_exact_number(Fraction(Decimal(value)))


def _unit(raw: str | None) -> str | None:
    if raw is None:
        return None
    return _UNIT_MAP.get(re.sub(r"\s+", " ", raw.strip()))


def _span(source_id: str, match: re.Match[str], field: str) -> IRV2SourceSpan:
    start, end = match.span(field)
    return IRV2SourceSpan(source_id, start, end)


def _unit_alignment(left: str | None, right: str | None) -> bool:
    # No conversion is silently inferred. Addition/subtraction/ratios require
    # identical explicit unit labels, or no unit on either side.
    return left == right


def _build_candidate(
    source: str,
    match: re.Match[str],
    intent: str,
    left_value: str,
    right_value: str,
    relation: str,
    expression: str,
    left_unit: str | None = None,
    right_unit: str | None = None,
    left_label: str = "مقدار اول",
    right_label: str = "مقدار دوم",
    result_label: str = "مقدار نتیجه",
    left_span_field: str = "a",
    right_span_field: str = "b",
    extra_quantities: tuple[IRV2Quantity, ...] = (),
    extra_entities: tuple[IRV2Entity, ...] = (),
    extra_variables: tuple[IRV2Variable, ...] = (),
    relation_objects: tuple[str, ...] | None = None,
    source_id: str = "request",
) -> dict[str, Any]:
    left_value, right_value = _canonical_decimal(left_value), _canonical_decimal(right_value)
    left_span = _span(source_id, match, left_span_field)
    right_span = _span(source_id, match, right_span_field)
    left_dim, right_dim = unit_dimension(left_unit), unit_dimension(right_unit)
    if left_dim is None or right_dim is None:
        return {"status":"clarification_required","reason":"unit_not_in_catalog",
                "message":"واحد واردشده در واژه‌نامهٔ واحدهای فعلی تعریف نشده است؛ بدون تبدیل معتبر، ساختار ساخته نشد.",
                "requires_confirmation":True,"execution_performed":False,"persistence":"disabled"}
    if left_dim != right_dim or not _unit_alignment(left_unit, right_unit):
        return {"status":"clarification_required","reason":"unit_alignment_required",
                "message":"برای جمع، تفاضل یا نسبت، واحد دو مقدار باید یکسان و روشن باشد؛ تبدیل خودکار انجام نشد.",
                "requires_confirmation":True,"execution_performed":False,"persistence":"disabled"}

    quantities = (
        IRV2Quantity("q_a", left_value, left_unit, left_dim, left_span),
        IRV2Quantity("q_b", right_value, right_unit, right_dim, right_span),
    ) + extra_quantities
    entities = (
        IRV2Entity("e_a", left_label, "measurement", ("q_a",)),
        IRV2Entity("e_b", right_label, "measurement", ("q_b",)),
        IRV2Entity("e_result", result_label, "measurement", ()),
    ) + extra_entities
    variables = (
        IRV2Variable("v_a", "a", "real", left_unit),
        IRV2Variable("v_b", "b", "real", right_unit),
        IRV2Variable("v_result", "result", "real", left_unit),
    ) + extra_variables
    objects = relation_objects or ("e_a", "e_b")
    rel = IRV2Relation("r_1", relation, ("e_result",), objects)
    constraint = IRV2Constraint("c_1", "equation", expression,
                                ("v_result", "v_a", "v_b"))
    ir = TypedMathIRV2(
        schema_version=IR_SCHEMA_V2_VERSION,
        intent=intent,
        variables=variables,
        quantities=quantities,
        entities=entities,
        relations=(rel,),
        unknowns=("v_result",) if intent != "simplify_ratio" else (),
        constraints=(constraint,) if intent != "simplify_ratio" else (),
        assumptions=("candidate_from_bounded_persian_grammar", "no_unit_conversion_performed"),
        source_spans=(left_span, right_span),
        raw_text_present=False,
    )
    validation = validate_typed_ir_v2(ir, source_lengths={source_id: len(source)})
    if not validation.valid:
        return {"status":"parser_internal_validation_failed","errors":list(validation.errors),
                "requires_confirmation":True,"execution_performed":False,"persistence":"disabled"}
    return {
        "status":"candidate_ready",
        "parser_version":PARSER_VERSION,
        "matched_template":intent,
        "ir":ir.to_dict(),
        "ir_validation":{"status":"PASS","warnings":list(validation.warnings)},
        "requires_confirmation":True,
        "execution_performed":False,
        "persistence":"disabled",
        "provider":"none",
        "message":"ساختار مسئله از یک الگوی محدود فارسی استخراج شد؛ این فقط پیشنهاد ساختاری است و هنوز قابل اجرا نیست.",
    }


def parse_persian_word_problem(source: str) -> dict[str, Any]:
    """Return a structured proposal or abstain; never infer missing semantics."""
    if not isinstance(source, str) or not source.strip() or len(source) > MAX_SOURCE_CHARS:
        return {"status":"not_interpreted","reason":"source_out_of_bounds"}
    text = _normalize(source)

    match = _PATTERNS["sum"].fullmatch(text)
    if match:
        ua, ub = _unit(match.group("ua")), _unit(match.group("ub"))
        return _build_candidate(text, match, "sum_two_quantities", match.group("a"),
            match.group("b"), "sum_of", "result = a + b", ua, ub)

    match = _PATTERNS["difference"].fullmatch(text)
    if match:
        ua, ub = _unit(match.group("ua")), _unit(match.group("ub"))
        return _build_candidate(text, match, "subtract_first_from_second", match.group("a"),
            match.group("b"), "difference_of", "result = b - a", ua, ub,
            left_label="مقدار اول", right_label="مقدار دوم",
            left_span_field="a", right_span_field="b")

    match = _PATTERNS["product"].fullmatch(text)
    if match:
        if not match.group("a") or not match.group("b"):
            return {"status":"not_interpreted","reason":"incomplete_product"}
        # This grammar version intentionally accepts only unitless products.
        return _build_candidate(text, match, "multiply_two_quantities", match.group("a"),
            match.group("b"), "product_of", "result = a * b")

    match = _PATTERNS["percentage"].fullmatch(text)
    if match:
        percent_value = _canonical_decimal(match.group("percent"))
        base_value = _canonical_decimal(match.group("base"))
        span_p, span_base = _span("request", match, "percent"), _span("request", match, "base")
        q_percent = IRV2Quantity("q_percent", percent_value, "%", (), span_p)
        q_base = IRV2Quantity("q_base", base_value, None, (), span_base)
        entities = (
            IRV2Entity("e_percent", "درصد", "measurement", ("q_percent",)),
            IRV2Entity("e_base", "مقدار پایه", "measurement", ("q_base",)),
            IRV2Entity("e_result", "مقدار درصد", "measurement", ()),
        )
        variables = (
            IRV2Variable("v_percent", "percent"),
            IRV2Variable("v_base", "base"),
            IRV2Variable("v_result", "result"),
        )
        ir = TypedMathIRV2(
            "2.0", "percentage_of_quantity", variables, (q_percent,q_base), entities,
            (IRV2Relation("r_1","product_of",("e_result",),("e_percent","e_base")),),
            ("v_result",),
            (IRV2Constraint("c_1","equation","result = (percent / 100) * base",
                            ("v_percent","v_base","v_result")),),
            ("candidate_from_bounded_persian_grammar",),
            (span_p,span_base), (), False,
        )
        validation=validate_typed_ir_v2(ir,source_lengths={"request":len(text)})
        if not validation.valid:
            return {"status":"parser_internal_validation_failed","errors":list(validation.errors),
                    "execution_performed":False,"persistence":"disabled"}
        return {"status":"candidate_ready","parser_version":PARSER_VERSION,
            "matched_template":"percentage_of_quantity","ir":ir.to_dict(),
            "ir_validation":{"status":"PASS","warnings":list(validation.warnings)},
            "requires_confirmation":True,"execution_performed":False,"persistence":"disabled",
            "provider":"none","message":"درصد و مقدار پایه استخراج شدند؛ این پیشنهاد هنوز اجرا نمی‌شود."}

    match = _PATTERNS["ratio"].fullmatch(text)
    if match:
        a, b = _canonical_decimal(match.group("a")), _canonical_decimal(match.group("b"))
        sa, sb = _span("request",match,"a"), _span("request",match,"b")
        qa,qb=IRV2Quantity("q_a",a,None,(),sa),IRV2Quantity("q_b",b,None,(),sb)
        entities=(IRV2Entity("e_a","جزء اول","measurement",("q_a",)),
                  IRV2Entity("e_b","جزء دوم","measurement",("q_b",)),
                  IRV2Entity("e_ratio","نسبت","measurement",()))
        ir=TypedMathIRV2("2.0","simplify_ratio",(),(qa,qb),entities,
            (IRV2Relation("r_1","ratio_of",("e_ratio",),("e_a","e_b")),),
            (),(),("candidate_from_bounded_persian_grammar",),(sa,sb),(),False)
        validation=validate_typed_ir_v2(ir,source_lengths={"request":len(text)})
        if not validation.valid:
            return {"status":"parser_internal_validation_failed","errors":list(validation.errors),
                    "execution_performed":False,"persistence":"disabled"}
        return {"status":"candidate_ready","parser_version":PARSER_VERSION,
            "matched_template":"simplify_ratio","ir":ir.to_dict(),
            "ir_validation":{"status":"PASS","warnings":list(validation.warnings)},
            "requires_confirmation":True,"execution_performed":False,"persistence":"disabled",
            "provider":"none","message":"دو جزء نسبت استخراج شدند؛ ساده‌سازی هنوز اجرا نشده است."}

    match = _PATTERNS["two_entities"].fullmatch(text)
    if match:
        ua,ub=_unit(match.group("ua")),_unit(match.group("ub"))
        if ua != ub or unit_dimension(ua) != unit_dimension(ub):
            return {"status":"clarification_required","reason":"entity_unit_mismatch",
                "message":"واحد دو موجودیت یکسان نیست؛ تبدیل یا تفسیر واحد بدون اطلاعات بیشتر انجام نمی‌شود.",
                "requires_confirmation":True,"execution_performed":False,"persistence":"disabled"}
        av,bv=_canonical_decimal(match.group("a")),_canonical_decimal(match.group("b"))
        sa,sb=_span("request",match,"a"),_span("request",match,"b")
        quantities=(IRV2Quantity("q_a",av,ua,unit_dimension(ua) or (),sa),
                    IRV2Quantity("q_b",bv,ub,unit_dimension(ub) or (),sb))
        entities=(IRV2Entity("e_a",match.group("name_a"),"person",("q_a",)),
                  IRV2Entity("e_b",match.group("name_b"),"person",("q_b",)),
                  IRV2Entity("e_total","مجموع دو موجودیت","measurement",()))
        variables=(IRV2Variable("v_a","a","real",ua),IRV2Variable("v_b","b","real",ub),
                   IRV2Variable("v_result","result","real",ua))
        ir=TypedMathIRV2("2.0","sum_quantities_of_two_entities",variables,quantities,entities,
            (IRV2Relation("r_1","sum_of",("e_total",),("e_a","e_b")),),("v_result",),
            (IRV2Constraint("c_1","equation","result = a + b",("v_a","v_b","v_result")),),
            ("candidate_from_bounded_persian_grammar",),(sa,sb),(),False)
        validation=validate_typed_ir_v2(ir,source_lengths={"request":len(text)})
        if not validation.valid:
            return {"status":"parser_internal_validation_failed","errors":list(validation.errors),
                    "execution_performed":False,"persistence":"disabled"}
        return {"status":"candidate_ready","parser_version":PARSER_VERSION,
            "matched_template":"sum_quantities_of_two_entities","ir":ir.to_dict(),
            "ir_validation":{"status":"PASS","warnings":list(validation.warnings)},
            "requires_confirmation":True,"execution_performed":False,"persistence":"disabled",
            "provider":"none","message":"دو موجودیت و مقدارهایشان استخراج شدند؛ هیچ حل‌گری اجرا نشده است."}

    # Two unknowns and two explicitly ordered relations. "More/less" defines
    # which subtraction is intended, avoiding an ambiguous absolute difference.
    match = _PATTERNS["two_unknowns"].fullmatch(text)
    if match:
        difference = _canonical_decimal(match.group("difference"))
        total = _canonical_decimal(match.group("total"))
        difference_span = _span("request", match, "difference")
        total_span = _span("request", match, "total")
        first_minus_second = (
            "x - y" if match.group("direction") == "بیشتر" else "y - x"
        )
        quantities = (
            IRV2Quantity("q_difference", difference, None, (), difference_span),
            IRV2Quantity("q_total", total, None, (), total_span),
        )
        entities = (
            IRV2Entity("e_first", "عدد اول", "measurement", ()),
            IRV2Entity("e_second", "عدد دوم", "measurement", ()),
            IRV2Entity("e_difference", "اختلاف", "measurement", ("q_difference",)),
            IRV2Entity("e_total", "مجموع", "measurement", ("q_total",)),
        )
        variables = (
            IRV2Variable("v_first", "x", "real"),
            IRV2Variable("v_second", "y", "real"),
        )
        relations = (
            IRV2Relation("r_difference", "difference_of", ("e_difference",), ("e_first", "e_second")),
            IRV2Relation("r_sum", "sum_of", ("e_total",), ("e_first", "e_second")),
        )
        constraints = (
            IRV2Constraint("c_difference", "equation",
                f"{first_minus_second} = {difference}", ("v_first", "v_second")),
            IRV2Constraint("c_sum", "equation",
                f"x + y = {total}", ("v_first", "v_second")),
        )
        ir = TypedMathIRV2(
            IR_SCHEMA_V2_VERSION, "solve_two_unknowns_from_ordered_difference_and_sum",
            variables, quantities, entities, relations, ("v_first", "v_second"),
            constraints,
            ("bounded_persian_grammar", "difference_direction_explicit",
             "no_unit_conversion_performed"),
            (difference_span, total_span), (), False,
        )
        validation = validate_typed_ir_v2(ir, source_lengths={"request": len(text)})
        if not validation.valid:
            return {"status":"parser_internal_validation_failed","errors":list(validation.errors),
                    "execution_performed":False,"persistence":"disabled"}
        return {
            "status":"candidate_ready",
            "parser_version":PARSER_VERSION,
            "matched_template":"two_unknowns_difference_and_sum",
            "ir":ir.to_dict(),
            "ir_validation":{"status":"PASS","warnings":list(validation.warnings)},
            "requires_confirmation":True,
            "execution_performed":False,
            "persistence":"disabled",
            "provider":"none",
            "message":"دو مجهول و دو رابطهٔ صریح استخراج شدند؛ این فقط پیشنهاد ساختاری است و هنوز اجرا نمی‌شود.",
        }

    # Alternate sentence order: sum first, then an explicitly directed difference.
    match = _PATTERNS["two_unknowns_sum_then_difference"].fullmatch(text)
    if match:
        difference = _canonical_decimal(match.group("difference"))
        total = _canonical_decimal(match.group("total"))
        total_span = _span("request", match, "total")
        difference_span = _span("request", match, "difference")
        first_minus_second = (
            "x - y" if match.group("direction") == "بیشتر" else "y - x"
        )
        quantities = (
            IRV2Quantity("q_total", total, None, (), total_span),
            IRV2Quantity("q_difference", difference, None, (), difference_span),
        )
        entities = (
            IRV2Entity("e_first", "عدد اول", "measurement", ()),
            IRV2Entity("e_second", "عدد دوم", "measurement", ()),
            IRV2Entity("e_total", "مجموع", "measurement", ("q_total",)),
            IRV2Entity("e_difference", "اختلاف جهت‌دار", "measurement", ("q_difference",)),
        )
        variables = (
            IRV2Variable("v_first", "x", "real"),
            IRV2Variable("v_second", "y", "real"),
        )
        relations = (
            IRV2Relation("r_sum", "sum_of", ("e_total",), ("e_first", "e_second")),
            IRV2Relation(
                "r_difference", "difference_of", ("e_difference",),
                ("e_first", "e_second") if match.group("direction") == "بیشتر"
                else ("e_second", "e_first"),
            ),
        )
        constraints = (
            IRV2Constraint("c_sum", "equation", f"x + y = {total}", ("v_first", "v_second")),
            IRV2Constraint(
                "c_difference", "equation", f"{first_minus_second} = {difference}",
                ("v_first", "v_second"),
            ),
        )
        ir = TypedMathIRV2(
            IR_SCHEMA_V2_VERSION, "solve_two_unknowns_from_sum_and_ordered_difference",
            variables, quantities, entities, relations, ("v_first", "v_second"),
            constraints,
            ("bounded_persian_grammar", "difference_direction_explicit",
             "no_unit_conversion_performed"),
            (total_span, difference_span), (), False,
        )
        validation = validate_typed_ir_v2(ir, source_lengths={"request": len(text)})
        if not validation.valid:
            return {"status":"parser_internal_validation_failed","errors":list(validation.errors),
                    "execution_performed":False,"persistence":"disabled"}
        return {
            "status":"candidate_ready",
            "parser_version":PARSER_VERSION,
            "matched_template":"two_unknowns_sum_then_difference",
            "ir":ir.to_dict(),
            "ir_validation":{"status":"PASS","warnings":list(validation.warnings)},
            "requires_confirmation":True,
            "execution_performed":False,
            "persistence":"disabled",
            "provider":"none",
            "message":"مجموع و اختلاف جهت‌دار دو مجهول استخراج شدند؛ این فقط پیشنهاد ساختاری است و هنوز اجرا نمی‌شود.",
        }

    # Incomplete units/relations should trigger clarification rather than a guess.
    if (
        re.search(r"\b(?:مجموع|جمع|تفاضل|درصد|برابر)\b", text)
        or re.match(r"^نسبت(?:$|\s+(?!به\b))", text)
    ):
        return {"status":"clarification_required","reason":"incomplete_or_ambiguous_word_problem",
                "message":"رابطه یا واحد مسئله کامل و بی‌ابهام نیست؛ مقدار یا واحد لازم را روشن کن.",
                "requires_confirmation":True,"execution_performed":False,"persistence":"disabled"}
    return {"status":"not_interpreted","reason":"outside_bounded_word_problem_grammar",
            "requires_confirmation":True,"execution_performed":False,"persistence":"disabled",
            "message":"این متن در دستور زبان محدود فعلی پشتیبانی نمی‌شود؛ از حدس خودداری شد."}
