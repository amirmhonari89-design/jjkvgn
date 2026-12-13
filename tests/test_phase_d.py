"""Phase D numerical/logic/inference kernels: functional and fail-closed tests."""
from __future__ import annotations

import math

import pytest

from fahmyar_core.math_workbench import solve_math_request, supported_math_operations


def solve(operation, data):
    return solve_math_request({"operation": operation, "data": data})


def result(operation, data):
    output = solve(operation, data)
    assert output["status"] == "solved", output
    assert output["phase"] == "D"
    return output["result"]


def test_catalog_phase_counts_and_unique_ids():
    ops = supported_math_operations()
    ids = [item["operation"] for item in ops]
    assert len(ids) == len(set(ids)) == 126
    counts = {phase: sum(item["phase"] == phase for item in ops) for phase in "ABCDEF"}
    assert counts == {"A": 0, "B": 64, "C": 28, "D": 19, "E": 14, "F": 1}
    assert sum(item["phase"] == "D" for item in ops) == 19


def test_bisection_and_newton_root_approximations():
    b = result("numerical.bisection", {"expression": "x^2-2", "variable": "x", "lower": "1", "upper": "2"})
    n = result("numerical.newton", {"expression": "x^2-2", "variable": "x", "initial": "1.5"})
    assert abs(float(b["root_approx"]) - math.sqrt(2)) < 1e-9
    assert abs(float(n["root_approx"]) - math.sqrt(2)) < 1e-10
    assert abs(float(b["residual"])) < 1e-9
    assert n["method"] == "newton"


def test_bisection_requires_a_sign_changing_bracket():
    out = solve("numerical.bisection", {"expression": "x^2+1", "variable": "x", "lower": "0", "upper": "1"})
    assert out["status"] == "unsupported_scope"
    assert out["code"] == "root_not_bracketed"


def test_newton_stops_when_derivative_is_zero():
    out = solve("numerical.newton", {"expression": "x^2+1", "variable": "x", "initial": "0"})
    assert out["status"] == "unsupported_scope"
    assert out["code"] == "small_derivative"


def test_numeric_integrators_on_polynomial():
    simpson = result("numerical.simpson_integral", {"expression": "x^3", "variable": "x", "lower": "0", "upper": "1", "subintervals": 20})
    trapezoid = result("numerical.trapezoid_integral", {"expression": "x^2", "variable": "x", "lower": "0", "upper": "1", "subintervals": 100})
    assert abs(float(simpson["value_approx"]) - 0.25) < 1e-12
    assert float(trapezoid["estimated_error"]) > 0
    assert trapezoid["method"] == "composite_trapezoid"


def test_simpson_requires_even_subinterval_count():
    out = solve("numerical.simpson_integral", {"expression": "x^2", "variable": "x", "lower": "0", "upper": "1", "subintervals": 9})
    assert out["status"] == "invalid_input"
    assert out["code"] == "even_subintervals_required"


def test_rk4_ivp_matches_exponential_with_expected_order_accuracy():
    r = result("numerical.rk4_ivp", {"rhs": "y", "independent": "x", "dependent": "y", "x0": "0", "y0": "1", "x_end": "1", "steps": 20})
    assert abs(float(r["y_end_approx"]) - math.e) < 1e-6
    assert r["method"] == "classical_rk4"
    assert r["trajectory_sample"][-1][0] == "1"


def test_newton_system_solves_two_equations():
    r = result("numerical.newton_system", {
        "equations": ["x^2+y^2-5", "x-y-1"], "variables": ["x", "y"],
        "initial": {"x": "2", "y": "1"},
    })
    assert abs(float(r["solution_approx"]["x"]) - 2) < 1e-8
    assert abs(float(r["solution_approx"]["y"]) - 1) < 1e-8


def test_newton_system_rejects_symbol_not_in_variable_list():
    out = solve("numerical.newton_system", {"equations": ["x+y+z", "x-y"], "variables": ["x", "y"], "initial": {"x": "1", "y": "1"}})
    assert out["status"] == "invalid_input"
    assert out["code"] == "unexpected_variables"


def test_modular_power_matches_python_integer_arithmetic():
    r = result("number_theory.modular_power", {"base": 7, "exponent": 128, "modulus": 13})
    assert r["value"] == str(pow(7, 128, 13))


def test_modular_inverse_is_verified():
    r = result("number_theory.modular_inverse", {"value": 3, "modulus": 11})
    assert int(r["inverse"]) == 4
    assert (3 * int(r["inverse"])) % 11 == 1


def test_modular_inverse_rejects_non_coprime_pair():
    out = solve("number_theory.modular_inverse", {"value": 6, "modulus": 9})
    assert out["status"] == "unsupported_scope"
    assert out["code"] == "inverse_not_exists"


def test_chinese_remainder_solution_and_residues():
    r = result("number_theory.chinese_remainder", {"remainders": [2, 3, 2], "moduli": [3, 5, 7]})
    assert r["least_nonnegative_solution"] == "23"
    assert r["verified_residues"] == ["2", "3", "2"]


def test_chinese_remainder_rejects_non_coprime_moduli():
    out = solve("number_theory.chinese_remainder", {"remainders": [1, 2], "moduli": [4, 6]})
    assert out["status"] == "unsupported_scope"
    assert out["code"] == "non_coprime_moduli"


def test_divisors_and_integer_partition_counts():
    d = result("number_theory.divisors", {"value": 36})
    p = result("combinatorics.integer_partitions", {"n": 20})
    assert d["divisors"] == ["1", "2", "3", "4", "6", "9", "12", "18", "36"]
    assert p["partition_count"] == "627"


def test_directed_dijkstra_and_unreachable_path():
    data = {"nodes": ["A", "B", "C"], "edges": [["A", "B", 2], ["B", "C", 3], ["A", "C", 10]], "start": "A", "goal": "C"}
    r = result("graph.dijkstra", data)
    assert r["path"] == ["A", "B", "C"]
    assert r["distance"] == "5"
    reverse = result("graph.dijkstra", {**data, "start": "C", "goal": "A"})
    assert reverse["path"] is None


def test_kruskal_returns_minimum_spanning_tree_or_forest():
    r = result("graph.minimum_spanning_tree", {"nodes": ["A", "B", "C"], "edges": [["A", "B", 2], ["B", "C", 3], ["A", "C", 10]]})
    assert r["total_weight"] == "5"
    assert r["connected"] is True
    assert len(r["edges"]) == 2


def test_logic_truth_table_detects_tautology_and_contradiction():
    tautology = result("logic.truth_table", {"expression": "(p -> q) <-> (!q -> !p)"})
    contradiction = result("logic.truth_table", {"expression": "p & !p"})
    assert tautology["tautology"] is True and tautology["row_count"] == 4
    assert contradiction["contradiction"] is True and contradiction["satisfiable"] is False


def test_logic_truth_table_caps_variables_and_rejects_injection():
    too_many = solve("logic.truth_table", {"expression": "a&b&c&d&e&f&g&h&i"})
    injected = solve("logic.truth_table", {"expression": "p;__import__('os')"})
    assert too_many["status"] == "unsupported_scope"
    assert injected["status"] == "invalid_input"


def test_inferential_statistics_return_assumptions_and_methods():
    mean = result("statistics.mean_z_interval", {"sample_mean": "10", "population_sigma": "2", "sample_size": 100, "confidence": "0.95"})
    wilson = result("statistics.proportion_wilson_interval", {"successes": 56, "sample_size": 100, "confidence": "0.95"})
    test = result("statistics.one_sample_z_test", {"sample_mean": "10", "hypothesized_mean": "9", "population_sigma": "2", "sample_size": 25, "alternative": "two-sided"})
    assert abs(float(mean["lower"]) - 9.6080072) < 1e-6
    assert 0 < float(wilson["lower"]) < 0.56 < float(wilson["upper"]) < 1
    assert abs(float(test["z_statistic"]) - 2.5) < 1e-12
    assert abs(float(test["p_value_approx"]) - 0.01241933065) < 1e-10


def test_inference_rejects_unsupported_confidence_level():
    out = solve("statistics.mean_z_interval", {"sample_mean": "10", "population_sigma": "2", "sample_size": 100, "confidence": "0.92"})
    assert out["status"] == "unsupported_scope"
    assert out["code"] == "unsupported_confidence"


def test_symbolic_identity_verifier_reports_bounded_scope():
    yes = result("proof.verify_identity", {"left": "(x^2-1)/(x-1)", "right": "x+1"})
    no = result("proof.verify_identity", {"left": "x^2+1", "right": "x+1"})
    assert yes["verified"] is True and yes["residual"] == "0"
    assert no["verified"] is False
    assert "اثبات‌گر صوری عمومی نیست" in " ".join(yes["limitations"])


def test_triangle_classification_and_invalid_triangle():
    r = result("geometry.triangle_classify", {"sides": [3, 4, 5]})
    assert r["side_classification"] == "scalene"
    assert r["angle_classification"] == "right"
    assert abs(float(r["area_approx"]) - 6) < 1e-12
    out = solve("geometry.triangle_classify", {"sides": [1, 2, 3]})
    assert out["status"] == "invalid_input"
    assert out["code"] == "not_a_triangle"


def test_phase_d_rejects_code_like_symbolic_input():
    out = solve("numerical.newton", {"expression": "__import__('os')", "variable": "x", "initial": "1"})
    assert out["status"] == "invalid_input"
    assert "__import__" not in str(out)


def test_phase_d_schema_is_returned_for_every_registered_operation():
    from jsonschema import Draft202012Validator
    from pathlib import Path
    import json
    schema_path = Path(__file__).resolve().parents[1] / "schemas" / "math_workbench_output_v1.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    fixtures = {
        "numerical.bisection": {"expression":"x^2-2","variable":"x","lower":"1","upper":"2"},
        "numerical.newton": {"expression":"x^2-2","variable":"x","initial":"1.5"},
        "numerical.newton_system": {"equations":["x^2+y^2-5","x-y-1"],"variables":["x","y"],"initial":{"x":"2","y":"1"}},
        "numerical.simpson_integral": {"expression":"x^2","variable":"x","lower":"0","upper":"1"},
        "numerical.trapezoid_integral": {"expression":"x^2","variable":"x","lower":"0","upper":"1"},
        "numerical.rk4_ivp": {"rhs":"y","independent":"x","dependent":"y","x0":"0","y0":"1","x_end":"1","steps":8},
        "number_theory.modular_power": {"base":2,"exponent":8,"modulus":13},
        "number_theory.modular_inverse": {"value":3,"modulus":11},
        "number_theory.chinese_remainder": {"remainders":[2,3],"moduli":[3,5]},
        "number_theory.divisors": {"value":12},
        "combinatorics.integer_partitions": {"n":10},
        "graph.dijkstra": {"nodes":["A","B"],"edges":[["A","B",1]],"start":"A","goal":"B"},
        "graph.minimum_spanning_tree": {"nodes":["A","B"],"edges":[["A","B",1]]},
        "logic.truth_table": {"expression":"p|!p"},
        "statistics.mean_z_interval": {"sample_mean":"1","population_sigma":"2","sample_size":10,"confidence":"0.95"},
        "statistics.proportion_wilson_interval": {"successes":5,"sample_size":10,"confidence":"0.95"},
        "statistics.one_sample_z_test": {"sample_mean":"1","hypothesized_mean":"0","population_sigma":"2","sample_size":10,"alternative":"two-sided"},
        "proof.verify_identity": {"left":"x^2","right":"x*x"},
        "geometry.triangle_classify": {"sides":[3,4,5]},
    }
    assert set(fixtures) == {op["operation"] for op in supported_math_operations() if op["phase"] == "D"}
    for operation, data in fixtures.items():
        validator.validate(solve(operation, data))


def test_bisection_does_not_report_convergence_when_iteration_cap_is_too_small():
    out = solve("numerical.bisection", {"expression": "x^2-2", "variable": "x", "lower": "1", "upper": "2", "tolerance": "1e-14", "max_iterations": 1})
    assert out["status"] == "unsupported_scope"
    assert out["code"] == "iteration_limit"


def test_graph_rejects_unhashable_node_ids_without_internal_exception():
    out = solve("graph.dijkstra", {"nodes": [["not", "hashable"]], "edges": [], "start": "A", "goal": "A"})
    assert out["status"] == "invalid_input"
    assert out["code"] == "invalid_graph_nodes"


def test_zero_sigma_confidence_interval_still_validates_other_fields():
    out = solve("statistics.mean_z_interval", {"sample_mean": "4", "population_sigma": "0", "sample_size": 0, "confidence": "0.99"})
    assert out["status"] == "invalid_input"
    assert out["code"] == "integer_out_of_range"


def test_zero_sigma_confidence_interval_rejects_unsupported_confidence():
    out = solve("statistics.mean_z_interval", {"sample_mean": "4", "population_sigma": "0", "sample_size": 10, "confidence": "0.80"})
    assert out["status"] == "unsupported_scope"
    assert out["code"] == "unsupported_confidence"


def test_triangle_classification_uses_exact_decimal_equality_and_angle_test():
    near_equal = result("geometry.triangle_classify", {"sides": ["1", "1.00000000000001", "1.00000000000002"]})
    near_right = result("geometry.triangle_classify", {"sides": ["3", "4", "5.0000000000001"]})
    assert near_equal["side_classification"] == "scalene"
    assert near_right["angle_classification"] == "obtuse"



def test_newton_does_not_confuse_small_step_with_small_residual():
    out = solve("numerical.newton", {"expression": "1e12*(x-1e12)+0.5", "variable": "x", "initial": "1e12", "tolerance": "1e-10"})
    assert out["status"] == "unsupported_scope"
    assert out["code"] == "stagnation_without_convergence"


def test_triangle_heron_area_avoids_intermediate_float_overflow():
    out = result("geometry.triangle_classify", {"sides": ["3e99", "4e99", "5e99"]})
    assert out["angle_classification"] == "right"
    assert math.isfinite(float(out["area_approx"]))
