from __future__ import annotations

import json

from fastapi.testclient import TestClient

from fahmyar_core.api import app
from fahmyar_core.contracts import load_operation_contract_registry
from fahmyar_core.math_workbench import supported_math_operations
from fahmyar_core.planner import plan_math_request

client = TestClient(app)


def _sample_data_for_contract(required: list[str]) -> dict:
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
    assert output["planner_version"] == "0.2.0"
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
    assert output["execution_performed"] is False
    assert output["persistence"] == "disabled"
    assert "x^3 + 2x" not in rendered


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
            "data": _sample_data_for_contract(contract["required"]),
        })
        assert complete["status"] == "planned", (operation["operation"], complete)
        assert complete["ir"]["operation"] == operation["operation"]
        assert complete["ir"]["phase"] == operation["phase"]
        assert complete["input_contract"]["status"] == "FIELD_SET_PASS"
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
