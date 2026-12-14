from fahmyar_core.multi_operation import (
    CANCELLATIONS, DAGValidationError, execute_operation_dag, plan_operation_dag,
)
from fahmyar_core.typed_ir_v2 import (
    IRV2Quantity, IR_SCHEMA_V2_VERSION, TypedMathIRV2,
)


def _sample_ir_and_dag():
    ir = TypedMathIRV2(
        schema_version=IR_SCHEMA_V2_VERSION,
        intent="verified_multi_operation_calculation",
        quantities=(
            IRV2Quantity("q_percent", "25"),
            IRV2Quantity("q_total", "80"),
        ),
    )
    nodes = [
        {
            "id": "percent",
            "operation": "percentage.of",
            "field_bindings": {
                "percent": {"ref": "q_percent"},
                "value": {"ref": "q_total"},
            },
            "constants": {},
            "depends_on": [],
        },
        {
            "id": "root",
            "operation": "arithmetic.sqrt",
            "field_bindings": {
                "value": {
                    "node_output": {
                        "node_id": "percent",
                        "path": ["exact"],
                    }
                }
            },
            "constants": {},
            "depends_on": ["percent"],
        },
    ]
    return ir, nodes


def test_multi_operation_planner_builds_verified_data_dependency_dag():
    ir, nodes = _sample_ir_and_dag()
    plan = plan_operation_dag(ir, nodes)
    assert plan.status == "PLANNED"
    assert plan.order == ("percent", "root")
    assert any(edge["kind"] == "verified_data" for edge in plan.edges)
    assert plan.nodes[1]["input_value_preflight"] == "DEFERRED_UNTIL_VERIFIED_DEPENDENCY"
    assert len(plan.fingerprint) == 64


def test_multi_operation_planner_rejects_cycles_and_unresolved_dependencies():
    ir, nodes = _sample_ir_and_dag()
    nodes[0]["depends_on"] = ["root"]
    with pytest.raises(DAGValidationError, match="dag_cycle_detected"):
        plan_operation_dag(ir, nodes)
    ir, nodes = _sample_ir_and_dag()
    nodes[1]["depends_on"] = ["missing"]
    with pytest.raises(DAGValidationError, match="dag_dependency_unresolved"):
        plan_operation_dag(ir, nodes)


def test_multi_operation_execution_requires_confirmation_and_fingerprint():
    import pytest
    ir, nodes = _sample_ir_and_dag()
    plan = plan_operation_dag(ir, nodes)
    with pytest.raises(DAGValidationError, match="dag_confirmation_required"):
        execute_operation_dag(
            ir, nodes, plan.fingerprint, confirmed=False, request_id="12345678-0000"
        )
    with pytest.raises(DAGValidationError, match="dag_fingerprint_mismatch"):
        execute_operation_dag(
            ir, nodes, "0" * 64, confirmed=True, request_id="12345678-0001"
        )


def test_multi_operation_execution_verifies_each_predecessor_before_data_flow():
    ir, nodes = _sample_ir_and_dag()
    plan = plan_operation_dag(ir, nodes)
    output = execute_operation_dag(
        ir, nodes, plan.fingerprint, confirmed=True, request_id="12345678-0002"
    )
    assert output["status"] == "completed", output
    assert output["execution_order"] == ["percent", "root"]
    assert [item["status"] for item in output["trace"]] == ["verified", "verified"]
    assert output["trace"][0]["result"]["exact"] == "20"
    assert output["trace"][1]["result"]["exact"].startswith("2*sqrt(5)")
    assert output["final_answer"]["exact"].startswith("2*sqrt(5)")
    assert output["persistence"] == "disabled"


def test_dag_cancellation_registry_is_bounded_and_only_marks_active_runs():
    assert CANCELLATIONS.cancel("12345678-9999") is False
    event = CANCELLATIONS.register("12345678-9998")
    assert CANCELLATIONS.cancel("12345678-9998") is True
    assert event.is_set()
    CANCELLATIONS.release("12345678-9998")
