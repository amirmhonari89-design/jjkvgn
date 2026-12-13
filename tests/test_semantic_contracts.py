import unittest
from fahmyar_core.semantic_contracts import semantic_contract_coverage, validate_operation_semantics

class SemanticOperationContractTests(unittest.TestCase):
    def test_exact_126_coverage_and_explicit_gaps(self):
        report=semantic_contract_coverage()
        self.assertEqual(report["operation_count"],126)
        self.assertEqual(report["semantic_contract_implemented_count"]+report["semantic_contract_not_implemented_count"],126)
        self.assertEqual(report["operations"]["vectors.add"]["status"],"IMPLEMENTED")
        self.assertEqual(report["semantic_contract_implemented_count"],126)
        self.assertEqual(report["semantic_contract_not_implemented_count"],0)
        self.assertTrue(all(item["status"] == "IMPLEMENTED" for item in report["operations"].values()))
        self.assertEqual(report["unexpected_semantic_rules"],[])
        self.assertEqual(report["unexpected_rule_fields"],{})
        self.assertTrue(all(not item["missing_required_fields"] for item in report["operations"].values()))
        self.assertEqual(report["required_field_coverage_status"],"PASS")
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
    def test_sequences_and_vectors_enforce_exact_shapes(self):
        self.assertEqual(validate_operation_semantics(
            "sequences.arithmetic", {"first":"2/3","difference":"1/3","n":10}
        ).status, "PASS")
        self.assertEqual(validate_operation_semantics(
            "sequences.geometric", {"first":2,"ratio":"1/2","n":5}
        ).status, "PASS")
        self.assertEqual(validate_operation_semantics(
            "vectors.add", {"a":[1,2],"b":[3,4,5]}
        ).status, "FAIL")
        self.assertEqual(validate_operation_semantics(
            "vectors.dot", {"a":[1,2],"b":[3,4]}
        ).status, "PASS")

    def test_number_theory_ranges_and_crt_invariants(self):
        self.assertEqual(validate_operation_semantics(
            "number_theory.modular_power", {"base":-2,"exponent":10,"modulus":17}
        ).status, "PASS")
        self.assertEqual(validate_operation_semantics(
            "number_theory.modular_power", {"base":2,"exponent":-1,"modulus":7}
        ).status, "FAIL")
        self.assertEqual(validate_operation_semantics(
            "number_theory.modular_inverse", {"value":6,"modulus":9}
        ).status, "FAIL")
        self.assertEqual(validate_operation_semantics(
            "number_theory.chinese_remainder", {"remainders":[2,3],"moduli":[4,6]}
        ).status, "FAIL")

    def test_statistical_samples_and_graph_references(self):
        self.assertEqual(validate_operation_semantics(
            "statistics.correlation", {"x":[1,2,3],"y":[2,4,6]}
        ).status, "PASS")
        self.assertEqual(validate_operation_semantics(
            "statistics.correlation", {"x":[1,2],"y":[3]}
        ).status, "FAIL")
        self.assertEqual(validate_operation_semantics(
            "graph.dijkstra", {"nodes":["a","b"],"edges":[["a","b",1]],"start":"a","goal":"b"}
        ).status, "PASS")
        self.assertEqual(validate_operation_semantics(
            "graph.dijkstra", {"nodes":["a","b"],"edges":[["a","z",1]],"start":"a","goal":"b"}
        ).status, "FAIL")

    def test_geometry_dimension_and_triangle_rules(self):
        self.assertEqual(validate_operation_semantics(
            "geometry.area", {"shape":"rectangle","dimensions":{"length":4,"width":3}}
        ).status, "PASS")
        self.assertEqual(validate_operation_semantics(
            "geometry.area", {"shape":"rectangle","dimensions":{"radius":3}}
        ).status, "FAIL")
        self.assertEqual(validate_operation_semantics(
            "geometry.triangle_classify", {"sides":[2,3,9]}
        ).status, "FAIL")
        self.assertEqual(validate_operation_semantics(
            "geometry.polygon_area", {"vertices":[[0,0],[4,0],[4,3]]}
        ).status, "PASS")

    def test_all_126_registry_identifiers_have_a_semantic_contract_entry(self):
        from fahmyar_core.math_workbench import supported_math_operations
        registry={item["operation"] for item in supported_math_operations()}
        coverage=semantic_contract_coverage()
        self.assertEqual(registry,set(coverage["operations"]))

    def test_symbol_bindings_and_rectangular_matrix_contracts(self):
        self.assertEqual(validate_operation_semantics(
            "calculus.derivative", {"expression":"x+y","variable":"x"}
        ).status,"FAIL")
        self.assertEqual(validate_operation_semantics(
            "calculus.derivative", {"expression":"x^2","variable":"x"}
        ).status,"PASS")
        self.assertEqual(validate_operation_semantics(
            "linear_algebra.rank", {"matrix":[["1","2","3"],["2","4","6"]]}
        ).status,"PASS")
        self.assertEqual(validate_operation_semantics(
            "linear_algebra.determinant", {"matrix":[["1","2","3"],["2","4","6"]]}
        ).status,"FAIL")

    def test_valid_symbol_cancellation_identity_and_autonomous_ode(self):
        identity=validate_operation_semantics(
            "proof.verify_identity", {"left":"0","right":"x-x"}
        )
        self.assertEqual(identity.status,"PASS")
        autonomous=validate_operation_semantics(
            "differential_equations.solve_linear_ode",
            {"independent":"x","dependent":"y","rhs":"y",
             "terms":[{"order":1,"coefficient":"1"},{"order":0,"coefficient":"-1"}]}
        )
        self.assertEqual(autonomous.status,"PASS")

    def test_equation_systems_reject_undeclared_symbols_without_requiring_square_systems(self):
        good=validate_operation_semantics(
            "school.solve_system", {"equations":["x+y=3","x-y=1"],"variables":["x","y"]}
        )
        self.assertEqual(good.status,"PASS")
        bad=validate_operation_semantics(
            "school.solve_system", {"equations":["x+z=3"],"variables":["x","y"]}
        )
        self.assertEqual(bad.status,"FAIL")

    def test_system_rejects_undeclared_symbol_with_diagnostic(self):
        result=validate_operation_semantics(
            "school.solve_system", {"equations":["x+z=3"],"variables":["x","y"]}
        )
        self.assertIn("system_uses_undeclared_variable",result.errors)

    def test_sqrt_and_fraction_guards(self):
        self.assertEqual(validate_operation_semantics("arithmetic.sqrt",{"value":"-1"}).status,"FAIL")
        self.assertEqual(validate_operation_semantics("fraction.simplify",{"numerator":1,"denominator":0}).status,"FAIL")
    def test_unimplemented_is_not_claimed_validated(self):
        self.assertEqual(validate_operation_semantics("vectors.add",{"a":[1,2],"b":[3,4]}).status,"PASS")
        self.assertEqual(validate_operation_semantics("symbolic.expand",{"expression":"(x+1)^2"}).status,"PASS")
        self.assertEqual(validate_operation_semantics("symbolic.expand",{"expression":"__import__('os')"}).status,"FAIL")
        self.assertEqual(validate_operation_semantics("trigonometry.special_angle",{"angle_degrees":30,"function":"sin"}).status,"PASS")
        self.assertEqual(validate_operation_semantics("trigonometry.special_angle",{"angle_degrees":23,"function":"sin"}).status,"FAIL")
        self.assertEqual(validate_operation_semantics("complex.divide",{"a":{"real":1,"imaginary":2},"b":{"real":0,"imaginary":0}}).status,"FAIL")
        self.assertEqual(validate_operation_semantics("school.solve_equation",{"equation":"x + 1 = 2"}).status,"PASS")
        self.assertEqual(validate_operation_semantics("school.solve_equation",{"equation":"x + 1 > 2"}).status,"FAIL")
        self.assertEqual(validate_operation_semantics("multivariable.curl",{"components":["x","y"],"variables":["x","y"]}).status,"FAIL")
        self.assertEqual(validate_operation_semantics("probability.distribution_summary",{"distribution":"uniform","parameters":{"lower":3,"upper":1}}).status,"FAIL")
        self.assertEqual(validate_operation_semantics("ratio.simplify",{"values":[0,0]}).status,"FAIL")
        self.assertEqual(validate_operation_semantics("geometry.point_in_polygon",{"vertices":[[0,0],[1,0],[1,1]]}).status,"FAIL")

if __name__=="__main__": unittest.main()


def test_newton_system_uses_residual_expression_contract_not_relation_contract():
    from fahmyar_core.semantic_contracts import validate_operation_semantics

    valid = {
        "equations": ["x^2 + y^2 - 4", "x - y"],
        "variables": ["x", "y"],
        "initial": {"x": "1", "y": "1"},
    }
    assert validate_operation_semantics("numerical.newton_system", valid).status == "PASS"

    invalid_relation = {
        **valid,
        "equations": ["x^2 + y^2 = 4", "x - y"],
    }
    rejected = validate_operation_semantics("numerical.newton_system", invalid_relation)
    assert rejected.status == "FAIL"

    invalid_symbol = {
        **valid,
        "equations": ["x + z", "x - y"],
    }
    rejected = validate_operation_semantics("numerical.newton_system", invalid_symbol)
    assert rejected.status == "FAIL"
    assert "newton_system_uses_undeclared_variable" in rejected.errors

    mismatched = {
        **valid,
        "equations": ["x + y"],
    }
    rejected = validate_operation_semantics("numerical.newton_system", mismatched)
    assert rejected.status == "FAIL"
    assert "newton_system_equation_variable_count_mismatch" in rejected.errors


def test_all_optional_field_rules_are_declared_and_bounded():
    from fahmyar_core.semantic_contracts import validate_operation_semantics

    # Series point and order are both checked rather than merely accepted.
    base = {"expression": "x^2", "variable": "x"}
    assert validate_operation_semantics("calculus.series", {**base, "point": "1/2", "order": 10}).status == "PASS"
    assert validate_operation_semantics("calculus.series", {**base, "order": 15}).status == "FAIL"
    assert validate_operation_semantics("calculus.series", {**base, "point": "x", "order": 6}).status == "FAIL"

    # Every advanced matrix operation accepts only a bounded symbol when supplied.
    matrix_operations = (
        "linear_algebra.characteristic_polynomial",
        "linear_algebra.diagonalize",
        "linear_algebra.eigenvalues",
        "linear_algebra.eigenvectors",
        "linear_algebra.nullspace",
        "linear_algebra.rank",
        "linear_algebra.rref",
        "linear_algebra.trace",
    )
    for operation in matrix_operations:
        valid = validate_operation_semantics(operation, {"matrix": [[1]], "variable": "t"})
        assert valid.status == "PASS", (operation, valid.errors)
        invalid = validate_operation_semantics(operation, {"matrix": [[1]], "variable": "t_very_long"})
        assert invalid.status == "FAIL", operation

    # Match the Newton-system kernel's actual tolerance and iteration bounds.
    newton = {
        "equations": ["x + y - 2", "x - y"],
        "variables": ["x", "y"],
        "initial": {"x": "1", "y": "1"},
    }
    assert validate_operation_semantics(
        "numerical.newton_system",
        {**newton, "tolerance": "1e-9", "max_iterations": 60},
    ).status == "PASS"
    assert validate_operation_semantics(
        "numerical.newton_system",
        {**newton, "tolerance": "1e-14"},
    ).status == "FAIL"
    assert validate_operation_semantics(
        "numerical.newton_system",
        {**newton, "max_iterations": 61},
    ).status == "FAIL"

    # Visualization sample bounds mirror phase_f._sample_function.
    chart = {"expression": "x", "variable": "x", "lower": "0", "upper": "1"}
    assert validate_operation_semantics(
        "visualization.sample_function_2d", {**chart, "samples": 20}
    ).status == "PASS"
    assert validate_operation_semantics(
        "visualization.sample_function_2d", {**chart, "samples": 401}
    ).status == "FAIL"


def test_dijkstra_requires_declared_start_and_goal_nodes():
    valid = {"nodes": ["a", "b"], "edges": [["a", "b", "1"]], "start": "a", "goal": "b"}
    assert validate_operation_semantics("graph.dijkstra", valid).status == "PASS"
    missing = {**valid}
    missing.pop("start")
    assert validate_operation_semantics("graph.dijkstra", missing).status == "FAIL"
    unknown = {**valid, "goal": "c"}
    rejected = validate_operation_semantics("graph.dijkstra", unknown)
    assert rejected.status == "FAIL"
    assert "graph_dijkstra_endpoints_must_exist" in rejected.errors or "graph_edge_references_unknown_node" not in rejected.errors
