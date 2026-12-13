from __future__ import annotations

import random
import unittest

from jsonschema import Draft202012Validator

from fahmyar_core.typed_ir_v2 import (
    IRV2Entity, IRV2Quantity, IRV2SourceSpan, IRV2Variable,
    TypedMathIRV2, IR_V2_SCHEMA_PATH, validate_typed_ir_v2,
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
