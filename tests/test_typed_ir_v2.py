import unittest
from decimal import Decimal
from fractions import Fraction

from fahmyar_core.typed_ir import Constraint, Known, SourceSpan, TypedMathIR, Variable
from fahmyar_core.typed_ir_v2 import (
    IRV2Constraint, IRV2Entity, IRV2Quantity, IRV2Relation, IRV2SourceSpan,
    IRV2Variable, IR_SCHEMA_V2_VERSION, TypedMathIRV2, format_exact_number,
    parse_exact_number, validate_typed_ir_v2,
)
from fahmyar_core.typed_ir_v2_adapter import migrate_typed_ir_v1_to_v2


class TypedMathIRV2Tests(unittest.TestCase):
    def make_ir(self):
        span = IRV2SourceSpan("synthetic_case", 0, 4)
        return TypedMathIRV2(
            IR_SCHEMA_V2_VERSION, "solve_word_problem",
            (IRV2Variable("v_x", "x", "integer"),),
            (IRV2Quantity("q_1", "12", "item", (("count", 1),), span),),
            (IRV2Entity("e_a", "Ali", "person", ("q_1",)),),
            (IRV2Relation("r_1", "multiple_of", ("e_a",), ("q_1",), span),),
            ("v_x",),
            (IRV2Constraint("c_1", "equation", "x = 12", ("v_x",), span),),
            (), (span,), (), False,
        )

    def test_valid_structured_ir_passes_without_raw_text(self):
        ir = self.make_ir()
        result = validate_typed_ir_v2(ir, 4)
        self.assertTrue(result.valid, result.errors)
        self.assertFalse(ir.to_dict()["raw_text_present"])

    def test_decimal_values_are_accepted(self):
        result = validate_typed_ir_v2(TypedMathIRV2(
            "2.0", "decimal", quantities=(IRV2Quantity("q", "12.5"),)
        ))
        self.assertTrue(result.valid, result.errors)

    def test_fraction_values_are_accepted_exactly(self):
        result = validate_typed_ir_v2(TypedMathIRV2(
            "2.0", "fraction", quantities=(IRV2Quantity("q", "3/4"),)
        ))
        self.assertTrue(result.valid, result.errors)
        self.assertEqual(parse_exact_number("3/4"), Fraction(3, 4))

    def test_noncanonical_fraction_is_rejected(self):
        result = validate_typed_ir_v2(TypedMathIRV2(
            "2.0", "fraction", quantities=(IRV2Quantity("q", "6/8"),)
        ))
        self.assertFalse(result.valid)
        self.assertIn("quantity_value_not_canonical_exact_number", result.errors)

    def test_exact_formatter_never_uses_float(self):
        self.assertEqual(format_exact_number(Fraction(1, 8)), "0.125")
        self.assertEqual(format_exact_number(Fraction(1, 3)), "1/3")
        self.assertEqual(format_exact_number(Decimal("12.50")), "12.5")

    def test_explicit_unit_conversions_are_exact(self):
        from fahmyar_core.typed_ir_v2 import convert_exact_quantity
        self.assertEqual(convert_exact_quantity("150", "cm", "m"), "1.5")
        self.assertEqual(convert_exact_quantity("1", "km/h", "m/s"), "5/18")
        self.assertEqual(convert_exact_quantity("3/4", "kg", "g"), "750")
        self.assertEqual(convert_exact_quantity("1", "L", "mL"), "1000")
        self.assertEqual(convert_exact_quantity("20", "degC", "K"), "293.15")
        self.assertEqual(convert_exact_quantity("32", "degF", "K"), "273.15")
        self.assertEqual(convert_exact_quantity("212", "degF", "degC"), "100")
        self.assertEqual(convert_exact_quantity("-40", "degC", "degF"), "-40")
        self.assertEqual(convert_exact_quantity("1", "mi", "km"), "1.609344")
        self.assertEqual(convert_exact_quantity("1", "atm", "Pa"), "101325")

    def test_unit_conversion_refuses_guessing_and_incompatible_dimensions(self):
        from fahmyar_core.typed_ir_v2 import convert_exact_quantity
        with self.assertRaisesRegex(ValueError, "conversion_dimension_mismatch"):
            convert_exact_quantity("1", "m", "s")
        with self.assertRaisesRegex(ValueError, "conversion_not_explicitly_supported"):
            convert_exact_quantity("180", "deg", "rad")
        with self.assertRaisesRegex(ValueError, "conversion_semantic_mismatch"):
            convert_exact_quantity("1", "item", "person")
        with self.assertRaisesRegex(TypeError, "conversion_requires_exact_numeric_input"):
            convert_exact_quantity(0.1, "m", "cm")

    def test_leading_zero_and_signed_zero_are_rejected(self):
        for value in ("01", "-0", "1.0", "1e3", "NaN"):
            with self.subTest(value=value):
                result = validate_typed_ir_v2(TypedMathIRV2(
                    "2.0", "number", quantities=(IRV2Quantity("q", value),)
                ))
                self.assertFalse(result.valid)

    def test_unknown_reference_fails_closed(self):
        ir = self.make_ir()
        bad = TypedMathIRV2(**{**ir.__dict__, "unknowns": ("missing",)})
        result = validate_typed_ir_v2(bad)
        self.assertFalse(result.valid)
        self.assertIn("unknown_variable_reference", result.errors)

    def test_duplicate_ids_across_object_kinds_fail(self):
        ir = TypedMathIRV2(
            "2.0", "duplicate",
            variables=(IRV2Variable("same", "x"),),
            quantities=(IRV2Quantity("same", "2"),),
        )
        self.assertIn("duplicate_ir_object_id", validate_typed_ir_v2(ir).errors)

    def test_schema_rejects_malformed_object_identifier(self):
        import json
        from jsonschema import Draft202012Validator
        from fahmyar_core.typed_ir_v2 import IR_V2_SCHEMA_PATH
        schema = json.loads(IR_V2_SCHEMA_PATH.read_text(encoding="utf-8"))
        payload = TypedMathIRV2("2.0", "id_test", variables=(IRV2Variable("bad id", "x"),)).to_dict()
        self.assertTrue(list(Draft202012Validator(schema).iter_errors(payload)))

    def test_duplicate_variable_symbols_fail(self):
        ir = TypedMathIRV2(
            "2.0", "duplicate",
            variables=(IRV2Variable("v1", "x"), IRV2Variable("v2", "x")),
        )
        self.assertIn("duplicate_variable_symbol", validate_typed_ir_v2(ir).errors)

    def test_quantity_value_must_be_exact_number(self):
        ir = self.make_ir()
        q = IRV2Quantity("q_1", "12 apples", "item", (("count", 1),))
        bad = TypedMathIRV2(**{**ir.__dict__, "quantities": (q,)})
        self.assertIn(
            "quantity_value_not_canonical_exact_number",
            validate_typed_ir_v2(bad).errors,
        )

    def test_entity_quantity_reference_must_resolve(self):
        ir = self.make_ir()
        entity = IRV2Entity("e_a", "Ali", "person", ("missing",))
        bad = TypedMathIRV2(**{**ir.__dict__, "entities": (entity,)})
        self.assertIn("entity_quantity_reference_unresolved", validate_typed_ir_v2(bad).errors)

    def test_relation_reference_must_resolve(self):
        ir = self.make_ir()
        relation = IRV2Relation("r_1", "multiple_of", ("missing",), ("q_1",))
        bad = TypedMathIRV2(**{**ir.__dict__, "relations": (relation,)})
        self.assertIn("relation_reference_unresolved", validate_typed_ir_v2(bad).errors)

    def test_relation_arity_is_checked(self):
        relation = IRV2Relation("r1", "sum_of", ("v1",), ("v2",))
        ir = TypedMathIRV2(
            "2.0", "sum",
            variables=(IRV2Variable("v1", "x"), IRV2Variable("v2", "y")),
            relations=(relation,),
        )
        self.assertIn("relation_arity_invalid", validate_typed_ir_v2(ir).errors)

    def test_dimension_duplicates_and_zero_powers_fail(self):
        for dimension in ((("L", 1), ("L", 2)), (("L", 0),), (("weird", 1),)):
            with self.subTest(dimension=dimension):
                ir = TypedMathIRV2(
                    "2.0", "dimension",
                    quantities=(IRV2Quantity("q", "1", None, dimension),),
                )
                result = validate_typed_ir_v2(ir)
                self.assertTrue(
                    {"duplicate_dimension_axis", "invalid_dimension_vector"} & set(result.errors)
                )

    def test_unit_dimension_mismatch_fails(self):
        ir = TypedMathIRV2(
            "2.0", "unit",
            quantities=(IRV2Quantity("q", "3", "m", (("T", 1),)),),
        )
        self.assertIn("unit_dimension_mismatch", validate_typed_ir_v2(ir).errors)

    def test_unknown_unit_fails_closed(self):
        ir = TypedMathIRV2(
            "2.0", "unit", quantities=(IRV2Quantity("q", "3", "furlong"),)
        )
        self.assertIn("unsupported_quantity_unit", validate_typed_ir_v2(ir).errors)

    def test_source_spans_bind_to_known_source_ids(self):
        span = IRV2SourceSpan("input_a", 1, 3)
        ir = TypedMathIRV2("2.0", "span", source_spans=(span,))
        result = validate_typed_ir_v2(ir, source_lengths={"input_b": 5})
        self.assertIn("source_span_source_unresolved", result.errors)

    def test_source_spans_are_bounded(self):
        span = IRV2SourceSpan("input_a", 0, 5)
        ir = TypedMathIRV2("2.0", "span", source_spans=(span,))
        result = validate_typed_ir_v2(ir, source_lengths={"input_a": 4})
        self.assertIn("source_span_out_of_bounds", result.errors)

    def test_raw_text_presence_is_rejected(self):
        ir = TypedMathIRV2("2.0", "private", raw_text_present=True)
        self.assertIn("raw_text_must_not_be_stored_in_ir", validate_typed_ir_v2(ir).errors)

    def test_wrong_version_is_rejected(self):
        result = validate_typed_ir_v2(TypedMathIRV2("1.0", "old"))
        self.assertIn("unsupported_ir_version", result.errors)

    def test_ambiguity_requires_clarification_warning(self):
        ir = TypedMathIRV2("2.0", "solve", ambiguity_flags=("unit_missing",))
        result = validate_typed_ir_v2(ir)
        self.assertTrue(result.valid, result.errors)
        self.assertIn("clarification_required", result.warnings)

    def test_constraint_expression_is_safely_parsed_and_bound_to_declared_variables(self):
        valid = TypedMathIRV2(
            "2.0", "safe_expr",
            variables=(IRV2Variable("v_x", "x"),),
            constraints=(IRV2Constraint("c1", "equation", "x^2 = 9", ("v_x",)),),
        )
        self.assertTrue(validate_typed_ir_v2(valid).valid)
        invalid_call = TypedMathIRV2(
            "2.0", "unsafe",
            variables=(IRV2Variable("v_x", "x"),),
            constraints=(IRV2Constraint("c1", "equation", "__import__('os') = x", ("v_x",)),),
        )
        self.assertIn("constraint_function_not_allowlisted", validate_typed_ir_v2(invalid_call).errors)
        unknown = TypedMathIRV2(
            "2.0", "unknown",
            variables=(IRV2Variable("v_x", "x"),),
            constraints=(IRV2Constraint("c1", "equation", "x + y = 1", ("v_x",)),),
        )
        self.assertIn("constraint_symbol_unresolved", validate_typed_ir_v2(unknown).errors)

    def test_constraint_parser_bounds_nesting_and_allows_bounded_negative_powers(self):
        valid = TypedMathIRV2(
            "2.0", "negative_power",
            variables=(IRV2Variable("v_x", "x"),),
            constraints=(IRV2Constraint("c1", "equation", "x^-2 = 1", ("v_x",)),),
        )
        self.assertTrue(validate_typed_ir_v2(valid).valid)
        deep = "(" * 60 + "x" + ")" * 60 + " = 1"
        invalid = TypedMathIRV2(
            "2.0", "deep",
            variables=(IRV2Variable("v_x", "x"),),
            constraints=(IRV2Constraint("c1", "equation", deep, ("v_x",)),),
        )
        self.assertIn("constraint_expression_complexity_exceeded", validate_typed_ir_v2(invalid).errors)

    def test_constraint_kind_and_reference_consistency(self):
        mismatch = TypedMathIRV2(
            "2.0", "mismatch",
            variables=(IRV2Variable("v_x", "x"), IRV2Variable("v_y", "y")),
            constraints=(IRV2Constraint("c1", "equation", "x = 1", ("v_x", "v_y")),),
        )
        self.assertIn("constraint_variable_reference_mismatch", validate_typed_ir_v2(mismatch).errors)
        malformed = TypedMathIRV2(
            "2.0", "malformed",
            constraints=(IRV2Constraint("c1", "equation", "x + = 2", ()),),
        )
        self.assertIn("constraint_expression_syntax_invalid", validate_typed_ir_v2(malformed).errors)

    def test_v1_adapter_migrates_without_raw_source_text(self):
        span = SourceSpan("legacy", 0, 2)
        legacy = TypedMathIR(
            "1.0", "solve",
            variables=(Variable("v_x", "x", "real", "m"),),
            knowns=(Known("k1", "2", "m", span),),
            unknowns=("v_x",),
            constraints=(Constraint("c1", "equation", "x = 2", ("v_x",), span),),
            source_spans=(span,),
            raw_text_present=False,
        )
        migrated = migrate_typed_ir_v1_to_v2(legacy)
        self.assertEqual(migrated.ir.schema_version, "2.0")
        self.assertEqual(migrated.ir.quantities[0].dimension, (("L", 1),))
        self.assertFalse(migrated.ir.raw_text_present)

    def test_v1_adapter_marks_unknown_units_ambiguous_without_guessing(self):
        span = SourceSpan("legacy_unknown_unit", 0, 1)
        legacy = TypedMathIR(
            "1.0", "solve",
            knowns=(Known("k_unknown", "2", "furlong", span),),
            raw_text_present=False,
        )
        migrated = migrate_typed_ir_v1_to_v2(legacy)
        self.assertIsNone(migrated.ir.quantities[0].unit)
        self.assertIn("legacy_quantity_unit_unmapped:k_unknown", migrated.ir.ambiguity_flags)
        self.assertIn("legacy_quantity_unit_unmapped:k_unknown", migrated.warnings)
        self.assertIn("clarification_required", validate_typed_ir_v2(migrated.ir).warnings)

    def test_v1_adapter_rejects_raw_text_flag(self):
        legacy = TypedMathIR("1.0", "solve", raw_text_present=True)
        with self.assertRaises(ValueError):
            migrate_typed_ir_v1_to_v2(legacy)


if __name__ == "__main__":
    unittest.main()
