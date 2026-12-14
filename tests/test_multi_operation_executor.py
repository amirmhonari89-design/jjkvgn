from __future__ import annotations
from fastapi.testclient import TestClient
from fahmyar_core.api import app
from fahmyar_core.multi_operation_executor import execute_multi_operation_request

client = TestClient(app)


def _chain() -> dict:
    return {
        "confirm_execution": True,
        "nodes": [
            {"node_id":"first","operation":"arithmetic.evaluate","data":{"expression":"2 + 2"},"depends_on":[]},
            {"node_id":"second","operation":"arithmetic.evaluate","data":{},"depends_on":["first"]},
        ],
        "bindings":[
            {"source_node":"first","source_path":"result.exact","target_node":"second",
             "target_field":"expression","value_type":"exact_number"}
        ],
    }


def test_executor_binds_only_verified_exact_results(monkeypatch):
    calls=[]
    def fake_execute(payload, *, typed_ir_v2_fingerprint=None):
        calls.append(payload)
        return {"status":"solved","result":{"exact":"4"}},{"status":"pass","verifier_id":"test"},{}
    monkeypatch.setattr("fahmyar_core.multi_operation_executor.execute_isolated_math_request",fake_execute)
    result=execute_multi_operation_request(_chain())
    assert result["status"]=="solved"
    assert result["topological_order"]==["first","second"]
    assert calls==[
        {"operation":"arithmetic.evaluate","data":{"expression":"4"}},
        {"operation":"arithmetic.evaluate","data":{"expression":"4"}},
    ]
    assert result["results"]==[{"node_id":"first","exact":"4"},{"node_id":"second","exact":"4"}]
    assert result["persistence"]=="disabled" and result["provider"]=="none"


def test_executor_stops_if_verifier_is_unknown(monkeypatch):
    calls=0
    def fake_execute(payload, *, typed_ir_v2_fingerprint=None):
        nonlocal calls
        calls+=1
        return {"status":"solved","result":{"exact":"4"}},{"status":"unknown"},{}
    monkeypatch.setattr("fahmyar_core.multi_operation_executor.execute_isolated_math_request",fake_execute)
    result=execute_multi_operation_request(_chain())
    assert calls==1
    assert result["status"]=="stopped_unverified"
    assert result["result_values_released"] is False


def test_executor_rejects_binding_without_dependency_edge():
    payload=_chain()
    payload["nodes"][1]["depends_on"]=[]
    result=execute_multi_operation_request(payload)
    assert result["status"]=="invalid_input"
    assert result["code"]=="binding_dependency_edge_missing"


def test_executor_rejects_unverified_operation_family():
    payload=_chain()
    payload["nodes"][0]["operation"]="school.solve_equation"
    result=execute_multi_operation_request(payload)
    assert result["status"]=="invalid_input"
    assert result["code"]=="operation_outside_verified_execution_allowlist"


def test_executor_rejects_cycles():
    payload=_chain()
    payload["nodes"][0]["depends_on"]=["second"]
    result=execute_multi_operation_request(payload)
    assert result["code"]=="dependency_cycle_detected"


def test_executor_rejects_non_string_numeric_output(monkeypatch):
    def fake_execute(payload, *, typed_ir_v2_fingerprint=None):
        return {"status":"solved","result":{"exact":0.1}},{"status":"pass"},{}
    monkeypatch.setattr("fahmyar_core.multi_operation_executor.execute_isolated_math_request",fake_execute)
    result=execute_multi_operation_request(_chain())
    assert result["status"]=="stopped_unverified"
    assert result["code"]=="result_not_exact_numeric"


def test_execute_multi_api_requires_explicit_confirmation():
    payload=_chain()
    payload["confirm_execution"]=False
    response=client.post("/api/math/execute-multi",json=payload)
    assert response.status_code==409


def test_execute_multi_api_returns_only_verifier_passed_values(monkeypatch):
    def fake_execute(payload, *, typed_ir_v2_fingerprint=None):
        return {"status":"solved","result":{"exact":"4"}},{"status":"pass"},{}
    monkeypatch.setattr("fahmyar_core.multi_operation_executor.execute_isolated_math_request",fake_execute)
    response=client.post("/api/math/execute-multi",json=_chain())
    assert response.status_code==200
    assert response.json()["status"]=="solved"
    assert response.json()["result_values_released"] is True



def test_executor_executes_two_nodes_in_real_isolated_workers():
    result = execute_multi_operation_request(_chain())
    assert result["status"] == "solved"
    assert result["node_count"] == 2
    assert all(item["solver_status"] == "SOLVED" for item in result["nodes"])
    assert all(item["verifier_status"] == "PASS" for item in result["nodes"])
    assert result["results"][-1] == {"node_id": "second", "exact": "4"}
    assert result["persistence"] == "disabled"
    assert result["provider"] == "none"
