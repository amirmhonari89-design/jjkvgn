from __future__ import annotations

import json

from fahmyar_core.ir_bridge_v2 import build_operation_ir_v2
from fahmyar_core.planner import plan_math_request


def test_v2_bridge_maps_equation_variables_relations_constraints_and_spans():
    source = "x^2 - 5*x + 6 = 0"
    bridge = build_operation_ir_v2(
        "school.solve_equation",
        {"equation": source, "variable": "x"},
    )
    assert bridge.ir.schema_version == "2.0"
    assert bridge.ir.variables[0].symbol == "x"
    assert bridge.ir.unknowns == ("v_1",)
    assert len(bridge.ir.constraints) == 1
    assert len(bridge.ir.relations) == 1
    assert bridge.ir.relations[0].predicate == "equals"
    assert bridge.ir.source_spans[0].end == len(source)
    summary = bridge.redacted_summary()
    assert summary["validation_status"] == "PASS"
    assert summary["raw_text_present"] is False
    assert source not in json.dumps(summary, ensure_ascii=False)


def test_v2_bridge_maps_exact_scalar_inputs_to_entity_quantity_links():
    bridge = build_operation_ir_v2(
        "complex.divide",
        {
            "a": {"real": "1", "imaginary": "2"},
            "b": {"real": "3", "imaginary": "-1"},
        },
    )
    assert len(bridge.ir.quantities) == 4
    assert len(bridge.ir.entities) == 4
    assert all(entity.quantity_refs for entity in bridge.ir.entities)
    assert {q.value for q in bridge.ir.quantities} == {"1", "2", "3", "-1"}


def test_v2_bridge_handles_domain_arrays_without_treating_them_as_domain_labels():
    bridge = build_operation_ir_v2(
        "school.function_range",
        {"expression": "x^2", "variable": "x", "domain": ["-1", "1"]},
    )
    assert bridge.redacted_summary()["validation_status"] == "PASS"


def test_v2_bridge_rejects_malformed_relations_without_echoing_source():
    secret = "PRIVATE_EXPRESSION_DO_NOT_ECHO"
    try:
        build_operation_ir_v2("school.solve_equation", {"equation": secret + " >"})
    except ValueError as exc:
        assert secret not in str(exc)
    else:
        raise AssertionError("malformed relation must be rejected")


def test_planner_exposes_redacted_v2_validation_and_never_echoes_expression():
    secret = "x^3 + 2*x + PRIVATE_MARKER"
    output = plan_math_request({
        "operation": "calculus.derivative",
        "data": {"expression": "x^3 + 2*x", "variable": "x"},
    })
    rendered = json.dumps(output, ensure_ascii=False)
    assert output["status"] == "planned"
    assert output["typed_math_ir_v2"]["schema_version"] == "2.0"
    assert output["typed_math_ir_v2"]["validation_status"] == "PASS"
    assert "x^3 + 2*x" not in rendered
    assert secret not in rendered
