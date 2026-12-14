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
    "expression",
    ["2 + 2", "7 * (3 - 1)", "12 / 3"],
)
def test_numeric_arithmetic_lowers_from_ir_v2(expression: str) -> None:
    ir = build_operation_ir_v2("arithmetic.evaluate", {"expression": expression}).ir

    lowered = lower_typed_ir_v2(ir)

    assert lowered == {"expression": ir.constraints[0].expression}
    assert lowered["expression"]


@pytest.mark.parametrize(
    "operation",
    [
        "algebra.polynomial.simplify",
        "algebra.polynomial.solve",
        "school.solve_equation",
        "school.solve_inequality",
        "school.solve_system",
        "symbolic.simplify",
        "symbolic.cancel",
        "vectors.add",
    ],
)
def test_operations_without_lossless_domain_or_field_lowering_remain_legacy(
    operation: str,
) -> None:
    assert not can_lower_operation(operation)


def test_symbolic_expression_is_not_lowered_when_variable_domain_is_not_preserved() -> None:
    ir = build_operation_ir_v2(
        "symbolic.simplify", {"expression": "(x^2 - 1)/(x - 1)"}
    ).ir

    with pytest.raises(IRV2LoweringError, match="operation_lowering_not_implemented"):
        lower_typed_ir_v2(ir)


def test_ambiguous_ir_cannot_be_lowered() -> None:
    ir = build_operation_ir_v2(
        "arithmetic.evaluate", {"expression": "2 + 2"}
    ).ir
    ambiguous = replace(
        ir, ambiguity_flags=("unrecognized_unit_for_structured_quantity",)
    )

    with pytest.raises(IRV2LoweringError, match="ambiguous_or_raw_text_present"):
        lower_typed_ir_v2(ambiguous)


def test_variable_expression_cannot_be_lowered_as_numeric_arithmetic() -> None:
    ir = build_operation_ir_v2(
        "arithmetic.evaluate", {"expression": "x + 2"}
    ).ir

    with pytest.raises(IRV2LoweringError, match="numeric_expression_only_ir_required"):
        lower_typed_ir_v2(ir)


def test_math_solve_route_uses_ir_v2_lowered_input_for_supported_operations(
    monkeypatch,
) -> None:
    from fahmyar_core.api import MathSolveRequest, solve_math_route

    class CapturedExecution(Exception):
        def __init__(self, request):
            self.request = request

    def capture(request, *, typed_ir_v2_fingerprint=None):
        raise CapturedExecution(request)

    monkeypatch.setattr(
        "fahmyar_core.api.execute_isolated_math_request", capture
    )

    with pytest.raises(CapturedExecution) as captured:
        solve_math_route(
            MathSolveRequest(
                operation="arithmetic.evaluate",
                data={"expression": "2 + 2"},
            )
        )

    assert captured.value.request["operation"] == "arithmetic.evaluate"
    assert captured.value.request["data"] == {"expression": "4"}
