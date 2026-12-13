"""Redacted bridge from structured operation payloads to Typed Math IR v2.

The bridge is active in Planner and Solve preflight. It builds an ephemeral v2
representation and validates references, exact quantities, constraints and spans.
Legacy solver handlers still consume their versioned structured arguments; this
bridge does not claim that every kernel has been rewritten to consume IR nodes.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any
import hashlib
import json
import re

from .typed_ir_v2 import (
    IR_SCHEMA_V2_VERSION, IRV2Constraint, IRV2Entity, IRV2Quantity,
    IRV2Relation, IRV2SourceSpan, IRV2Variable, TypedMathIRV2,
    format_exact_number, parse_exact_number, unit_dimension, validate_typed_ir_v2,
)

_RELATION = re.compile(r"(<=|>=|!=|==|(?<![<>=!])=(?!=)|(?<![<>=!])<(?!=)|(?<![<>=!])>(?!=))")
_PREDICATES = {"=":"equals", "==":"equals", "!=":"not_equals",
               "<":"less_than", "<=":"less_or_equal",
               ">":"greater_than", ">=":"greater_or_equal"}
_EXPR_FIELDS = ("expression", "integrand", "left", "right", "polynomial", "formula", "rhs")
_REL_FIELDS = ("equation", "inequality")
_LIST_FIELDS = ("expressions", "components", "equations")
_SOLVE_OPS = {"school.solve_equation", "school.solve_inequality", "school.solve_system",
              "algebra.polynomial.solve", "numerical.bisection", "numerical.newton",
              "numerical.newton_system"}


class IRV2BridgeError(ValueError):
    def __init__(self, code: str, errors: tuple[str, ...] = ()):
        self.code, self.errors = code, errors
        super().__init__(code)


def typed_ir_v2_fingerprint(ir: TypedMathIRV2) -> str:
    """Return a canonical SHA-256 binding without exporting IR source content."""
    if not isinstance(ir, TypedMathIRV2):
        raise TypeError("typed_ir_v2_fingerprint_requires_ir")
    canonical = json.dumps(
        ir.to_dict(), ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


@dataclass(frozen=True)
class IRV2BridgeResult:
    ir: TypedMathIRV2
    mapped_expression_count: int
    mapped_scalar_count: int
    skipped_scalar_count: int
    validation_warnings: tuple[str, ...] = ()
    ambiguity_flags: tuple[str, ...] = ()

    def redacted_summary(self) -> dict[str, Any]:
        return {
            "schema_version": self.ir.schema_version,
            "validation_status": "PASS",
            "mapping_scope": "bounded_expression_and_exact_scalar_fields",
            "mapping_completeness": "PARTIAL_OPERATION_SEMANTICS",
            "mapped_expression_count": self.mapped_expression_count,
            "mapped_scalar_count": self.mapped_scalar_count,
            "skipped_noncanonical_scalar_count": self.skipped_scalar_count,
            "entity_count": len(self.ir.entities),
            "quantity_count": len(self.ir.quantities),
            "relation_count": len(self.ir.relations),
            "constraint_count": len(self.ir.constraints),
            "variable_count": len(self.ir.variables),
            "unknown_count": len(self.ir.unknowns),
            "source_span_count": len(self.ir.source_spans),
            "raw_text_present": False,
            "ambiguity_flag_count": len(self.ambiguity_flags),
            "ambiguity_flags": list(self.ambiguity_flags),
            "warnings": list(self.validation_warnings),
        }


def _parse_expression(source: str):
    from sympy import sstr
    from .advanced_math import parse_expr_safe
    if not isinstance(source, str) or not source.strip() or len(source) > 500:
        raise IRV2BridgeError("expression_field_out_of_bounds")
    try:
        expr = parse_expr_safe(source)
        canonical = sstr(expr)
    except Exception as exc:
        # Parser messages are intentionally hidden because they may embed the input.
        raise IRV2BridgeError("expression_outside_v2_bridge_grammar") from exc
    if not canonical or len(canonical) > 500:
        raise IRV2BridgeError("canonical_expression_out_of_bounds")
    return expr, canonical


def _canonical_scalar(value: Any) -> str | None:
    if isinstance(value, bool) or isinstance(value, float):
        return None
    if isinstance(value, int):
        return str(value)
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    exact = parse_exact_number(candidate)
    return candidate if exact is not None and format_exact_number(exact) == candidate else None


def _collect_scalar_inputs(
    data: dict[str, Any],
    expression_fields: set[str],
) -> tuple[list[IRV2Quantity], list[IRV2Entity], int, list[str], list[IRV2SourceSpan], dict[str, int]]:
    quantities: list[IRV2Quantity] = []
    entities: list[IRV2Entity] = []
    ambiguities: list[str] = []
    source_spans: list[IRV2SourceSpan] = []
    source_lengths: dict[str, int] = {}
    skipped = 0

    def add_quantity(value: Any, unit: Any = None) -> None:
        nonlocal skipped
        canonical = _canonical_scalar(value)
        if canonical is None:
            skipped += 1
            return
        index = len(quantities) + 1
        quantity_id, entity_id = f"q_input_{index}", f"e_input_{index}"
        source_id = f"src_quantity_{index}"
        span = IRV2SourceSpan(source_id, 0, len(canonical))
        source_spans.append(span)
        source_lengths[source_id] = len(canonical)

        unit_value: str | None = None
        dimension: tuple[tuple[str, int], ...] = ()
        if isinstance(unit, str) and unit:
            parsed_dimension = unit_dimension(unit)
            if parsed_dimension is None:
                # Do not echo or persist an unknown unit string in diagnostics.
                ambiguities.append("unrecognized_unit_for_structured_quantity")
            else:
                unit_value, dimension = unit, parsed_dimension

        quantities.append(IRV2Quantity(quantity_id, canonical, unit_value, dimension, span))
        entities.append(IRV2Entity(
            entity_id,
            f"structured input {index}",
            "measurement" if unit is not None else "other",
            (quantity_id,),
        ))

    def visit(value: Any, depth: int) -> None:
        nonlocal skipped
        if depth > 4 or len(quantities) >= 200:
            return
        if isinstance(value, dict):
            # A bounded value/unit pair is a single semantic Quantity. Its
            # unit is attached only when present in the reviewed unit catalog.
            if "value" in value and "unit" in value:
                add_quantity(value["value"], value["unit"])
                for key, child in sorted(value.items(), key=lambda item: str(item[0])):
                    if key not in {"value", "unit"}:
                        visit(child, depth + 1)
                return
            for _, child in sorted(value.items(), key=lambda item: str(item[0])):
                visit(child, depth + 1)
        elif isinstance(value, list):
            for child in value[:100]:
                visit(child, depth + 1)
        elif isinstance(value, (bool, float)):
            skipped += 1
        else:
            canonical = _canonical_scalar(value)
            if canonical is not None:
                add_quantity(value)
            elif isinstance(value, str) and re.search(r"\d", value):
                skipped += 1

    for key in sorted(data):
        if key not in expression_fields:
            visit(data[key], 0)
    return quantities, entities, skipped, sorted(set(ambiguities)), source_spans, source_lengths


def _relation_side_refs(expr, side: str, variable_ids: dict[str, str],
                        quantities: list[IRV2Quantity], relation_id: str) -> tuple[str, ...]:
    symbols = sorted(str(symbol) for symbol in expr.free_symbols)
    if symbols:
        return tuple(variable_ids[name] for name in symbols if name in variable_ids)
    if getattr(expr, "is_Rational", False):
        value = format_exact_number(Fraction(int(expr.p), int(expr.q)))
        quantity_id = f"q_{relation_id}_{side}"
        quantities.append(IRV2Quantity(quantity_id, value, None, ()))
        return (quantity_id,)
    return ()


def build_operation_ir_v2(operation: str, data: dict[str, Any]) -> IRV2BridgeResult:
    """Map recognized expression fields and exact scalar leaves into ephemeral IR v2."""
    if not isinstance(operation, str) or not operation or len(operation) > 80:
        raise IRV2BridgeError("operation_identifier_invalid")
    if not isinstance(data, dict) or len(data) > 64:
        raise IRV2BridgeError("structured_data_shape_invalid")

    skipped_fields = {"expression"} if operation == "logic.truth_table" else set()
    expression_fields = (set(_EXPR_FIELDS) | set(_REL_FIELDS) | set(_LIST_FIELDS)) - skipped_fields
    sources: list[tuple[str, str, str]] = []

    for field in _EXPR_FIELDS:
        if field in expression_fields and isinstance(data.get(field), str):
            sources.append((field, data[field], "expression"))
    for field in _REL_FIELDS:
        if isinstance(data.get(field), str):
            sources.append((field, data[field], "relation"))
    for field in _LIST_FIELDS:
        if field not in data:
            continue
        values = data[field]
        if not isinstance(values, list) or len(values) > 80:
            raise IRV2BridgeError("expression_list_shape_invalid")
        for index, value in enumerate(values):
            if isinstance(value, str):
                if field == "equations" and operation == "numerical.newton_system":
                    sources.append((f"{field}_{index}", value, "residual"))
                else:
                    sources.append((f"{field}_{index}", value, "relation" if field == "equations" else "expression"))
    if operation == "proof.verify_identity" and isinstance(data.get("left"), str) and isinstance(data.get("right"), str):
        sources.append(("identity_relation", data["left"] + " = " + data["right"], "relation"))
    if len(sources) > 120:
        raise IRV2BridgeError("expression_count_exceeded")

    parsed: list[dict[str, Any]] = []
    all_symbols: set[str] = set()
    source_lengths: dict[str, int] = {}
    spans: list[IRV2SourceSpan] = []
    for index, (field, raw, kind) in enumerate(sources, start=1):
        source_id = f"src_{index}"
        span = IRV2SourceSpan(source_id, 0, len(raw))
        source_lengths[source_id] = len(raw)
        spans.append(span)
        if kind == "relation":
            matches = list(_RELATION.finditer(raw))
            if len(matches) != 1:
                raise IRV2BridgeError("relation_expression_requires_one_comparison")
            match = matches[0]
            operator = match.group(1)
            left, left_text = _parse_expression(raw[:match.start()].strip())
            right, right_text = _parse_expression(raw[match.end():].strip())
            symbols = {str(s) for s in left.free_symbols | right.free_symbols}
            parsed.append({"field":field, "kind":"equation" if operator in {"=", "=="} else "inequality",
                           "canonical":f"{left_text} {operator} {right_text}", "operator":operator,
                           "left":left, "right":right, "span":span})
        elif kind == "residual":
            # The Newton-system kernel accepts residuals f_i(x)=0, not relation
            # strings. Encode that implicit zero equality explicitly in IR v2.
            left, left_text = _parse_expression(raw)
            right, right_text = _parse_expression("0")
            symbols = {str(s) for s in left.free_symbols}
            parsed.append({"field":field, "kind":"equation",
                           "canonical":f"{left_text} = {right_text}", "operator":"=",
                           "left":left, "right":right, "span":span})
        else:
            expr, canonical = _parse_expression(raw)
            symbols = {str(s) for s in expr.free_symbols}
            parsed.append({"field":field, "kind":"expression", "canonical":canonical,
                           "expression":expr, "span":span})
        if any(not symbol.isidentifier() for symbol in symbols):
            raise IRV2BridgeError("variable_identifier_outside_v2_schema")
        all_symbols.update(symbols)

    domain = data.get("domain")
    domain = domain if isinstance(domain, str) and domain in {"real", "integer", "natural", "rational", "complex"} else "real"
    variables = tuple(IRV2Variable(f"v_{i}", symbol, domain)
                      for i, symbol in enumerate(sorted(all_symbols), start=1))
    variable_ids = {item.symbol:item.id for item in variables}
    quantities, entities, skipped, scalar_ambiguities, scalar_spans, scalar_source_lengths = (
        _collect_scalar_inputs(data, expression_fields)
    )
    source_spans.extend(scalar_spans)
    source_lengths.update(scalar_source_lengths)
    constraints: list[IRV2Constraint] = []
    relations: list[IRV2Relation] = []

    for index, item in enumerate(parsed, start=1):
        expressions = (item["left"], item["right"]) if item["kind"] != "expression" else (item["expression"],)
        symbols = sorted({str(s) for expr in expressions for s in expr.free_symbols})
        refs = tuple(variable_ids[name] for name in symbols)
        constraints.append(IRV2Constraint(f"c_{index}", item["kind"], item["canonical"], refs, item["span"]))
        if item["kind"] != "expression":
            left_refs = _relation_side_refs(item["left"], "left", variable_ids, quantities, f"r_{index}")
            right_refs = _relation_side_refs(item["right"], "right", variable_ids, quantities, f"r_{index}")
            all_refs = left_refs + right_refs
            if left_refs and right_refs and len(all_refs) == len(set(all_refs)):
                relations.append(IRV2Relation(
                    f"r_{index}", _PREDICATES[item["operator"]], left_refs, right_refs, item["span"]
                ))

    unknowns = tuple(item.id for item in variables) if operation in _SOLVE_OPS else ()
    ir = TypedMathIRV2(
        schema_version=IR_SCHEMA_V2_VERSION,
        intent=operation,
        variables=variables,
        quantities=tuple(quantities),
        entities=tuple(entities),
        relations=tuple(relations),
        unknowns=unknowns,
        constraints=tuple(constraints),
        assumptions=(
            "structured_request_only", "no_unit_inference", "source_text_not_retained",
            *(("newton_residuals_interpreted_as_zero_equalities",)
              if operation == "numerical.newton_system" else ()),
        ),
        source_spans=tuple(spans),
        ambiguity_flags=tuple(scalar_ambiguities),
        raw_text_present=False,
    )
    validation = validate_typed_ir_v2(ir, source_lengths=source_lengths)
    if not validation.valid:
        raise IRV2BridgeError("typed_ir_v2_validation_failed", validation.errors)
    return IRV2BridgeResult(
        ir, len(parsed), len(entities), skipped,
        validation.warnings, tuple(scalar_ambiguities),
    )
