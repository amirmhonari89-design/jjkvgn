"""Fail-closed lowering from Typed Math IR v2 to selected typed solver inputs.

Only operations whose complete solver input can be reconstructed from IR v2 are
listed here. Unsupported operations must continue through their explicitly
versioned legacy input path until their missing semantic fields are represented.
No raw prompt, guessed value, or untyped fallback is introduced by this module.
"""
from __future__ import annotations

from typing import Any

from .contracts import get_operation_contract
from .typed_ir_v2 import TypedMathIRV2, validate_typed_ir_v2


class IRV2LoweringError(ValueError):
    """The supplied IR cannot be safely lowered for the declared operation."""


_EXPRESSION_OPERATIONS = {
    "arithmetic.evaluate",
    "algebra.polynomial.simplify",
    "symbolic.apart",
    "symbolic.cancel",
    "symbolic.expand",
    "symbolic.factor",
    "symbolic.simplify",
}
_SINGLE_RELATION_OPERATIONS = {
    "algebra.polynomial.solve": ("equation", "equation"),
    "school.solve_equation": ("equation", "equation"),
    "school.solve_inequality": ("inequality", "inequality"),
}
_SUPPORTED = _EXPRESSION_OPERATIONS | set(_SINGLE_RELATION_OPERATIONS) | {"school.solve_system"}


def can_lower_operation(operation: str) -> bool:
    """Return whether a complete operation-specific v2 lowering is implemented."""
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


def _require_valid_ir(ir: TypedMathIRV2, operation: str) -> None:
    if not isinstance(ir, TypedMathIRV2):
        raise IRV2LoweringError("typed_ir_v2_required")
    if ir.intent != operation:
        raise IRV2LoweringError("typed_ir_v2_intent_mismatch")
    if ir.raw_text_present or ir.ambiguity_flags:
        raise IRV2LoweringError("typed_ir_v2_ambiguous_or_raw_text_present")
    validation = validate_typed_ir_v2(ir)
    if not validation.valid:
        raise IRV2LoweringError("typed_ir_v2_validation_failed:" + ",".join(validation.errors))


def _variable_for_unknowns(ir: TypedMathIRV2, count: int) -> list[Any]:
    by_id = {item.id: item for item in ir.variables}
    if len(ir.unknowns) != count or len(set(ir.unknowns)) != count:
        raise IRV2LoweringError("unknown_variable_count_mismatch")
    if any(item not in by_id for item in ir.unknowns):
        raise IRV2LoweringError("unknown_variable_reference_unresolved")
    return [by_id[item] for item in ir.unknowns]


def _lower_expression(ir: TypedMathIRV2) -> dict[str, Any]:
    if len(ir.constraints) != 1 or ir.constraints[0].kind != "expression":
        raise IRV2LoweringError("one_expression_constraint_required")
    if ir.unknowns or ir.quantities or ir.entities or ir.relations:
        raise IRV2LoweringError("expression_ir_contains_unmapped_semantic_objects")
    return {"expression": ir.constraints[0].expression}


def _lower_single_relation(ir: TypedMathIRV2, output_field: str) -> dict[str, Any]:
    if len(ir.constraints) != 1 or ir.constraints[0].kind != output_field:
        raise IRV2LoweringError("one_matching_relation_constraint_required")
    variables = _variable_for_unknowns(ir, 1)
    variable = variables[0]
    constraint = ir.constraints[0]
    if set(constraint.variable_refs) != {variable.id}:
        raise IRV2LoweringError("relation_variable_binding_mismatch")
    result: dict[str, Any] = {output_field: constraint.expression}
    if ir.intent in {"school.solve_equation", "school.solve_inequality"}:
        result["variable"] = variable.symbol
        result["domain"] = variable.domain
    _check_contract(ir.intent, result)
    return result


def _lower_system(ir: TypedMathIRV2) -> dict[str, Any]:
    if not 2 <= len(ir.constraints) <= 6:
        raise IRV2LoweringError("system_constraint_count_out_of_bounds")
    if any(item.kind != "equation" for item in ir.constraints):
        raise IRV2LoweringError("system_requires_equation_constraints")
    variables = _variable_for_unknowns(ir, len(ir.unknowns))
    variable_ids = {item.id for item in variables}
    if not variable_ids or any(not set(item.variable_refs) <= variable_ids for item in ir.constraints):
        raise IRV2LoweringError("system_variable_binding_mismatch")
    result = {
        "equations": [item.expression for item in ir.constraints],
        "variables": [item.symbol for item in variables],
    }
    _check_contract(ir.intent, result)
    return result


def lower_typed_ir_v2(ir: TypedMathIRV2) -> dict[str, Any]:
    """Lower IR v2 into complete typed inputs for an explicit allowlist.

    Unsupported operations raise rather than silently falling back. Callers must
    test can_lower_operation() before using this adapter.
    """
    if not isinstance(ir, TypedMathIRV2):
        raise IRV2LoweringError("typed_ir_v2_required")
    operation = ir.intent
    if not can_lower_operation(operation):
        raise IRV2LoweringError("operation_lowering_not_implemented")
    _require_valid_ir(ir, operation)

    if operation in _EXPRESSION_OPERATIONS:
        result = _lower_expression(ir)
    elif operation == "school.solve_system":
        result = _lower_system(ir)
    else:
        output_field, constraint_kind = _SINGLE_RELATION_OPERATIONS[operation]
        result = _lower_single_relation(ir, constraint_kind)

    _check_contract(operation, result)
    return result
