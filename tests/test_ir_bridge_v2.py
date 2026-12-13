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



def test_newton_system_residuals_become_explicit_zero_equalities_in_ir_v2():
    raw_residuals = ["x^2 + y^2 - 4", "x - y"]
    bridge = build_operation_ir_v2(
        "numerical.newton_system",
        {
            "equations": raw_residuals,
            "variables": ["x", "y"],
            "initial": {"x": "1", "y": "1"},
        },
    )
    assert bridge.redacted_summary()["validation_status"] == "PASS"
    assert len(bridge.ir.constraints) == 2
    assert {item.kind for item in bridge.ir.constraints} == {"equation"}
    assert len(bridge.ir.relations) == 2
    assert {item.predicate for item in bridge.ir.relations} == {"equals"}
    assert all(item.expression.endswith(" = 0") for item in bridge.ir.constraints)
    assert "newton_residuals_interpreted_as_zero_equalities" in bridge.ir.assumptions
    summary = json.dumps(bridge.redacted_summary(), ensure_ascii=False)
    assert all(raw not in summary for raw in raw_residuals)


def test_v2_bridge_connects_structured_value_unit_to_typed_quantity_and_entity():
    bridge = build_operation_ir_v2(
        "physics.measurement",
        {"measurement": {"value": "2.5", "unit": "cm"}},
    )
    quantity = bridge.ir.quantities[0]
    entity = bridge.ir.entities[0]
    assert quantity.value == "2.5"
    assert quantity.unit == "cm"
    assert dict(quantity.dimension) == {"L": 1}
    assert entity.kind == "measurement"
    assert entity.quantity_refs == (quantity.id,)
    assert quantity.source_span is not None
    assert quantity.source_span.source_id in {
        span.source_id for span in bridge.ir.source_spans
    }
    assert bridge.redacted_summary()["raw_text_present"] is False


def test_v2_bridge_unknown_unit_is_ambiguous_without_echoing_unit_text():
    unknown_unit = "secret_private_unit_label"
    bridge = build_operation_ir_v2(
        "physics.measurement",
        {"measurement": {"value": "12", "unit": unknown_unit}},
    )
    quantity = bridge.ir.quantities[0]
    assert quantity.value == "12"
    assert quantity.unit is None
    assert quantity.dimension == ()
    summary = json.dumps(bridge.redacted_summary(), ensure_ascii=False)
    assert unknown_unit not in summary
    assert bridge.redacted_summary()["ambiguity_flags"] == [
        "unrecognized_unit_for_structured_quantity"
    ]
    assert "clarification_required" in bridge.redacted_summary()["warnings"]
