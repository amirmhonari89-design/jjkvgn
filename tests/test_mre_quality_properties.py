from __future__ import annotations

import random
import unittest
from fractions import Fraction

import pytest
from hypothesis import given, settings, strategies as st

from jsonschema import Draft202012Validator

from fahmyar_core.typed_ir_v2 import (
    IRV2Entity, IRV2Quantity, IRV2SourceSpan, IRV2Variable,
    TypedMathIRV2, IR_V2_SCHEMA_PATH, validate_typed_ir_v2,
    convert_exact_quantity, format_exact_number, parse_exact_number,
)


class MREQualityPropertyTests(unittest.TestCase):
    def test_schema_is_valid_and_decimal_quantity_is_accepted(self):
        import json
        schema=json.loads(IR_V2_SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        payload={
            "schema_version":"2.0","intent":"decimal_schema_test",
            "variables":[],"quantities":[{
                "id":"q1","value":"12.5","unit":None,"dimension":[],"source_span":None
            }],
            "entities":[],"relations":[],"unknowns":[],"constraints":[],
            "assumptions":[],"source_spans":[],"ambiguity_flags":[],
            "raw_text_present":False,
        }
        self.assertTrue(Draft202012Validator(schema).is_valid(payload))

    def test_deterministic_generated_integer_quantities(self):
        rng=random.Random(20261213)
        for index in range(250):
            value=rng.randint(-10**12,10**12)
            ir=TypedMathIRV2(
                "2.0","generated_integer",
                quantities=(IRV2Quantity(f"q_{index}",str(value)),),
            )
            first=validate_typed_ir_v2(ir)
            second=validate_typed_ir_v2(ir)
            self.assertEqual(first,second)
            self.assertTrue(first.valid,first.errors)

    def test_deterministic_malformed_numbers_fail_closed(self):
        rng=random.Random(20261214)
        alphabet="abcXYZ!@#$%^&*() "
        for index in range(200):
            value="".join(rng.choice(alphabet) for _ in range(rng.randint(1,20)))
            ir=TypedMathIRV2(
                "2.0","generated_invalid",
                quantities=(IRV2Quantity(f"q_{index}",value),),
            )
            result=validate_typed_ir_v2(ir)
            self.assertFalse(result.valid, value)

    def test_duplicate_ids_across_types_are_rejected(self):
        ir=TypedMathIRV2(
            "2.0","id_collision",
            variables=(IRV2Variable("same","x"),),
            quantities=(IRV2Quantity("same","2"),),
        )
        self.assertFalse(validate_typed_ir_v2(ir).valid)

    def test_spans_are_bounded_and_linked_to_sources(self):
        span=IRV2SourceSpan("source-a",0,6)
        ir=TypedMathIRV2("2.0","bounded_span",source_spans=(span,))
        result=validate_typed_ir_v2(ir,source_length=5)
        self.assertIn("source_span_out_of_bounds",result.errors)


if __name__=="__main__":
    unittest.main()


@settings(max_examples=150, deadline=None)
@given(
    numerator=st.integers(min_value=-10**9, max_value=10**9),
    denominator=st.integers(min_value=1, max_value=10**6),
)
def test_property_exact_cm_m_conversion_round_trip(numerator, denominator):
    original = Fraction(numerator, denominator)
    text = format_exact_number(original)
    metres = convert_exact_quantity(text, "cm", "m")
    restored = convert_exact_quantity(metres, "m", "cm")
    assert parse_exact_number(restored) == original


@settings(max_examples=75, deadline=None)
@given(value=st.floats(allow_nan=False, allow_infinity=False, width=64))
def test_property_unit_conversion_never_accepts_binary_float(value):
    with pytest.raises(TypeError, match="conversion_requires_exact_numeric_input"):
        convert_exact_quantity(value, "m", "cm")


@settings(max_examples=100, deadline=None)
@given(value=st.text(alphabet="abcdefghijklmnopqrstuvwxyz!@#$%^&*", min_size=1, max_size=32))
def test_property_non_numeric_quantity_text_is_rejected(value):
    ir = TypedMathIRV2(
        "2.0", "property_invalid_text",
        quantities=(IRV2Quantity("q_property", value),),
    )
    result = validate_typed_ir_v2(ir)
    assert not result.valid
    assert "quantity_value_not_canonical_exact_number" in result.errors
