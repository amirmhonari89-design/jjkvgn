from __future__ import annotations

from dataclasses import replace

import pytest

from fahmyar_core.ir_bridge_v2 import build_operation_ir_v2
from fahmyar_core.ir_v2_operation_adapter import (
    IRV2LoweringError,
    can_lower_operation,
    lower_typed_ir_v2,
)


@pytest.mark.parametrize(
    ("operation", "data"),
    [
        ("arithmetic.evaluate", {"expression": "2 + 2"}),
        ("algebra.polynomial.simplify", {"expression": "x^2 + 2*x + 1"}),
        ("symbolic.simplify", {"expression": "x + x"}),
        ("symbolic.expand", {"expression": "(x+1)^2"}),
        ("symbolic.factor", {"expression": "x^2 - 1"}),
        ("symbolic.cancel", {"expression": "(x^2-1)/(x-1)"}),
    ],
)
def test_expression_operations_lower_from_ir_v2(operation: str, data: dict) -> None:
    ir = build_operation_ir_v2(operation, data).ir

    lowered = lower_typed_ir_v2(ir)

    assert lowered == {"expression": ir.constraints[0].expression}


@pytest.mark.parametrize(
    ("operation", "field", "data"),
    [
        ("algebra.polynomial.solve", "equation", {"equation": "x^2 = 4"}),
        ("school.solve_equation", "equation", {"equation": "x + 2 = 5", "variable": "x", "domain": "real"}),
        ("school.solve_inequality", "inequality", {"inequality": "x^2 - 4 > 0", "variable": "x", "domain": "real"}),
    ],
)
def test_single_relation_operations_lower_with_variable_provenance(
    operation: str, field: str, data: dict
) -> None:
    ir = build_operation_ir_v2(operation, data).ir

    lowered = lower_typed_ir_v2(ir)

    assert lowered[field] == ir.constraints[0].expression
    if operation.startswith("school."):
        assert lowered["variable"] == "x"
        assert lowered["domain"] == "real"


def test_linear_system_lowers_equations_and_unknowns_in_ir_order() -> None:
    data = {"equations": ["x+y=3", "x-y=1"], "variables": ["x", "y"]}
    ir = build_operation_ir_v2("school.solve_system", data).ir

    lowered = lower_typed_ir_v2(ir)

    assert lowered["equations"] == [item.expression for item in ir.constraints]
    assert lowered["variables"] == ["x", "y"]


def test_unsupported_operation_is_not_silently_lowered() -> None:
    assert not can_lower_operation("vectors.add")
    ir = build_operation_ir_v2("vectors.add", {"a": [1, 2], "b": [3, 4]}).ir

    with pytest.raises(IRV2LoweringError, match="operation_lowering_not_implemented"):
        lower_typed_ir_v2(ir)


def test_ambiguous_ir_cannot_be_lowered() -> None:
    ir = build_operation_ir_v2("arithmetic.evaluate", {"expression": "2+2"}).ir
    ambiguous = replace(ir, ambiguity_flags=("unrecognized_unit_for_structured_quantity",))

    with pytest.raises(IRV2LoweringError, match="ambiguous_or_raw_text_present"):
        lower_typed_ir_v2(ambiguous)


def test_math_solve_route_uses_ir_v2_lowered_input_for_supported_operations(monkeypatch) -> None:
    from fahmyar_core.api import MathSolveRequest, solve_math_route

    class CapturedExecution(Exception):
        def __init__(self, request):
            self.request = request

    def capture(request, *, typed_ir_v2_fingerprint=None):
        raise CapturedExecution(request)

    monkeypatch.setattr("fahmyar_core.api.execute_isolated_math_request", capture)

    with pytest.raises(CapturedExecution) as captured:
        solve_math_route(MathSolveRequest(operation="arithmetic.evaluate", data={"expression": "2 + 2"}))

    assert captured.value.request["operation"] == "arithmetic.evaluate"
    assert captured.value.request["data"] == {"expression": "2 + 2"}
