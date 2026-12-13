"""Typed Math IR v1 and semantic validation for conversational requests.

The IR is a temporary, versioned representation. It deliberately excludes raw
user text and never executes an expression.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
import json
from jsonschema import Draft202012Validator

IR_SCHEMA_VERSION = "1.0"
IR_SCHEMA_PATH = Path(__file__).resolve().parent / "assets" / "schemas" / "typed_math_ir_v1.schema.json"

@dataclass(frozen=True)
class SourceSpan:
    source_id: str
    start: int
    end: int

@dataclass(frozen=True)
class Variable:
    id: str
    symbol: str
    domain: str = "real"
    unit: str | None = None

@dataclass(frozen=True)
class Known:
    id: str
    value: str
    unit: str | None = None
    source_span: SourceSpan | None = None

@dataclass(frozen=True)
class Constraint:
    id: str
    kind: str
    expression: str
    variable_refs: tuple[str, ...] = ()
    source_span: SourceSpan | None = None

@dataclass(frozen=True)
class TypedMathIR:
    schema_version: str
    intent: str
    variables: tuple[Variable, ...] = ()
    knowns: tuple[Known, ...] = ()
    unknowns: tuple[str, ...] = ()
    constraints: tuple[Constraint, ...] = ()
    assumptions: tuple[str, ...] = ()
    source_spans: tuple[SourceSpan, ...] = ()
    ambiguity_flags: tuple[str, ...] = ()
    confidence: float | None = None
    raw_text_present: bool = False

    def to_dict(self) -> dict[str, Any]:
        # JSON round-trip canonicalizes tuple containers to schema-compatible arrays.
        return json.loads(json.dumps(asdict(self), ensure_ascii=False))

@dataclass(frozen=True)
class IRValidation:
    valid: bool
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

def _schema_validator() -> Draft202012Validator:
    schema = json.loads(IR_SCHEMA_PATH.read_text(encoding="utf-8"))
    return Draft202012Validator(schema)

def validate_typed_ir(ir: TypedMathIR, source_text: str | None = None) -> IRValidation:
    """Validate schema plus referential and source-span semantics."""
    payload = ir.to_dict()
    errors: list[str] = []
    warnings: list[str] = []
    for err in _schema_validator().iter_errors(payload):
        errors.append("schema:" + "/".join(str(x) for x in err.absolute_path) + ":" + err.validator)
    if ir.raw_text_present:
        errors.append("raw_text_must_not_be_stored_in_ir")
    if ir.confidence is not None and not 0 <= ir.confidence <= 1:
        errors.append("confidence_out_of_range")

    def duplicate_ids(items, kind):
        ids = [x.id for x in items]
        if len(ids) != len(set(ids)):
            errors.append(f"duplicate_{kind}_id")
    duplicate_ids(ir.variables, "variable")
    duplicate_ids(ir.knowns, "known")
    duplicate_ids(ir.constraints, "constraint")

    var_ids = {v.id for v in ir.variables}
    symbols = [v.symbol for v in ir.variables]
    if len(symbols) != len(set(symbols)):
        errors.append("duplicate_variable_symbol")
    for v in ir.variables:
        if not v.id or not v.symbol.isidentifier():
            errors.append("invalid_variable")
        if v.domain not in {"real", "integer", "natural", "rational", "complex"}:
            errors.append("unsupported_variable_domain")
    for ref in ir.unknowns:
        if ref not in var_ids:
            errors.append("unknown_variable_reference")
    for c in ir.constraints:
        if c.kind not in {"equation", "inequality", "expression"}:
            errors.append("unsupported_constraint_kind")
        if not c.expression or len(c.expression) > 500:
            errors.append("invalid_constraint_expression")
        for ref in c.variable_refs:
            if ref not in var_ids:
                errors.append("constraint_variable_reference_unresolved")
    spans = list(ir.source_spans) + [c.source_span for c in ir.constraints if c.source_span]
    spans += [k.source_span for k in ir.knowns if k.source_span]
    for s in spans:
        if s.start < 0 or s.end <= s.start:
            errors.append("invalid_source_span")
        elif source_text is not None and s.end > len(source_text):
            errors.append("source_span_out_of_bounds")
    if ir.ambiguity_flags:
        warnings.append("clarification_required")
    if not ir.constraints:
        warnings.append("no_constraint_available")
    return IRValidation(not errors, tuple(sorted(set(errors))), tuple(sorted(set(warnings))))
