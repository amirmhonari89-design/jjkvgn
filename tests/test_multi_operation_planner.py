from __future__ import annotations

import json

from fastapi.testclient import TestClient

from fahmyar_core.api import app
from fahmyar_core.multi_operation_planner import plan_multi_operation_request

client = TestClient(app)


def _valid_graph() -> dict:
    return {
        "nodes": [
            {
                "node_id": "sum",
                "operation": "arithmetic.evaluate",
                "data": {"expression": "2 + 2"},
            },
            {
                "node_id": "percentage",
                "operation": "percentage.of",
                "data": {"percent": "25", "value": "80"},
                "depends_on": ["sum"],
            },
        ]
    }


def test_multi_operation_preview_builds_deterministic_ordering_dag() -> None:
    result = plan_multi_operation_request(_valid_graph())

    assert result["status"] == "planned"
    assert result["scope"] == "explicit_structured_graph_only"
    assert result["topological_order"] == ["sum", "percentage"]
    assert result["edges"] == [{"from": "sum", "to": "percentage"}]
    assert result["dependency_semantics"] == "ordering_only"
    assert result["inter_node_value_binding"] == "NOT_IMPLEMENTED"
    assert result["solver_execution"] == "NOT_RUN"
    assert result["independent_verification"] == "NOT_RUN"
    assert result["execution_performed"] is False
    assert result["persistence"] == "disabled"


def test_multi_operation_preview_uses_stable_order_for_independent_nodes() -> None:
    graph = {
        "nodes": [
            {"node_id": "zeta", "operation": "arithmetic.evaluate", "data": {"expression": "9+1"}},
            {"node_id": "alpha", "operation": "arithmetic.evaluate", "data": {"expression": "1+2"}},
        ]
    }

    result = plan_multi_operation_request(graph)

    assert result["status"] == "planned"
    assert result["topological_order"] == ["alpha", "zeta"]


def test_multi_operation_preview_rejects_cycles_and_unresolved_dependencies() -> None:
    cycle = {
        "nodes": [
            {"node_id": "a", "operation": "arithmetic.evaluate", "data": {"expression": "1+1"}, "depends_on": ["b"]},
            {"node_id": "b", "operation": "arithmetic.evaluate", "data": {"expression": "2+2"}, "depends_on": ["a"]},
        ]
    }
    unresolved = {
        "nodes": [
            {"node_id": "a", "operation": "arithmetic.evaluate", "data": {"expression": "1+1"}, "depends_on": ["missing"]},
        ]
    }

    assert plan_multi_operation_request(cycle)["code"] == "dependency_cycle_detected"
    assert plan_multi_operation_request(unresolved)["code"] == "dependency_reference_unresolved"


def test_multi_operation_preview_rejects_duplicate_or_self_dependencies() -> None:
    duplicate = {
        "nodes": [
            {"node_id": "a", "operation": "arithmetic.evaluate", "data": {"expression": "1+1"}},
            {"node_id": "b", "operation": "arithmetic.evaluate", "data": {"expression": "2+2"}, "depends_on": ["a", "a"]},
        ]
    }
    self_dependency = {
        "nodes": [
            {"node_id": "a", "operation": "arithmetic.evaluate", "data": {"expression": "1+1"}, "depends_on": ["a"]},
        ]
    }

    assert plan_multi_operation_request(duplicate)["code"] == "duplicate_dependency"
    assert plan_multi_operation_request(self_dependency)["code"] == "self_dependency"


def test_multi_operation_preview_fails_closed_when_node_contract_is_invalid() -> None:
    graph = {
        "nodes": [
            {"node_id": "a", "operation": "arithmetic.evaluate", "data": {"expression": "1+1"}},
            {"node_id": "b", "operation": "percentage.of", "data": {"percent": "120", "value": "80"}},
        ]
    }

    result = plan_multi_operation_request(graph)

    assert result["status"] == "invalid_input"
    assert result["code"] == "node_operation_contract_rejected"
    assert result["execution_performed"] is False


def test_multi_operation_preview_never_echoes_operand_text_or_values() -> None:
    secret = "987654321 + 123456789"
    result = plan_multi_operation_request({
        "nodes": [
            {"node_id": "calculation", "operation": "arithmetic.evaluate", "data": {"expression": secret}},
        ]
    })

    serialized = json.dumps(result, ensure_ascii=False)
    assert result["status"] == "planned"
    assert secret not in serialized
    assert "987654321" not in serialized
    assert "123456789" not in serialized
    assert result["persistence"] == "disabled"


def test_multi_operation_api_is_a_non_executing_redacted_preview() -> None:
    response = client.post("/api/math/plan-multi", json=_valid_graph())

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "planned"
    assert body["execution_performed"] is False
    assert body["inter_node_value_binding"] == "NOT_IMPLEMENTED"
    assert "2 + 2" not in response.text
    assert response.headers.get("cache-control", "").lower() == "no-store"
