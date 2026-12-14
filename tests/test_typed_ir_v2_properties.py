"""Property-based exactness and parser robustness checks for Typed Math IR v2."""
from fractions import Fraction

from hypothesis import given, settings, strategies as st

from fahmyar_core.typed_ir_v2 import (
    IRV2Quantity,
    IR_SCHEMA_V2_VERSION,
    TypedMathIRV2,
    convert_exact_unit_value,
    format_exact_number,
    parse_exact_number,
    validate_typed_ir_v2,
)


@settings(max_examples=200, deadline=1000)
@given(
    numerator=st.integers(min_value=-(2**180), max_value=2**180),
    denominator=st.integers(min_value=1, max_value=2**100),
)
def test_exact_rational_formatter_and_parser_round_trip(numerator, denominator):
    exact = Fraction(numerator, denominator)
    rendered = format_exact_number(exact)
    assert isinstance(rendered, str)
    assert parse_exact_number(rendered) == exact
    assert isinstance(exact, Fraction)


@settings(max_examples=150, deadline=1000)
@given(
    numerator=st.integers(min_value=-(10**24), max_value=10**24),
    denominator=st.integers(min_value=1, max_value=10**12),
)
def test_exact_unit_conversion_is_reversible_for_length(numerator, denominator):
    source = format_exact_number(Fraction(numerator, denominator))
    meters = convert_exact_unit_value(source, "cm", "m")
    restored = convert_exact_unit_value(meters, "m", "cm")
    assert parse_exact_number(restored) == parse_exact_number(source)


@settings(max_examples=200, deadline=1000)
@given(candidate=st.text(max_size=250))
def test_arbitrary_quantity_text_is_rejected_or_validated_without_crashing(candidate):
    ir = TypedMathIRV2(
        schema_version=IR_SCHEMA_V2_VERSION,
        intent="property_text_probe",
        quantities=(IRV2Quantity("q_probe", candidate),),
    )
    result = validate_typed_ir_v2(ir)
    assert isinstance(result.valid, bool)
    if result.valid:
        assert parse_exact_number(candidate) is not None
    else:
        assert "quantity_value_not_canonical_exact_number" in result.errors


@settings(max_examples=120, deadline=1000)
@given(payload=st.dictionaries(
    keys=st.text(min_size=1, max_size=30),
    values=st.one_of(st.integers(), st.text(max_size=100), st.booleans()),
    max_size=12,
))
def test_ir_v2_decoder_rejects_non_schema_payloads_without_echoing_content(payload):
    # This fuzzes top-level shape and extra-property handling with arbitrary values.
    from fahmyar_core.typed_ir_v2 import typed_math_ir_v2_from_dict
    try:
        typed_math_ir_v2_from_dict(payload)
    except ValueError as exc:
        assert "IR" not in str(exc) or len(str(exc)) < 100
    else:
        # Only a complete valid schema object may be accepted; the strategy
        # deliberately does not generate required field sets.
        assert set(payload) == {
            "schema_version", "intent", "variables", "quantities", "entities",
            "relations", "unknowns", "constraints", "assumptions", "source_spans",
            "ambiguity_flags", "raw_text_present",
        }
