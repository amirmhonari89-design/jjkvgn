from __future__ import annotations

import json

from fastapi.testclient import TestClient

from fahmyar_core.api import app
from fahmyar_core.contracts import load_operation_contract_registry
from fahmyar_core.math_workbench import solve_math_request, supported_math_operations
from fahmyar_core.verification import verify_math_result
from fahmyar_core.planner import plan_math_request

client = TestClient(app)


def _sample_data_for_contract(required: list[str], operation: str | None = None) -> dict:
    semantic_samples = {
        "arithmetic.sqrt": {"value":"4"},
        "percentage.of": {"percent":"25","value":"80"},
        "percentage.change": {"old":"40","new":"50"},
        "fraction.simplify": {"numerator":3,"denominator":4},
        "combinatorics.factorial": {"n":5},
        "combinatorics.permutation": {"n":5,"r":2},
        "combinatorics.combination": {"n":5,"r":2},
        "probability.classical": {"favorable":2,"total":5},
        "probability.complement": {"p":"1/3"},
        "probability.union": {"p_a":"1/2","p_b":"1/3","p_intersection":"1/6"},
        "probability.independent_product": {"p_a":"1/2","p_b":"1/3","independent":True},
        "probability.conditional": {"p_intersection":"1/6","p_b":"1/3"},
        "ratio.simplify": {"values":[2,4]},
        "ratio.split": {"values":[1,2],"total":30},
        "statistics.describe": {"values":[1,2,3]},
        "combinatorics.integer_partitions": {"n":5},
        "number_theory.gcd": {"values":[12,18]},
        "number_theory.lcm": {"values":[12,18]},
        "number_theory.is_prime": {"value":17},
        "number_theory.factorize": {"value":60},
        "number_theory.divisors": {"value":36},
        "number_theory.euler_totient": {"n":36},
        "number_theory.mobius": {"n":30},
        "number_theory.miller_rabin_64": {"n":97},
        "number_theory.modular_power": {"base":2,"exponent":10,"modulus":17},
        "number_theory.modular_inverse": {"value":3,"modulus":11},
        "number_theory.chinese_remainder": {"remainders":[2,3],"moduli":[3,5]},
        "number_theory.chinese_remainder_general": {"remainders":[2,6],"moduli":[4,8]},
        "sequences.arithmetic": {"first":2,"difference":3,"n":5},
        "sequences.geometric": {"first":2,"ratio":3,"n":4},
        "vectors.add": {"a":[1,2],"b":[3,4]},
        "vectors.subtract": {"a":[4,5],"b":[1,2]},
        "vectors.dot": {"a":[1,2],"b":[3,4]},
        "vectors.cross": {"a":[1,2],"b":[3,4]},
        "vectors.magnitude": {"a":[3,4]},
        "coordinate_geometry.distance": {"point1":[0,0],"point2":[3,4]},
        "coordinate_geometry.midpoint": {"point1":[0,0],"point2":[2,4]},
        "coordinate_geometry.slope": {"point1":[0,0],"point2":[2,4]},
        "statistics.correlation": {"x":[1,2,3],"y":[2,4,6]},
        "statistics.covariance": {"x":[1,2,3],"y":[2,4,6]},
        "statistics.linear_regression": {"x":[1,2,3],"y":[2,4,6]},
        "graph.topological_sort": {"nodes":["a","b"],"edges":[["a","b",1]]},
        "graph.strongly_connected_components": {"nodes":["a","b"],"edges":[["a","b",1],["b","a",1]]},
        "graph.maximum_flow": {"nodes":["s","t"],"edges":[["s","t",2]],"source":"s","sink":"t"},
        "graph.dijkstra": {"nodes":["a","b"],"edges":[["a","b",1]],"start":"a","goal":"b"},
        "graph.minimum_spanning_tree": {"nodes":["a","b"],"edges":[["a","b",1]]},
        "discrete.shortest_path": {"nodes":["a","b"],"edges":[["a","b",1]],"start":"a","goal":"b"},
        "statistics.mean_t_interval": {"sample_mean":"10","sample_standard_deviation":"2","sample_size":20,"confidence":"0.95"},
        "statistics.one_sample_t_test": {"sample_mean":"10","hypothesized_mean":"9","sample_standard_deviation":"2","sample_size":20,"alternative":"two-sided"},
        "statistics.welch_t_test": {"sample_a":[1,2,3],"sample_b":[2,3,4],"alternative":"two-sided"},
        "statistics.mean_z_interval": {"sample_mean":"10","population_sigma":"2","sample_size":100,"confidence":"0.95"},
        "statistics.one_sample_z_test": {"sample_mean":"10","hypothesized_mean":"9","population_sigma":"2","sample_size":25,"alternative":"two-sided"},
        "statistics.proportion_wilson_interval": {"successes":5,"sample_size":10,"confidence":"0.95"},
        "geometry.area": {"shape":"rectangle","dimensions":{"length":4,"width":3}},
        "geometry.perimeter": {"shape":"rectangle","dimensions":{"length":4,"width":3}},
        "geometry.volume": {"shape":"cube","dimensions":{"side":3}},
        "geometry.surface_area": {"shape":"cube","dimensions":{"side":3}},
        "geometry.polygon_area": {"vertices":[[0,0],[2,0],[2,2],[0,2]]},
        "geometry.point_in_polygon": {"vertices":[[0,0],[2,0],[2,2],[0,2]],"point":[1,1]},
        "geometry.triangle_classify": {"sides":[3,4,5]},

        "arithmetic.evaluate": {"expression":"2 + 2"},
        "algebra.polynomial.simplify": {"expression":"x^2 + 2*x + 1"},
        "algebra.polynomial.derivative": {"expression":"x^3","order":1},
        "algebra.polynomial.evaluate": {"expression":"x^2 + 2*x + 1","at":"2"},
        "algebra.polynomial.solve": {"equation":"x^2 = 4"},
        "algebra.inequality.solve": {"inequality":"x^2 - 4 > 0"},
        "calculus.derivative": {"expression":"x^3 + 2*x","variable":"x","order":1},
        "calculus.integral": {"expression":"x^2","variable":"x","lower":"0","upper":"1"},
        "calculus.limit": {"expression":"(x^2 - 1)/(x - 1)","variable":"x","point":"1","direction":"both"},
        "calculus.series": {"expression":"sin(x)","variable":"x","order":6,"point":"0"},
        "calculus.polynomial.integral": {"expression":"x^2 + 1"},
        "calculus.polynomial.definite_integral": {"expression":"x^2","lower":"0","upper":"1"},
        "symbolic.apart": {"expression":"1/(x*(x+1))"},
        "symbolic.cancel": {"expression":"(x^2-1)/(x-1)"},
        "symbolic.expand": {"expression":"(x+1)^2"},
        "symbolic.factor": {"expression":"x^2 - 1"},
        "symbolic.simplify": {"expression":"x + x"},
        "proof.verify_identity": {"left":"(x+1)^2","right":"x^2+2*x+1"},
        "trigonometry.special_angle": {"angle_degrees":30,"function":"sin"},
        "school.solve_equation": {"equation":"x + 2 = 5","variable":"x","domain":"real"},
        "school.solve_inequality": {"inequality":"x^2 - 4 > 0","variable":"x","domain":"real"},
        "school.solve_system": {"equations":["x+y=3","x-y=1"],"variables":["x","y"]},
        "school.function_domain": {"expression":"sqrt(x)","variable":"x"},
        "school.function_range": {"expression":"x^2","variable":"x","domain":["-1","1"]},
        "school.evaluate_function": {"expression":"x^2+y","substitutions":{"x":"2","y":"3"}},
        "optimization.stationary_points": {"expression":"x^2-4*x","variable":"x"},
        "optimization.minimize_interval": {"expression":"x^2","variable":"x","lower":"-1","upper":"2"},
        "optimization.maximize_interval": {"expression":"-x^2","variable":"x","lower":"-1","upper":"2"},
        "linear_algebra.characteristic_polynomial": {"matrix":[["1","0"],["0","2"]],"variable":"z"},
        "linear_algebra.diagonalize": {"matrix":[["1","0"],["0","2"]]},
        "linear_algebra.eigenvalues": {"matrix":[["1","0"],["0","2"]]},
        "linear_algebra.eigenvectors": {"matrix":[["1","0"],["0","2"]]},
        "linear_algebra.nullspace": {"matrix":[["1","2"],["2","4"]]},
        "linear_algebra.rank": {"matrix":[["1","2"],["2","4"]]},
        "linear_algebra.rref": {"matrix":[["1","2"],["2","4"]]},
        "linear_algebra.trace": {"matrix":[["1","0"],["0","2"]]},
        "linear_algebra.determinant": {"matrix":[[1,2],[3,4]]},
        "linear_algebra.inverse": {"matrix":[[1,0],[0,2]]},
        "linear_algebra.solve_system": {"matrix":[[2,1],[1,-1]],"vector":[5,1]},
        "complex.add": {"a":{"real":"1","imaginary":"2"},"b":{"real":"3","imaginary":"4"}},
        "complex.subtract": {"a":{"real":"1","imaginary":"2"},"b":{"real":"3","imaginary":"4"}},
        "complex.multiply": {"a":{"real":"1","imaginary":"2"},"b":{"real":"3","imaginary":"4"}},
        "complex.divide": {"a":{"real":"1","imaginary":"2"},"b":{"real":"3","imaginary":"4"}},
        "complex.conjugate": {"value":{"real":"1","imaginary":"2"}},
        "complex.modulus": {"value":{"real":"3","imaginary":"4"}},
        "complex.power_integer": {"value":{"real":"1","imaginary":"1"},"exponent":2},
        "logic.truth_table": {"expression":"A & B"},
        "multivariable.gradient": {"expression":"x^2+y^2","variables":["x","y"]},
        "multivariable.hessian": {"expression":"x^2+y^2","variables":["x","y"]},
        "multivariable.laplacian": {"expression":"x^2+y^2","variables":["x","y"]},
        "multivariable.critical_points": {"expression":"x^2+y^2","variables":["x","y"]},
        "multivariable.jacobian": {"expressions":["x^2+y","x-y^2"],"variables":["x","y"]},
        "multivariable.divergence": {"components":["x^2","y^2"],"variables":["x","y"]},
        "multivariable.curl": {"components":["y","z","x"],"variables":["x","y","z"]},
        "multivariable.double_integral": {"expression":"x+y","variables":["x","y"],"bounds":[["0","1"],["0","2"]]},
        "differential_equations.solve_linear_ode": {"independent":"x","dependent":"y","rhs":"x","terms":[{"order":2,"coefficient":"1"},{"order":0,"coefficient":"1"}],"initial_conditions":[{"order":0,"point":"0","value":"1"},{"order":1,"point":"0","value":"0"}]},
        "probability.distribution_summary": {"distribution":"binomial","parameters":{"n":10,"p":"0.4"},"at":"3"},
        "numerical.bisection": {"expression":"x^2-2","variable":"x","lower":"1","upper":"2","tolerance":"0.000001","max_iterations":100},
        "numerical.newton": {"expression":"x^2-2","variable":"x","initial":"1","tolerance":"0.000001","max_iterations":100},
        "numerical.simpson_integral": {"expression":"x^2","variable":"x","lower":"0","upper":"1","subintervals":100},
        "numerical.trapezoid_integral": {"expression":"x^2","variable":"x","lower":"0","upper":"1","subintervals":100},
        "numerical.adaptive_simpson_integral": {"expression":"x^2","variable":"x","lower":"0","upper":"1","tolerance":"0.000001","max_depth":12},
        "numerical.rk4_ivp": {"rhs":"x+y","independent":"x","dependent":"y","x0":"0","y0":"1","x_end":"1","steps":20},
        "numerical.linear_solve": {"matrix":[[2,1],[1,-1]],"vector":[5,1]},
        "numerical.newton_system": {"equations":["x^2+y^2-4","x-y"],"variables":["x","y"],"initial":{"x":"1","y":"1"},"tolerance":"0.000001","max_iterations":40},
        "visualization.sample_function_2d": {"expression":"x^2","variable":"x","lower":"-2","upper":"2","samples":50},
    }
    if operation in semantic_samples:
        return semantic_samples[operation]
    data = {}
    for field in required:
        if field in {"expression", "integrand", "left", "right", "polynomial", "formula", "rhs"}:
            data[field] = "x + 1"
        elif field == "equation":
            data[field] = "x = 1"
        elif field == "inequality":
            data[field] = "x > 1"
        elif field in {"expressions", "components"}:
            data[field] = ["x + 1", "y - 2"]
        elif field == "equations":
            data[field] = ["x = 1"]
        else:
            data[field] = "sample"
    return data


def test_planner_creates_redacted_preview_and_separates_contract_from_value_validation():
    payload = {
        "operation": "calculus.derivative",
        "data": {"expression": "x^3 + 2x", "variable": "x", "order": 1},
    }
    output = plan_math_request(payload)
    rendered = json.dumps(output, ensure_ascii=False)
    assert output["status"] == "planned"
    assert output["planner_version"] == "0.3.0"
    assert output["ir"]["operation"] == "calculus.derivative"
    assert output["ir"]["phase"] == "C"
    assert output["ir"]["assumptions"] == []
    assert output["ir"]["assumption_policy"] == "none_inferred"
    assert output["ir"]["input_contract_status"] == "FIELD_SET_PASS"
    assert output["ir"]["value_validation_status"] == "NOT_RUN"
    assert output["ir"]["parsed_expressions"][0]["symbols"] == ["x"]
    assert output["solver_plan"]["solver_family"] == "symbolic"
    assert output["solver_plan"]["execution_status"] == "NOT_RUN"
    assert output["verification_plan"]["status"] == "NOT_RUN"
    dag = output["planner_dag"]
    assert dag["schema"] == "fahmyar.planner_dag"
    assert dag["version"] == "1.0"
    assert dag["status"] == "PREVIEW_ONLY"
    assert dag["scope"] == "single_operation"
    assert dag["multi_operation_decomposition"] == "NOT_IMPLEMENTED"
    assert dag["execution_performed"] is False
    assert [node["node_id"] for node in dag["nodes"]] == dag["topological_order"]
    assert len(dag["edges"]) == len(dag["nodes"]) - 1
    assert all(node["status"] in {"PASS", "NOT_RUN", "NOT_APPLICABLE"} for node in dag["nodes"])
    assert dag["nodes"][2]["status"] == "NOT_RUN"
    assert dag["nodes"][3]["status"] == "NOT_RUN"
    assert dag["resource_assessment"]["measured_for_request"] is False
    assert output["execution_performed"] is False
    assert output["persistence"] == "disabled"
    assert "x^3 + 2x" not in rendered
    assert "x^3 + 2x" not in json.dumps(dag, ensure_ascii=False)


def test_planner_requires_operation_specific_fields_for_all_registered_operations():
    operations = supported_math_operations()
    contracts = load_operation_contract_registry()["operations"]
    assert len(operations) == 126
    assert set(contracts) == {item["operation"] for item in operations}
    for operation in operations:
        contract = contracts[operation["operation"]]
        incomplete = plan_math_request({"operation": operation["operation"], "data": {}})
        assert incomplete["status"] == "invalid_input", operation["operation"]
        assert incomplete["code"] == "operation_input_contract_mismatch"
        assert incomplete["input_contract"]["status"] == "FAIL"
        assert incomplete["input_contract"]["missing_required_fields"] == contract["required"]

        complete = plan_math_request({
            "operation": operation["operation"],
            "data": _sample_data_for_contract(contract["required"], operation["operation"]),
        })
        assert complete["status"] == "planned", (operation["operation"], complete)
        assert complete["ir"]["operation"] == operation["operation"]
        assert complete["ir"]["phase"] == operation["phase"]
        assert complete["input_contract"]["status"] == "FIELD_SET_PASS"
        assert complete["planner_dag"]["status"] == "PREVIEW_ONLY"
        assert complete["planner_dag"]["execution_performed"] is False
        assert complete["execution_performed"] is False


def test_planner_unknown_fields_are_rejected_and_not_reflected():
    sentinel = "DO_NOT_ECHO_SECRET_VALUE"
    private_field_name = "private_note_field_name"
    result = plan_math_request({
        "operation": "calculus.derivative",
        "data": {"expression": "x^3", "variable": "x", private_field_name: sentinel},
    })
    rendered = json.dumps(result, ensure_ascii=False)
    assert result["status"] == "invalid_input"
    assert result["code"] == "operation_input_contract_mismatch"
    assert result["input_contract"]["unknown_field_count"] == 1
    assert private_field_name not in rendered
    assert sentinel not in rendered


def test_planner_rejects_unsupported_operation_without_reflecting_input():
    secret = "PRIVATE-PLAN-SENTINEL"
    result = plan_math_request({"operation": "imaginary.unsupported", "data": {"token": secret}})
    assert result["status"] == "unsupported_scope"
    assert secret not in json.dumps(result)


def test_planner_rejects_non_allowlisted_expression_syntax():
    secret = "__import__('os').system('id')"
    result = plan_math_request({
        "operation": "symbolic.simplify",
        "data": {"expression": secret},
    })
    assert result["status"] == "invalid_input"
    assert result["code"] == "expression_preflight_rejected"
    assert secret not in json.dumps(result)


def test_planner_parses_relation_and_list_expression_inputs():
    equation = plan_math_request({
        "operation": "school.solve_system",
        "data": {"equations": ["x + y = 3", "x - y = 1"], "variables": ["x", "y"]},
    })
    assert equation["status"] == "planned"
    assert len(equation["ir"]["parsed_expressions"]) == 2
    assert all("x" in item["symbols"] or "y" in item["symbols"] for item in equation["ir"]["parsed_expressions"])

    vector = plan_math_request({
        "operation": "multivariable.gradient",
        "data": {"expression": "x^2 + y^2", "variables": ["x", "y"]},
    })
    assert vector["status"] == "planned"
    assert vector["ir"]["parsed_expressions"][0]["symbols"] == ["x", "y"]


def test_planner_rejects_wrong_request_shape():
    result = plan_math_request({"operation": "arithmetic.evaluate", "data": {}, "extra": "x"})
    assert result["status"] == "invalid_input"
    assert result["code"] == "invalid_request_shape"


def test_math_plan_api_returns_no_execution_and_no_store_headers():
    response = client.post("/api/math/plan", json={
        "operation": "school.solve_equation",
        "data": {"equation": "x^2 - 5x + 6 = 0", "variable": "x"},
    })
    assert response.status_code == 200
    assert response.headers["cache-control"].startswith("no-store")
    payload = response.json()
    assert payload["status"] == "planned"
    assert payload["execution_performed"] is False
    assert payload["verification_plan"]["status"] == "NOT_RUN"


def test_operation_contract_registry_matches_current_source():
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "tools/extract_operation_contracts.py", "--check"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "CONTRACT_REGISTRY_MATCH:126" in result.stdout


def test_planner_dag_edges_are_acyclic_and_topologically_ordered():
    output = plan_math_request({
        "operation": "school.solve_equation",
        "data": {"equation": "2*x + 1 = 9", "variable": "x"},
    })
    dag = output["planner_dag"]
    order = dag["topological_order"]
    position = {node_id: index for index, node_id in enumerate(order)}
    node_ids = {node["node_id"] for node in dag["nodes"]}

    assert len(node_ids) == len(dag["nodes"])
    assert len(position) == len(order)
    assert node_ids == set(position)
    for edge in dag["edges"]:
        assert edge["from"] in node_ids
        assert edge["to"] in node_ids
        assert position[edge["from"]] < position[edge["to"]]

    assert dag["edges"] == [
        {"from": "contract_validation", "to": "expression_preflight"},
        {"from": "expression_preflight", "to": "solver_dispatch"},
        {"from": "solver_dispatch", "to": "independent_verification"},
        {"from": "independent_verification", "to": "explanation_rendering"},
    ]


def test_planner_dag_marks_non_expression_operations_without_claiming_parse():
    output = plan_math_request({
        "operation": "statistics.describe",
        "data": {"values": [1, 2, 3]},
    })
    assert output["status"] == "planned"
    node = next(
        item for item in output["planner_dag"]["nodes"]
        if item["node_id"] == "expression_preflight"
    )
    assert node["status"] == "NOT_APPLICABLE"
    assert node["parsed_expression_count"] == 0


def test_all_126_valid_samples_reach_real_solver_and_no_verifier_fails():
    contracts = load_operation_contract_registry()["operations"]
    operations = supported_math_operations()
    assert len(operations) == 126

    observed_verifier_states = {"pass": 0, "unknown": 0, "not_run": 0}
    for item in operations:
        operation = item["operation"]
        sample = _sample_data_for_contract(contracts[operation]["required"], operation)
        solved = solve_math_request({"operation": operation, "data": sample})
        assert solved.get("status") == "solved", (
            operation, solved.get("status"), solved.get("code")
        )
        verdict = verify_math_result(operation, sample, solved)
        assert verdict.status in {"pass", "unknown", "not_run"}, (
            operation, verdict.status, verdict.verifier_id, verdict.reasons
        )
        observed_verifier_states[verdict.status] += 1

    assert sum(observed_verifier_states.values()) == 126


def test_all_126_registered_handlers_reject_empty_payloads():
    for item in supported_math_operations():
        operation = item["operation"]
        result = solve_math_request({"operation": operation, "data": {}})
        assert result.get("status") != "solved", operation


def test_newton_system_preflight_accepts_residual_expressions_and_declared_symbols():
    output = plan_math_request({
        "operation": "numerical.newton_system",
        "data": {
            "equations": ["x^2 + y^2 - 4", "x - y"],
            "variables": ["x", "y"],
            "initial": {"x": "1", "y": "1"},
        },
    })
    assert output["status"] == "planned"
    node = next(
        item for item in output["planner_dag"]["nodes"]
        if item["node_id"] == "expression_preflight"
    )
    assert node["status"] == "PASS"
    assert node["parsed_expression_count"] == 2
    assert node["parsed_field_names"] == ["equations[0]", "equations[1]"]


def test_newton_system_preflight_rejects_undeclared_residual_symbols():
    output = plan_math_request({
        "operation": "numerical.newton_system",
        "data": {
            "equations": ["x + z", "x - y"],
            "variables": ["x", "y"],
            "initial": {"x": "1", "y": "1"},
        },
    })
    assert output["status"] == "invalid_input"
    assert output["code"] == "expression_preflight_rejected"
    assert output["expression_issues"] == {
        "equations[0]": "newton_system_undeclared_variable"
    }


def test_newton_system_preflight_rejects_relation_text_and_invalid_variable_shape():
    relation = plan_math_request({
        "operation": "numerical.newton_system",
        "data": {
            "equations": ["x + y = 4", "x - y"],
            "variables": ["x", "y"],
            "initial": {"x": "1", "y": "1"},
        },
    })
    assert relation["status"] == "invalid_input"
    assert relation["code"] == "expression_preflight_rejected"

    invalid_variables = plan_math_request({
        "operation": "numerical.newton_system",
        "data": {
            "equations": ["x + y", "x - y"],
            "variables": ["x", "x"],
            "initial": {"x": "1"},
        },
    })
    assert invalid_variables["status"] == "invalid_input"
    assert invalid_variables["code"] == "expression_preflight_rejected"


def test_all_126_required_optional_and_unknown_field_guards():
    from fahmyar_core.semantic_contracts import validate_operation_semantics

    contracts = load_operation_contract_registry()["operations"]
    operations = supported_math_operations()
    assert len(operations) == 126

    for item in operations:
        operation = item["operation"]
        contract = contracts[operation]
        sample = _sample_data_for_contract(contract["required"], operation)

        for field in contract["required"]:
            damaged = dict(sample)
            damaged.pop(field, None)
            verdict = validate_operation_semantics(operation, damaged)
            assert verdict.status == "FAIL", (operation, "missing_required", field, verdict)

        for field in contract["optional"]:
            damaged = dict(sample)
            damaged[field] = None
            verdict = validate_operation_semantics(operation, damaged)
            assert verdict.status == "FAIL", (operation, "invalid_optional_null", field, verdict)

        damaged = {**sample, "__unexpected_contract_field__": "not-allowed"}
        verdict = validate_operation_semantics(operation, damaged)
        assert verdict.status == "FAIL", (operation, "unexpected_field", verdict)


def test_integral_optional_bounds_reject_non_numeric_null_values():
    from fahmyar_core.semantic_contracts import validate_operation_semantics

    base = {"expression": "x^2", "variable": "x"}
    for invalid in (
        {"lower": None, "upper": "1"},
        {"lower": "0", "upper": None},
        {"lower": None, "upper": None},
    ):
        verdict = validate_operation_semantics("calculus.integral", {**base, **invalid})
        assert verdict.status == "FAIL", invalid


def test_all_126_required_fields_reject_null_values():
    from fahmyar_core.semantic_contracts import validate_operation_semantics
    from fahmyar_core.math_workbench import supported_math_operations

    contracts = load_operation_contract_registry()["operations"]
    operations = supported_math_operations()
    assert len(operations) == 126

    for item in operations:
        operation = item["operation"]
        contract = contracts[operation]
        sample = _sample_data_for_contract(contract["required"], operation)
        for field in contract["required"]:
            damaged = dict(sample)
            damaged[field] = None
            verdict = validate_operation_semantics(operation, damaged)
            assert verdict.status == "FAIL", (operation, "required_null", field, verdict)
