import unittest

from fahmyar_core.typed_ir_v2 import (
    IRV2Constraint, IRV2Entity, IRV2Quantity, IRV2Relation,
    IRV2Variable, IR_SCHEMA_V2_VERSION, TypedMathIRV2,
)
from fahmyar_core.typed_ir_v2_operation_adapter import adapt_ir_v2_to_operation_input


class TypedIRV2OperationAdapterTests(unittest.TestCase):
    def test_constraints_and_variables_bind_to_a_system_operation(self):
        ir = TypedMathIRV2(
            IR_SCHEMA_V2_VERSION,
            "system",
            variables=(
                IRV2Variable("v_x", "x"),
                IRV2Variable("v_y", "y"),
            ),
            unknowns=("v_x", "v_y"),
            constraints=(
                IRV2Constraint("c1", "equation", "x + y = 3", ("v_x", "v_y")),
                IRV2Constraint("c2", "equation", "x - y = 1", ("v_x", "v_y")),
            ),
        )
        result = adapt_ir_v2_to_operation_input(
            ir,
            "school.solve_system",
            {
                "equations": [{"ref": "c1"}, {"ref": "c2"}],
                "variables": [{"ref": "v_x"}, {"ref": "v_y"}],
            },
        )
        self.assertEqual(result.status, "ADAPTED", result.errors)
        self.assertEqual(result.data, {
            "equations": ["x + y = 3", "x - y = 1"],
            "variables": ["x", "y"],
        })

    def test_relations_compile_into_bounded_equations(self):
        ir = TypedMathIRV2(
            IR_SCHEMA_V2_VERSION,
            "equation",
            variables=(IRV2Variable("v_x", "x"),),
            quantities=(IRV2Quantity("q_2", "2"),),
            relations=(IRV2Relation("r1", "equals", ("v_x",), ("q_2",)),),
        )
        result = adapt_ir_v2_to_operation_input(
            ir,
            "school.solve_equation",
            {"equation": {"ref": "r1"}, "variable": {"ref": "v_x"}},
            constants={"domain": "real"},
        )
        self.assertEqual(result.status, "ADAPTED", result.errors)
        self.assertEqual(result.data["equation"], "x = 2")

    def test_quantity_units_must_be_explicitly_converted(self):
        ir = TypedMathIRV2(
            IR_SCHEMA_V2_VERSION,
            "percentage",
            quantities=(
                IRV2Quantity("q_percent", "25"),
                IRV2Quantity("q_cm", "150", "cm", (("L", 1),)),
            ),
        )
        rejected = adapt_ir_v2_to_operation_input(
            ir,
            "percentage.of",
            {"percent": {"ref": "q_percent"}, "value": {"ref": "q_cm"}},
        )
        self.assertEqual(rejected.status, "REJECTED")
        self.assertIn("unit_bearing_quantity_requires_explicit_target_unit", rejected.errors)
        adapted = adapt_ir_v2_to_operation_input(
            ir,
            "percentage.of",
            {
                "percent": {"ref": "q_percent"},
                "value": {"ref": "q_cm", "unit": "m"},
            },
        )
        self.assertEqual(adapted.status, "ADAPTED", adapted.errors)
        self.assertEqual(adapted.data["value"], "1.5")
        self.assertEqual(adapted.unit_context, {"value": "m"})

    def test_ambiguity_and_unreviewed_literals_fail_closed(self):
        ir = TypedMathIRV2(
            IR_SCHEMA_V2_VERSION, "ambiguous",
            variables=(IRV2Variable("v_x", "x"),),
            ambiguity_flags=("unit_unclear",),
        )
        ambiguous = adapt_ir_v2_to_operation_input(
            ir, "school.solve_equation",
            {"equation": {"ref": "c_missing"}, "variable": {"ref": "v_x"}},
        )
        self.assertEqual(ambiguous.status, "CLARIFICATION_REQUIRED")
        clean = TypedMathIRV2(
            IR_SCHEMA_V2_VERSION, "simple",
            variables=(IRV2Variable("v_x", "x"),),
            constraints=(IRV2Constraint("c1", "equation", "x = 2", ("v_x",)),),
        )
        literal = adapt_ir_v2_to_operation_input(
            clean, "school.solve_equation",
            {"equation": {"ref": "c1"}, "variable": {"ref": "v_x"}},
            constants={"domain": "made_up_domain"},
        )
        self.assertEqual(literal.status, "REJECTED")
        self.assertIn("unreviewed_operation_constant:domain", literal.errors)

    def test_verified_node_output_can_feed_next_operation(self):
        ir = TypedMathIRV2(
            IR_SCHEMA_V2_VERSION, "chained_calculation",
            quantities=(
                IRV2Quantity("q_percent", "25"),
                IRV2Quantity("q_total", "80"),
            ),
        )
        result = adapt_ir_v2_to_operation_input(
            ir,
            "arithmetic.sqrt",
            {"value": {"node_output": {"node_id": "percent", "path": ["exact"]}}},
            node_outputs={
                "percent": {
                    "verification_status": "PASS",
                    "result": {"exact": "20", "decimal_approximation": "20"},
                }
            },
        )
        self.assertEqual(result.status, "ADAPTED", result.errors)
        self.assertEqual(result.data, {"value": "20"})

    def test_unverified_or_non_exact_node_output_is_rejected(self):
        ir = TypedMathIRV2(IR_SCHEMA_V2_VERSION, "chained_calculation")
        binding = {"value": {"node_output": {"node_id": "step1", "path": ["exact"]}}}
        unverified = adapt_ir_v2_to_operation_input(
            ir, "arithmetic.sqrt", binding,
            node_outputs={"step1": {"verification_status": "UNKNOWN", "result": {"exact": "20"}}},
        )
        self.assertEqual(unverified.status, "REJECTED")
        self.assertIn("node_output_not_independently_verified", unverified.errors)
        approximate = adapt_ir_v2_to_operation_input(
            ir, "arithmetic.sqrt", binding,
            node_outputs={"step1": {"verification_status": "PASS", "result": {"exact": 20.0}}},
        )
        self.assertEqual(approximate.status, "REJECTED")
        self.assertIn("node_output_not_exact_scalar", approximate.errors)

    def test_raw_text_is_never_passed_through(self):
        ir = TypedMathIRV2(
            IR_SCHEMA_V2_VERSION, "unsafe",
            variables=(IRV2Variable("v_x", "x"),),
            constraints=(IRV2Constraint("c1", "equation", "x = 2", ("v_x",)),),
            raw_text_present=True,
        )
        result = adapt_ir_v2_to_operation_input(
            ir, "school.solve_equation",
            {"equation": {"ref": "c1"}, "variable": {"ref": "v_x"}},
        )
        self.assertEqual(result.status, "REJECTED")
        self.assertTrue(any("raw_text_must_not_be_stored_in_ir" in error for error in result.errors))


if __name__ == "__main__":
    unittest.main()
