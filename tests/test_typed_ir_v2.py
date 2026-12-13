import unittest
from fahmyar_core.typed_ir_v2 import (
 IRV2Constraint,IRV2Entity,IRV2Quantity,IRV2Relation,IRV2SourceSpan,
 IRV2Variable,IR_SCHEMA_V2_VERSION,TypedMathIRV2,validate_typed_ir_v2,
)
class TypedMathIRV2Tests(unittest.TestCase):
 def make_ir(self):
  span=IRV2SourceSpan("synthetic_case",0,4)
  return TypedMathIRV2(IR_SCHEMA_V2_VERSION,"solve_word_problem",
   (IRV2Variable("v_x","x","integer"),),
   (IRV2Quantity("q_1","12","item",(("count",1),),span),),
   (IRV2Entity("e_a","Ali","person",("q_1",)),),
   (IRV2Relation("r_1","multiple_of",("e_a",),("q_1",),span),),
   ("v_x",),(IRV2Constraint("c_1","equation","x = 12",("v_x",),span),),(),(span,),(),False)
 def test_valid_structured_ir_passes_without_raw_text(self):
  ir=self.make_ir(); result=validate_typed_ir_v2(ir,4)
  self.assertTrue(result.valid,result.errors); self.assertFalse(ir.to_dict()["raw_text_present"])
 def test_unknown_reference_fails_closed(self):
  ir=self.make_ir(); bad=TypedMathIRV2(**{**ir.__dict__,"unknowns":("missing",)})
  result=validate_typed_ir_v2(bad); self.assertFalse(result.valid); self.assertIn("unknown_variable_reference",result.errors)
 def test_quantity_value_must_be_canonical_decimal(self):
  ir=self.make_ir(); q=IRV2Quantity("q_1","12 apples","item",(("count",1),))
  bad=TypedMathIRV2(**{**ir.__dict__,"quantities":(q,)})
  result=validate_typed_ir_v2(bad); self.assertFalse(result.valid); self.assertIn("quantity_value_not_canonical_decimal",result.errors)
 def test_entity_quantity_reference_must_resolve(self):
  ir=self.make_ir(); e=IRV2Entity("e_a","Ali","person",("missing",))
  bad=TypedMathIRV2(**{**ir.__dict__,"entities":(e,)})
  result=validate_typed_ir_v2(bad); self.assertFalse(result.valid); self.assertIn("entity_quantity_reference_unresolved",result.errors)
 def test_relation_reference_must_resolve(self):
  ir=self.make_ir(); r=IRV2Relation("r_1","multiple_of",("missing",),("q_1",))
  bad=TypedMathIRV2(**{**ir.__dict__,"relations":(r,)})
  result=validate_typed_ir_v2(bad); self.assertFalse(result.valid); self.assertIn("relation_reference_unresolved",result.errors)
 def test_source_spans_are_bounded(self):
  result=validate_typed_ir_v2(self.make_ir(),3)
  self.assertFalse(result.valid); self.assertIn("source_span_out_of_bounds",result.errors)
 def test_ambiguity_requires_clarification_warning(self):
  ir=TypedMathIRV2("2.0","solve",ambiguity_flags=("unit_missing",))
  result=validate_typed_ir_v2(ir); self.assertTrue(result.valid); self.assertIn("clarification_required",result.warnings)
if __name__=="__main__": unittest.main()
