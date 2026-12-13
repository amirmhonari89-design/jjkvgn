from __future__ import annotations

import string
from fractions import Fraction

from hypothesis import given, settings, strategies as st

from fahmyar_core.advanced_math import AdvancedMathError, parse_expr_safe
from fahmyar_core.typed_ir_v2 import (
    IRV2SourceSpan,
    TypedMathIRV2,
    convert_exact_quantity,
    parse_exact_number,
    validate_typed_ir_v2,
)


@given(
    left=st.integers(min_value=-1_000_000, max_value=1_000_000),
    right=st.integers(min_value=-1_000_000, max_value=1_000_000),
)
@settings(max_examples=150, deadline=1000)
def test_safe_expression_parser_matches_integer_oracle_for_addition(left: int, right: int):
    expression = parse_expr_safe(f"({left}) + ({right})")
    assert expression.is_Integer
    assert int(expression) == left + right


@given(centimeters=st.integers(min_value=-10**9, max_value=10**9))
@settings(max_examples=150, deadline=1000)
def test_exact_cm_m_conversion_round_trip_never_loses_rational_value(centimeters: int):
    meters = convert_exact_quantity(str(centimeters), "cm", "m")
    round_trip = convert_exact_quantity(meters, "m", "cm")
    parsed = parse_exact_number(round_trip)
    assert parsed == Fraction(centimeters, 1)


@given(source=st.text(
    alphabet=string.ascii_letters + string.digits + "+-*/%^(),. _=[]{};:\\",
    min_size=0,
    max_size=240,
))
@settings(max_examples=200, deadline=1500)
def test_safe_expression_parser_never_leaks_unexpected_exceptions(source: str):
    try:
        parse_expr_safe(source)
    except AdvancedMathError:
        pass


@given(start=st.integers(min_value=0, max_value=500), width=st.integers(min_value=1, max_value=200))
@settings(max_examples=150, deadline=1000)
def test_ir_v2_source_spans_are_valid_exactly_at_generated_source_boundaries(start: int, width: int):
    end = start + width
    ir = TypedMathIRV2(
        "2.0",
        "generated_span",
        source_spans=(IRV2SourceSpan("generated", start, end),),
    )
    valid = validate_typed_ir_v2(ir, source_lengths={"generated": end})
    assert valid.valid, valid.errors

    invalid = validate_typed_ir_v2(ir, source_lengths={"generated": end - 1})
    assert not invalid.valid
    assert "source_span_out_of_bounds" in invalid.errors


def test_dimensionally_incompatible_conversions_are_always_refused():
    for source, target in (
        ("m", "s"),
        ("kg", "K"),
        ("Pa", "A"),
        ("L", "kg"),
    ):
        try:
            convert_exact_quantity("1", source, target)
        except ValueError as exc:
            assert str(exc) == "conversion_dimension_mismatch"
        else:
            raise AssertionError(f"unsafe dimensional conversion accepted: {source}->{target}")
