"""Fail-closed semantic bridge from Typed Math IR v2 to typed operation inputs.

The adapter accepts explicit IR object references only. It never accepts raw
source text or arbitrary numeric literals, and it validates the resolved
operation payload against the operation contract before returning it.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .contracts import get_operation_contract
from .semantic_contracts import validate_operation_semantics
from .typed_ir_v2 import (
    IRV2Constraint,
    IRV2Entity,
    IRV2Quantity,
    IRV2Relation,
    IRV2Variable,
    TypedMathIRV2,
    convert_exact_unit_value,
    validate_typed_ir_v2,
    parse_exact_number,
    format_exact_number,
)


@dataclass(frozen=True)
class IRV2OperationAdapterResult:
    operation: str
    status: str
    data: dict[str, Any] | None = None
    unit_context: dict[str, str] | None = None
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


_CONSTANTS: dict[str, set[str]] = {
    "domain": {"real", "integer", "natural", "rational", "complex"},
    "function": {"sin", "cos", "tan"},
    "alternative": {"two-sided", "greater", "less"},
    "distribution": {"binomial", "poisson", "normal", "uniform", "exponential"},
    "shape": {
        "square", "rectangle", "circle", "triangle", "trapezoid",
        "parallelogram", "rhombus", "cube", "cuboid", "cylinder",
        "sphere", "cone",
    },
    "direction": {"both", "+", "-"},
}
_TRUE_ONLY = {"independent"}


class _AdaptationError(ValueError):
    pass


def _index_ir_objects(ir: TypedMathIRV2) -> dict[str, tuple[str, Any]]:
    index: dict[str, tuple[str, Any]] = {}
    groups = (
        ("variable", ir.variables),
        ("quantity", ir.quantities),
        ("entity", ir.entities),
        ("relation", ir.relations),
        ("constraint", ir.constraints),
    )
    for kind, values in groups:
        for value in values:
            if value.id in index:
                raise _AdaptationError("duplicate_ir_object_id")
            index[value.id] = (kind, value)
    return index


def _relation_operand(
    reference: str,
    index: Mapping[str, tuple[str, Any]],
) -> str:
    resolved = index.get(reference)
    if resolved is None:
        raise _AdaptationError("relation_reference_unresolved")
    kind, item = resolved
    if kind == "variable":
        return item.symbol
    if kind == "quantity":
        if item.unit is not None:
            raise _AdaptationError("unit_bearing_relation_requires_unit_aware_solver")
        return item.value
    if kind == "entity":
        if len(item.quantity_refs) != 1:
            raise _AdaptationError("relation_entity_quantity_ambiguous")
        quantity = index.get(item.quantity_refs[0])
        if quantity is None or quantity[0] != "quantity":
            raise _AdaptationError("relation_entity_quantity_unresolved")
        if quantity[1].unit is not None:
            raise _AdaptationError("unit_bearing_relation_requires_unit_aware_solver")
        return quantity[1].value
    raise _AdaptationError("relation_operand_type_unsupported")


def _compile_relation(
    relation: IRV2Relation,
    index: Mapping[str, tuple[str, Any]],
) -> str:
    if len(relation.subject_refs) != 1:
        raise _AdaptationError("relation_subject_arity_unsupported")
    left = _relation_operand(relation.subject_refs[0], index)
    right = [_relation_operand(ref, index) for ref in relation.object_refs]
    comparisons = {
        "equals": "=", "not_equals": "!=", "less_than": "<",
        "less_or_equal": "<=", "greater_than": ">", "greater_or_equal": ">=",
    }
    if relation.predicate in comparisons and len(right) == 1:
        return f"{left} {comparisons[relation.predicate]} {right[0]}"
    arithmetic = {
        "sum_of": "+", "difference_of": "-", "product_of": "*", "ratio_of": "/",
    }
    if relation.predicate in arithmetic and len(right) == 2:
        return f"{left} = ({right[0]}) {arithmetic[relation.predicate]} ({right[1]})"
    raise _AdaptationError("relation_predicate_not_compilable")


def _resolve_reference(
    spec: Mapping[str, Any],
    index: Mapping[str, tuple[str, Any]],
    unit_context: dict[str, str],
    path: str,
) -> Any:
    if set(spec) - {"ref", "unit"} or "ref" not in spec:
        raise _AdaptationError("invalid_reference_binding")
    reference = spec.get("ref")
    if not isinstance(reference, str) or not reference:
        raise _AdaptationError("invalid_reference_id")
    resolved = index.get(reference)
    if resolved is None:
        raise _AdaptationError("binding_reference_unresolved")
    kind, item = resolved
    target_unit = spec.get("unit")

    if kind == "variable":
        if target_unit is not None:
            raise _AdaptationError("unit_target_only_applies_to_quantity")
        return item.symbol
    if kind == "quantity":
        if item.unit is None:
            if target_unit is not None:
                raise _AdaptationError("cannot_convert_unitless_quantity")
            return item.value
        if not isinstance(target_unit, str):
            raise _AdaptationError("unit_bearing_quantity_requires_explicit_target_unit")
        try:
            converted = convert_exact_unit_value(item.value, item.unit, target_unit)
        except (TypeError, ValueError) as exc:
            raise _AdaptationError("quantity_unit_conversion_rejected") from exc
        unit_context[path] = target_unit
        return converted
    if target_unit is not None:
        raise _AdaptationError("unit_target_only_applies_to_quantity")
    if kind == "entity":
        return item.label
    if kind == "constraint":
        return item.expression
    if kind == "relation":
        return _compile_relation(item, index)
    raise _AdaptationError("unsupported_ir_reference_type")


def _resolve_node_output_reference(
    spec: Mapping[str, Any],
    node_outputs: Mapping[str, Any],
) -> str:
    if set(spec) != {"node_id", "path"}:
        raise _AdaptationError("invalid_node_output_reference")
    node_id = spec.get("node_id")
    path = spec.get("path")
    if not isinstance(node_id, str) or not node_id or len(node_id) > 48:
        raise _AdaptationError("invalid_node_output_id")
    if not isinstance(path, list) or not 1 <= len(path) <= 4:
        raise _AdaptationError("invalid_node_output_path")
    record = node_outputs.get(node_id)
    if not isinstance(record, Mapping) or record.get("verification_status") != "PASS":
        raise _AdaptationError("node_output_not_independently_verified")
    current: Any = record.get("result")
    for segment in path:
        if isinstance(current, dict) and isinstance(segment, str) and segment in current:
            current = current[segment]
        elif isinstance(current, list) and type(segment) is int and 0 <= segment < len(current):
            current = current[segment]
        else:
            raise _AdaptationError("node_output_path_unresolved")
    if isinstance(current, bool) or isinstance(current, float) or not isinstance(current, (str, int)):
        raise _AdaptationError("node_output_not_exact_scalar")
    exact_text = str(current)
    exact = parse_exact_number(exact_text)
    if exact is None:
        raise _AdaptationError("node_output_not_exact_number")
    return format_exact_number(exact)


def _resolve_tree(
    spec: Any,
    index: Mapping[str, tuple[str, Any]],
    unit_context: dict[str, str],
    path: str,
    node_outputs: Mapping[str, Any],
) -> Any:
    if isinstance(spec, dict):
        if "ref" in spec:
            return _resolve_reference(spec, index, unit_context, path)
        if "node_output" in spec:
            if set(spec) != {"node_output"} or not isinstance(spec["node_output"], Mapping):
                raise _AdaptationError("invalid_node_output_binding")
            return _resolve_node_output_reference(spec["node_output"], node_outputs)
        if not spec:
            raise _AdaptationError("empty_binding_object")
        result: dict[str, Any] = {}
        for key, value in spec.items():
            if not isinstance(key, str) or not key or len(key) > 80:
                raise _AdaptationError("invalid_binding_object_key")
            result[key] = _resolve_tree(value, index, unit_context, f"{path}.{key}", node_outputs)
        return result
    if isinstance(spec, list):
        if not spec:
            raise _AdaptationError("empty_binding_list")
        return [
            _resolve_tree(value, index, unit_context, f"{path}[{position}]", node_outputs)
            for position, value in enumerate(spec)
        ]
    raise _AdaptationError("binding_leaf_must_be_ir_reference")


def _validate_constant(field: str, value: Any) -> bool:
    if field in _TRUE_ONLY:
        return value is True
    allowed = _CONSTANTS.get(field)
    return isinstance(value, str) and allowed is not None and value in allowed


def adapt_ir_v2_to_operation_input(
    ir: TypedMathIRV2,
    operation: str,
    field_bindings: Mapping[str, Any],
    constants: Mapping[str, Any] | None = None,
    source_lengths: Mapping[str, int] | None = None,
    node_outputs: Mapping[str, Any] | None = None,
) -> IRV2OperationAdapterResult:
    """Resolve explicit IR references into a validated operation request.

    Binding leaves have the form {"ref": "object_id"}. A quantity with a
    physical unit additionally requires {"ref": "q_id", "unit": "m"}.
    Constants are limited to reviewed enum values and explicit true booleans;
    numeric inputs must originate from exact IR quantities.
    """
    if not isinstance(operation, str) or not operation or len(operation) > 80:
        return IRV2OperationAdapterResult(operation="", status="REJECTED", errors=("invalid_operation",))
    if not isinstance(field_bindings, Mapping):
        return IRV2OperationAdapterResult(operation=operation, status="REJECTED", errors=("field_bindings_must_be_object",))
    constants = constants or {}
    if not isinstance(constants, Mapping):
        return IRV2OperationAdapterResult(operation=operation, status="REJECTED", errors=("constants_must_be_object",))

    ir_validation = validate_typed_ir_v2(ir, source_lengths=source_lengths)
    if not ir_validation.valid:
        return IRV2OperationAdapterResult(
            operation, "REJECTED", errors=tuple("ir:" + error for error in ir_validation.errors),
            warnings=ir_validation.warnings,
        )
    if ir.ambiguity_flags:
        return IRV2OperationAdapterResult(
            operation, "CLARIFICATION_REQUIRED",
            errors=("ir_contains_ambiguity_flags",), warnings=ir_validation.warnings,
        )

    contract = get_operation_contract(operation)
    if contract is None:
        return IRV2OperationAdapterResult(operation, "REJECTED", errors=("operation_contract_unavailable",))
    allowed_fields = set(contract["required"]) | set(contract["optional"])
    if any(not isinstance(key, str) or key not in allowed_fields for key in field_bindings):
        return IRV2OperationAdapterResult(operation, "REJECTED", errors=("binding_field_not_in_operation_contract",))
    if any(not isinstance(key, str) or key not in allowed_fields for key in constants):
        return IRV2OperationAdapterResult(operation, "REJECTED", errors=("constant_field_not_in_operation_contract",))
    if set(field_bindings) & set(constants):
        return IRV2OperationAdapterResult(operation, "REJECTED", errors=("field_binding_constant_collision",))
    for field, value in constants.items():
        if not _validate_constant(field, value):
            return IRV2OperationAdapterResult(
                operation, "REJECTED", errors=("unreviewed_operation_constant:" + field,)
            )

    try:
        index = _index_ir_objects(ir)
        unit_context: dict[str, str] = {}
        if node_outputs is not None and not isinstance(node_outputs, Mapping):
            raise _AdaptationError("node_outputs_must_be_mapping")
        data = {
            field: _resolve_tree(spec, index, unit_context, field, node_outputs or {})
            for field, spec in field_bindings.items()
        }
        data.update(constants)
    except _AdaptationError as exc:
        return IRV2OperationAdapterResult(operation, "REJECTED", errors=(str(exc),))

    missing = sorted(set(contract["required"]) - set(data))
    if missing:
        return IRV2OperationAdapterResult(
            operation, "REJECTED", errors=("required_operation_fields_unbound:" + ",".join(missing),)
        )

    semantic = validate_operation_semantics(operation, data)
    if semantic.status == "NOT_IMPLEMENTED":
        return IRV2OperationAdapterResult(
            operation, "NOT_READY", errors=("operation_semantic_contract_not_implemented",),
            warnings=ir_validation.warnings,
        )
    if semantic.status != "PASS":
        return IRV2OperationAdapterResult(
            operation, "REJECTED", errors=semantic.errors or (("operation_semantics_" + semantic.status.lower()),),
            warnings=ir_validation.warnings,
        )

    warnings = list(ir_validation.warnings)
    if unit_context:
        warnings.append("explicit_unit_conversion_applied")
    return IRV2OperationAdapterResult(
        operation=operation,
        status="ADAPTED",
        data=data,
        unit_context=unit_context,
        errors=(),
        warnings=tuple(sorted(set(warnings))),
    )
