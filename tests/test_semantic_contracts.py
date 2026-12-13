import unittest
from fahmyar_core.semantic_contracts import semantic_contract_coverage, validate_operation_semantics

class SemanticOperationContractTests(unittest.TestCase):
    def test_exact_126_coverage_and_explicit_gaps(self):
        report=semantic_contract_coverage()
        self.assertEqual(report["operation_count"],126)
        self.assertEqual(report["semantic_contract_implemented_count"]+report["semantic_contract_not_implemented_count"],126)
        self.assertEqual(report["operations"]["vectors.add"]["status"],"NOT_IMPLEMENTED")
    def test_probability_bounds(self):
        self.assertEqual(validate_operation_semantics("probability.complement",{"p":"1/3"}).status,"PASS")
        self.assertEqual(validate_operation_semantics("probability.complement",{"p":"4/3"}).status,"FAIL")
    def test_probability_union_invariants(self):
        good={"p_a":"3/4","p_b":"1/2","p_intersection":"1/4"}
        bad={"p_a":"1/4","p_b":"1/4","p_intersection":"1/2"}
        self.assertEqual(validate_operation_semantics("probability.union",good).status,"PASS")
        self.assertEqual(validate_operation_semantics("probability.union",bad).status,"FAIL")
    def test_combinatorics_ranges_and_order(self):
        self.assertEqual(validate_operation_semantics("combinatorics.combination",{"n":8,"r":3}).status,"PASS")
        self.assertEqual(validate_operation_semantics("combinatorics.combination",{"n":3,"r":8}).status,"FAIL")
        self.assertEqual(validate_operation_semantics("combinatorics.combination",{"n":3.0,"r":1}).status,"FAIL")
    def test_sqrt_and_fraction_guards(self):
        self.assertEqual(validate_operation_semantics("arithmetic.sqrt",{"value":"-1"}).status,"FAIL")
        self.assertEqual(validate_operation_semantics("fraction.simplify",{"numerator":1,"denominator":0}).status,"FAIL")
    def test_unimplemented_is_not_claimed_validated(self):
        self.assertEqual(validate_operation_semantics("vectors.add",{"a":[1,2],"b":[3,4]}).status,"NOT_IMPLEMENTED")

if __name__=="__main__": unittest.main()
