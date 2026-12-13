"""Phase E/F: independently reasoned contracts, bounds and interaction semantics."""
from __future__ import annotations

import math
from fractions import Fraction

import pytest
from fastapi.testclient import TestClient

from fahmyar_core.math_workbench import solve_math_request, supported_math_operations
from fahmyar_core.api import app
from fahmyar_core.phase_f import interpret_fa_text

client = TestClient(app)


def solve(operation, data):
    return solve_math_request({"operation": operation, "data": data})


def result(operation, data):
    output = solve(operation, data)
    assert output["status"] == "solved", output
    return output["result"]


def test_catalog_counts_include_phases_e_and_f():
    ops = supported_math_operations()
    ids = [row["operation"] for row in ops]
    assert len(ids) == len(set(ids)) == 126
    counts = {p: sum(row["phase"] == p for row in ops) for p in "ABCDEF"}
    assert counts == {"A": 0, "B": 64, "C": 28, "D": 19, "E": 14, "F": 1}


def test_generalized_crt_supports_non_coprime_compatible_moduli():
    out = result("number_theory.chinese_remainder_general", {"remainders": [2, 6], "moduli": [4, 8]})
    assert out["consistent"] is True
    assert out["solution"] == 6 and out["combined_modulus"] == 8
    assert all(out["solution"] % m == a % m for a, m in zip([2, 6], [4, 8]))


def test_generalized_crt_reports_inconsistent_system_without_guessing():
    out = result("number_theory.chinese_remainder_general", {"remainders": [2, 3], "moduli": [4, 6]})
    assert out["consistent"] is False
    assert out["solution"] is None
    assert out["conflict_index"] == 1


def test_generalized_crt_matches_brute_force_for_small_systems():
    for m in range(1, 10):
        for n in range(1, 10):
            for a in range(m):
                for b in range(n):
                    out = result("number_theory.chinese_remainder_general", {"remainders": [a, b], "moduli": [m, n]})
                    brute = next((x for x in range(math.lcm(m, n)) if x % m == a and x % n == b), None)
                    assert out["consistent"] is (brute is not None)
                    if brute is not None:
                        assert out["solution"] % math.lcm(m, n) == brute


def test_euler_totient_matches_gcd_count_for_first_80_integers():
    for n in range(1, 81):
        got = result("number_theory.euler_totient", {"n": n})["phi"]
        expected = sum(math.gcd(k, n) == 1 for k in range(1, n + 1))
        assert got == expected


def test_mobius_values_and_square_factor_behavior():
    assert result("number_theory.mobius", {"n": 1})["mobius"] == 1
    assert result("number_theory.mobius", {"n": 30})["mobius"] == -1
    assert result("number_theory.mobius", {"n": 12})["mobius"] == 0


def test_deterministic_miller_rabin_64_includes_uint64_edge_prime():
    assert result("number_theory.miller_rabin_64", {"n": 18446744073709551557})["is_prime"] is True
    assert result("number_theory.miller_rabin_64", {"n": 18446744073709551615})["is_prime"] is False
    for n in range(0, 1000):
        got = result("number_theory.miller_rabin_64", {"n": n})["is_prime"]
        expected = n >= 2 and all(n % d for d in range(2, math.isqrt(n) + 1))
        assert got is expected


def test_topological_sort_handles_dag_and_cycle():
    dag = result("graph.topological_sort", {"nodes": ["A", "B", "C"], "edges": [["A", "C", 1], ["B", "C", 1]]})
    assert dag["acyclic"] is True
    pos = {node: i for i, node in enumerate(dag["topological_order"])}
    assert pos["A"] < pos["C"] and pos["B"] < pos["C"]
    cyc = result("graph.topological_sort", {"nodes": ["A", "B"], "edges": [["A", "B", 1], ["B", "A", 1]]})
    assert cyc["acyclic"] is False and cyc["topological_order"] is None


def test_kosaraju_scc_splits_two_components():
    out = result("graph.strongly_connected_components", {
        "nodes": ["A", "B", "C", "D"],
        "edges": [["A", "B", 1], ["B", "A", 1], ["B", "C", 1], ["C", "D", 1], ["D", "C", 1]],
    })
    normalized = {frozenset(c) for c in out["components"]}
    assert normalized == {frozenset({"A", "B"}), frozenset({"C", "D"})}


def test_dinic_max_flow_equals_cut_capacity_on_reference_network():
    out = result("graph.maximum_flow", {
        "nodes": ["s", "a", "b", "t"],
        "edges": [["s", "a", 3], ["s", "b", 2], ["a", "b", 1], ["a", "t", 2], ["b", "t", 3]],
        "source": "s", "sink": "t",
    })
    assert out["max_flow"] == 5
    assert sum(edge["capacity"] for edge in out["min_cut_edges"]) == 5


def test_polygon_area_is_exact_and_orientation_is_reported():
    ccw = result("geometry.polygon_area", {"vertices": [[0, 0], [4, 0], [4, 3], [0, 3]]})
    cw = result("geometry.polygon_area", {"vertices": [[0, 3], [4, 3], [4, 0], [0, 0]]})
    assert ccw["area_exact"] == "12" and ccw["orientation"] == "counterclockwise"
    assert cw["area_exact"] == "12" and cw["orientation"] == "clockwise"


def test_polygon_geometry_accepts_persian_decimal_digits():
    out = result("geometry.polygon_area", {"vertices": [["۰", "۰"], ["۴", "۰"], ["۴", "۳"], ["۰", "۳"]]})
    assert out["area_exact"] == "12"


def test_point_in_polygon_distinguishes_inside_outside_and_boundary():
    vertices = [[0, 0], [4, 0], [4, 4], [0, 4]]
    assert result("geometry.point_in_polygon", {"vertices": vertices, "point": [2, 2]})["location"] == "inside"
    assert result("geometry.point_in_polygon", {"vertices": vertices, "point": [5, 2]})["location"] == "outside"
    assert result("geometry.point_in_polygon", {"vertices": vertices, "point": [4, 2]})["location"] == "boundary"


def test_self_intersecting_polygon_is_rejected():
    out = solve("geometry.polygon_area", {"vertices": [[0, 0], [3, 3], [0, 3], [3, 0]]})
    assert out["status"] == "invalid_input"
    assert out["code"] == "self_intersecting_polygon"


def test_adaptive_simpson_integrates_sine_and_reverses_bounds():
    forward = result("numerical.adaptive_simpson_integral", {"expression": "sin(x)", "variable": "x", "lower": "0", "upper": "pi", "tolerance": "1e-8"})
    reverse = result("numerical.adaptive_simpson_integral", {"expression": "sin(x)", "variable": "x", "lower": "pi", "upper": "0", "tolerance": "1e-8"})
    assert abs(float(forward["value_approx"]) - 2) < 1e-8
    assert abs(float(reverse["value_approx"]) + 2) < 1e-8
    assert float(forward["estimated_absolute_error"]) <= 1e-8


def test_adaptive_simpson_rejects_nonconvergence_or_singular_endpoint():
    out = solve("numerical.adaptive_simpson_integral", {"expression": "1/sqrt(x)", "variable": "x", "lower": "0", "upper": "1", "max_depth": 8})
    assert out["status"] == "unsupported_scope"


def test_partial_pivot_linear_solver_reports_solution_residual_and_condition():
    out = result("numerical.linear_solve", {"matrix": [[3, 2], [1, 2]], "vector": [5, 5]})
    solution = [float(v) for v in out["solution_approx"]]
    assert solution == pytest.approx([0, 2.5])
    assert float(out["residual_inf"]) < 1e-12
    assert float(out["condition_estimate_inf"]) >= 1


def test_linear_solver_rejects_singular_matrix():
    out = solve("numerical.linear_solve", {"matrix": [[1, 2], [2, 4]], "vector": [3, 6]})
    assert out["status"] == "unsupported_scope"
    assert out["code"] == "singular_matrix"


def test_student_t_interval_matches_reference_critical_value():
    out = result("statistics.mean_t_interval", {"sample_mean": "10", "sample_standard_deviation": "2", "sample_size": 20, "confidence": "0.95"})
    assert float(out["t_critical"]) == pytest.approx(2.093024054, rel=1e-7)
    assert float(out["lower"]) < 10 < float(out["upper"])


def test_one_sample_t_test_has_bounded_p_value():
    out = result("statistics.one_sample_t_test", {"sample_mean": "10", "hypothesized_mean": "9", "sample_standard_deviation": "2", "sample_size": 20, "alternative": "two-sided"})
    assert float(out["p_value_approx"]) == pytest.approx(0.038, abs=0.004)
    assert out["degrees_of_freedom"] == 19


def test_welch_test_does_not_assume_equal_variances():
    out = result("statistics.welch_t_test", {"sample_a": [4, 5, 6, 5, 7], "sample_b": [2, 3, 4, 3, 5], "alternative": "two-sided"})
    assert float(out["degrees_of_freedom_approx"]) > 1
    assert 0 <= float(out["p_value_approx"]) <= 1
    assert out["method"] == "welch_two_sample_t_test"


def test_function_sampler_marks_singular_samples_as_gaps():
    out = result("visualization.sample_function_2d", {"expression": "1/x", "variable": "x", "lower": "-1", "upper": "1", "samples": 20})
    assert len(out["points"]) == 21
    assert any(point["y"] is None for point in out["points"])
    assert out["valid_samples"] < out["requested_samples"]


def test_persian_intent_parser_only_proposes_and_requires_confirmation():
    proposal = interpret_fa_text("مشتق x^2 را نسبت به x بگیر")
    assert proposal["status"] == "proposal_ready"
    assert proposal["requires_confirmation"] is True
    assert proposal["operation"] == "calculus.derivative"
    assert proposal["data"] == {"expression": "x^2", "variable": "x", "order": 1}
    assert "result" not in proposal


def test_persian_intent_parser_abstains_on_ambiguous_request():
    proposal = interpret_fa_text("این را حل کن")
    assert proposal["status"] == "not_interpreted"
    assert proposal["candidates"] == []
    assert proposal["requires_confirmation"] is True


def test_interpret_api_returns_proposal_without_solving():
    response = client.post("/api/math/interpret-fa", json={"text": "معادله x^2-5x+6=0 را حل کن"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "proposal_ready"
    assert payload["requires_confirmation"] is True
    assert payload["operation"] == "school.solve_equation"
    assert "result" not in payload


def test_interpret_api_rejects_extra_fields_and_does_not_reflect_text_on_failure():
    response = client.post("/api/math/interpret-fa", json={"text": "x^2 را ساده کن", "extra": "secret"})
    assert response.status_code == 422
    assert "secret" not in response.text


def test_ui_exposes_all_phase_e_and_f_operations_and_templates():
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    html = (root / "web/index.html").read_text(encoding="utf-8")
    js = (root / "web/app.js").read_text(encoding="utf-8")
    select = html.split('<select id="mathOperation"', 1)[1].split('</select>', 1)[0]
    ui_ids = set(re.findall(r'<option value="([a-z0-9_.]+)">', select))
    start = js.index('const mathExamples = {')
    end = js.index('\n};', start)
    templates = set(re.findall(r"^\s*'([^']+)':\s*\{", js[start:end], re.M))
    ids = {row["operation"] for row in supported_math_operations()}
    assert ui_ids == templates == ids
    assert len(ids) == 126


def test_plot_ui_uses_safe_svg_dom_construction_only():
    from pathlib import Path
    script = (Path(__file__).resolve().parents[1] / "web/app.js").read_text(encoding="utf-8")
    assert "createElementNS" in script
    for forbidden in ("innerHTML", "outerHTML", "eval(", "new Function", "localStorage"):
        assert forbidden not in script


def test_linear_ode_rhs_uses_the_same_symbol_as_independent_variable():
    output = solve("differential_equations.solve_linear_ode", {
        "independent": "x",
        "dependent": "y",
        "rhs": "x",
        "terms": [
            {"order": 2, "coefficient": "1"},
            {"order": 0, "coefficient": "1"},
        ],
        "initial_conditions": [
            {"order": 0, "point": "0", "value": "1"},
            {"order": 1, "point": "0", "value": "0"},
        ],
    })
    assert output["status"] == "solved", output
    assert output["result"]["verified_by_substitution"] is True
