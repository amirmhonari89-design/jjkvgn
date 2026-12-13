"""Explicit, loss-aware migration from legacy Typed Math IR v1 to IR v2."""
from __future__ import annotations

from dataclasses import dataclass

from .typed_ir import TypedMathIR, validate_typed_ir
from .typed_ir_v2 import (
    IR_SCHEMA_V2_VERSION, IRV2Constraint, IRV2Quantity, IRV2SourceSpan,
    IRV2Variable, TypedMathIRV2, unit_dimension, validate_typed_ir_v2,
)


@dataclass(frozen=True)
class IRMigrationResult:
    ir: TypedMathIRV2
    warnings: tuple[str, ...]


def migrate_typed_ir_v1_to_v2(ir: TypedMathIR) -> IRMigrationResult:
    """Migrate v1 knowns/variables/constraints without retaining source text.

    Unknown legacy unit labels are intentionally not copied as if they were
    understood. The migrated item becomes unit-unspecified and receives an
    ambiguity marker so downstream solving must request clarification.
    """
    if ir.schema_version != "1.0":
        raise ValueError("unsupported_legacy_ir_version")
    validation = validate_typed_ir(ir)
    if not validation.valid:
        raise ValueError("legacy_ir_invalid")
    if ir.raw_text_present:
        raise ValueError("legacy_raw_text_present")

    warnings: list[str] = ["legacy_knowns_mapped_to_quantities"]
    ambiguity_flags = list(ir.ambiguity_flags)
    if ir.confidence is not None:
        warnings.append("legacy_confidence_not_migrated")

    variables = []
    for item in ir.variables:
        variable_unit = item.unit
        if variable_unit is not None and unit_dimension(variable_unit) is None:
            warnings.append("legacy_variable_unit_unmapped:" + item.id)
            ambiguity_flags.append("legacy_variable_unit_unmapped:" + item.id)
            variable_unit = None
        variables.append(IRV2Variable(item.id, item.symbol, item.domain, variable_unit))

    quantities = []
    for item in ir.knowns:
        quantity_unit = item.unit
        dimension = unit_dimension(quantity_unit)
        if dimension is None:
            warnings.append("legacy_quantity_unit_unmapped:" + item.id)
            ambiguity_flags.append("legacy_quantity_unit_unmapped:" + item.id)
            quantity_unit = None
            dimension = ()
        quantities.append(IRV2Quantity(
            item.id, item.value, quantity_unit, dimension,
            IRV2SourceSpan(item.source_span.source_id, item.source_span.start, item.source_span.end)
            if item.source_span else None,
        ))
    constraints = tuple(
        IRV2Constraint(
            item.id, item.kind, item.expression, tuple(item.variable_refs),
            IRV2SourceSpan(item.source_span.source_id, item.source_span.start, item.source_span.end)
            if item.source_span else None,
        )
        for item in ir.constraints
    )
    spans = tuple(IRV2SourceSpan(item.source_id, item.start, item.end) for item in ir.source_spans)
    migrated = TypedMathIRV2(
        schema_version=IR_SCHEMA_V2_VERSION,
        intent=ir.intent,
        variables=tuple(variables),
        quantities=tuple(quantities),
        unknowns=tuple(ir.unknowns),
        constraints=constraints,
        assumptions=tuple(ir.assumptions) + ("migrated_from_typed_math_ir_v1",),
        source_spans=spans,
        ambiguity_flags=tuple(sorted(set(ambiguity_flags))),
        raw_text_present=False,
    )
    result = validate_typed_ir_v2(migrated)
    if not result.valid:
        raise ValueError("migrated_ir_v2_invalid:" + ",".join(result.errors))
    return IRMigrationResult(migrated, tuple(sorted(set(warnings))))
