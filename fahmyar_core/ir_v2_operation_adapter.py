"""Fail-closed lowering from Typed Math IR v2 to typed solver inputs.

Only numeric arithmetic evaluation is currently lowered. Symbolic expressions
can carry domain exclusions and other provenance not yet represented in IR v2;
those operations intentionally remain on the guarded legacy adapter path.
"""
from __future__ import annotations

from typing import Any

from .contracts import get_operation_contract
from .typed_ir_v2 import TypedMathIRV2, validate_typed_ir_v2


class IRV2LoweringError(ValueError):
    """The supplied IR cannot be safely lowered for the declared operation."""


_SUPPORTED = {"arithmetic.evaluate"}


def can_lower_operation(operation: str) -> bool:
    """Return whether a complete, lossless v2 lowering exists."""
    return isinstance(operation, str) and operation in _SUPPORTED


def _check_contract(operation: str, data: dict[str, Any]) -> None:
    contract = get_operation_contract(operation)
    if contract is None:
        raise IRV2LoweringError("operation_contract_missing")
    required = set(contract["required"])
    optional = set(contract["optional"])
    provided = set(data)
    if not required <= provided or not provided <= required | optional:
        raise IRV2LoweringError("lowered_operation_fields_do_not_match_contract")


def lower_typed_ir_v2(ir: TypedMathIRV2) -> dict[str, Any]:
    """Lower only fully represented numeric arithmetic; fail closed otherwise."""
    if not isinstance(ir, TypedMathIRV2):
        raise IRV2LoweringError("typed_ir_v2_required")
    if ir.intent != "arithmetic.evaluate":
        raise IRV2LoweringError("operation_lowering_not_implemented")
    if ir.raw_text_present or ir.ambiguity_flags:
        raise IRV2LoweringError("typed_ir_v2_ambiguous_or_raw_text_present")

    validation = validate_typed_ir_v2(ir)
    if not validation.valid:
        raise IRV2LoweringError(
            "typed_ir_v2_validation_failed:" + ",".join(validation.errors)
        )
    if (
        len(ir.constraints) != 1
        or ir.constraints[0].kind != "expression"
        or ir.variables
        or ir.unknowns
        or ir.quantities
        or ir.entities
        or ir.relations
    ):
        raise IRV2LoweringError("numeric_expression_only_ir_required")

    result = {"expression": ir.constraints[0].expression}
    _check_contract(ir.intent, result)
    return result
