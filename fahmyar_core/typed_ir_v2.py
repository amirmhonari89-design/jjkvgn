"""Additive typed Math IR v2 with fail-closed semantic validation."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
import json, re
from jsonschema import Draft202012Validator

IR_SCHEMA_V2_VERSION = "2.0"
IR_V2_SCHEMA_PATH = Path(__file__).resolve().parent / "assets" / "schemas" / "typed_math_ir_v2.schema.json"
_NUMERIC = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?$")
_RELATIONS = {"equals","not_equals","less_than","less_or_equal","greater_than","greater_or_equal","sum_of","difference_of","product_of","ratio_of","multiple_of","part_of","unknown_relation"}

@dataclass(frozen=True)
class IRV2SourceSpan:
    source_id: str
    start: int
    end: int

@dataclass(frozen=True)
class IRV2Variable:
    id: str
    symbol: str
    domain: str = "real"

@dataclass(frozen=True)
class IRV2Quantity:
    id: str
    value: str
    unit: str | None = None
    dimension: tuple[tuple[str,int], ...] = ()
    source_span: IRV2SourceSpan | None = None

@dataclass(frozen=True)
class IRV2Entity:
    id: str
    label: str
    kind: str = "other"
    quantity_refs: tuple[str,...] = ()

@dataclass(frozen=True)
class IRV2Relation:
    id: str
    predicate: str
    subject_refs: tuple[str,...]
    object_refs: tuple[str,...] = ()
    source_span: IRV2SourceSpan | None = None

@dataclass(frozen=True)
class IRV2Constraint:
    id: str
    kind: str
    expression: str
    variable_refs: tuple[str,...] = ()
    source_span: IRV2SourceSpan | None = None

@dataclass(frozen=True)
class TypedMathIRV2:
    schema_version: str
    intent: str
    variables: tuple[IRV2Variable,...] = ()
    quantities: tuple[IRV2Quantity,...] = ()
    entities: tuple[IRV2Entity,...] = ()
    relations: tuple[IRV2Relation,...] = ()
    unknowns: tuple[str,...] = ()
    constraints: tuple[IRV2Constraint,...] = ()
    assumptions: tuple[str,...] = ()
    source_spans: tuple[IRV2SourceSpan,...] = ()
    ambiguity_flags: tuple[str,...] = ()
    raw_text_present: bool = False
    def to_dict(self) -> dict[str,Any]:
        return json.loads(json.dumps(asdict(self),ensure_ascii=False))

@dataclass(frozen=True)
class IRV2Validation:
    valid: bool
    errors: tuple[str,...] = ()
    warnings: tuple[str,...] = ()

def validate_typed_ir_v2(ir: TypedMathIRV2, source_length: int | None = None) -> IRV2Validation:
    schema=json.loads(IR_V2_SCHEMA_PATH.read_text(encoding="utf-8"))
    errors=[]; warnings=[]
    for err in Draft202012Validator(schema).iter_errors(ir.to_dict()):
        errors.append("schema:"+"/".join(str(x) for x in err.absolute_path)+":"+err.validator)
    if ir.schema_version != IR_SCHEMA_V2_VERSION: errors.append("unsupported_ir_version")
    if ir.raw_text_present: errors.append("raw_text_must_not_be_stored_in_ir")
    def ids(items,label):
        values=[x.id for x in items]
        if len(values)!=len(set(values)): errors.append("duplicate_"+label+"_id")
        return set(values)
    vids=ids(ir.variables,"variable"); qids=ids(ir.quantities,"quantity")
    eids=ids(ir.entities,"entity"); ids(ir.relations,"relation"); ids(ir.constraints,"constraint")
    symbols=[x.symbol for x in ir.variables]
    if len(symbols)!=len(set(symbols)): errors.append("duplicate_variable_symbol")
    for x in ir.variables:
        if not x.symbol.isidentifier(): errors.append("invalid_variable_symbol")
        if x.domain not in {"real","integer","natural","rational","complex"}: errors.append("unsupported_variable_domain")
    for x in ir.quantities:
        if not _NUMERIC.fullmatch(x.value): errors.append("quantity_value_not_canonical_decimal")
        axes=[a for a,_ in x.dimension]
        if len(axes)!=len(set(axes)): errors.append("duplicate_dimension_axis")
        if any(not a.isidentifier() or not isinstance(p,int) or abs(p)>12 for a,p in x.dimension): errors.append("invalid_dimension_vector")
    for x in ir.entities:
        if x.kind not in {"person","object","place","set","measurement","other"}: errors.append("unsupported_entity_kind")
        if any(ref not in qids for ref in x.quantity_refs): errors.append("entity_quantity_reference_unresolved")
    for x in ir.relations:
        if x.predicate not in _RELATIONS: errors.append("unsupported_relation_predicate")
        refs=x.subject_refs+x.object_refs
        if not refs: errors.append("empty_relation")
        if any(ref not in eids|qids|vids for ref in refs): errors.append("relation_reference_unresolved")
    if any(ref not in vids for ref in ir.unknowns): errors.append("unknown_variable_reference")
    for x in ir.constraints:
        if x.kind not in {"equation","inequality","expression"}: errors.append("unsupported_constraint_kind")
        if not x.expression or len(x.expression)>500: errors.append("invalid_constraint_expression")
        if any(ref not in vids for ref in x.variable_refs): errors.append("constraint_variable_reference_unresolved")
    spans=list(ir.source_spans)+[x.source_span for x in ir.quantities+ir.relations+ir.constraints if x.source_span]
    for s in spans:
        if s.start<0 or s.end<=s.start: errors.append("invalid_source_span")
        elif source_length is not None and s.end>source_length: errors.append("source_span_out_of_bounds")
    if ir.ambiguity_flags: warnings.append("clarification_required")
    if not ir.constraints and not ir.relations: warnings.append("no_relations_or_constraints_available")
    return IRV2Validation(not errors,tuple(sorted(set(errors))),tuple(sorted(set(warnings))))
