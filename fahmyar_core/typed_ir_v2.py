"""Versioned Typed Math IR v2 with exact numeric and semantic validation.

IR v2 stores structured mathematical facts, not the original user prompt. It
never evaluates an expression and does not convert values through binary float.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from typing import Any, Mapping
import json
import re

from jsonschema import Draft202012Validator

IR_SCHEMA_V2_VERSION = "2.0"
IR_V2_SCHEMA_PATH = Path(__file__).resolve().parent / "assets" / "schemas" / "typed_math_ir_v2.schema.json"
_NUMERIC = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+|/[1-9][0-9]*)?$")
_RELATIONS = {
    "equals", "not_equals", "less_than", "less_or_equal", "greater_than",
    "greater_or_equal", "sum_of", "difference_of", "product_of", "ratio_of",
    "multiple_of", "part_of", "unknown_relation",
}
_DIMENSION_AXES = {"L", "M", "T", "I", "Theta", "N", "J", "count", "angle"}
_UNIT_DIMENSIONS: dict[str, dict[str, int]] = {
    "1": {}, "%": {}, "percent": {},
    "m": {"L": 1}, "cm": {"L": 1}, "mm": {"L": 1}, "km": {"L": 1},
    "s": {"T": 1}, "sec": {"T": 1}, "min": {"T": 1}, "h": {"T": 1},
    "year": {"T": 1}, "yr": {"T": 1},
    "kg": {"M": 1}, "g": {"M": 1}, "A": {"I": 1}, "K": {"Theta": 1},
    "mol": {"N": 1}, "cd": {"J": 1},
    "m^2": {"L": 2}, "cm^2": {"L": 2}, "m^3": {"L": 3}, "L": {"L": 3},
    "m/s": {"L": 1, "T": -1}, "m/s^2": {"L": 1, "T": -2},
    "Hz": {"T": -1}, "N": {"M": 1, "L": 1, "T": -2},
    "J": {"M": 1, "L": 2, "T": -2}, "W": {"M": 1, "L": 2, "T": -3},
    "item": {"count": 1}, "items": {"count": 1},
    "person": {"count": 1}, "people": {"count": 1},
}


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
    unit: str | None = None
    entity_ref: str | None = None


@dataclass(frozen=True)
class IRV2Quantity:
    id: str
    value: str
    unit: str | None = None
    dimension: tuple[tuple[str, int], ...] = ()
    source_span: IRV2SourceSpan | None = None


@dataclass(frozen=True)
class IRV2Entity:
    id: str
    label: str
    kind: str = "other"
    quantity_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class IRV2Relation:
    id: str
    predicate: str
    subject_refs: tuple[str, ...]
    object_refs: tuple[str, ...] = ()
    source_span: IRV2SourceSpan | None = None


@dataclass(frozen=True)
class IRV2Constraint:
    id: str
    kind: str
    expression: str
    variable_refs: tuple[str, ...] = ()
    source_span: IRV2SourceSpan | None = None


@dataclass(frozen=True)
class TypedMathIRV2:
    schema_version: str
    intent: str
    variables: tuple[IRV2Variable, ...] = ()
    quantities: tuple[IRV2Quantity, ...] = ()
    entities: tuple[IRV2Entity, ...] = ()
    relations: tuple[IRV2Relation, ...] = ()
    unknowns: tuple[str, ...] = ()
    constraints: tuple[IRV2Constraint, ...] = ()
    assumptions: tuple[str, ...] = ()
    source_spans: tuple[IRV2SourceSpan, ...] = ()
    ambiguity_flags: tuple[str, ...] = ()
    raw_text_present: bool = False

    def to_dict(self) -> dict[str, Any]:
        return json.loads(json.dumps(asdict(self), ensure_ascii=False))


@dataclass(frozen=True)
class IRV2Validation:
    valid: bool
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


def parse_exact_number(value: str) -> Fraction | None:
    """Parse a canonical integer/decimal/fraction exactly; never through float."""
    if not isinstance(value, str) or not _NUMERIC.fullmatch(value):
        return None
    try:
        if "/" in value:
            numerator, denominator = value.split("/", 1)
            return Fraction(int(numerator), int(denominator))
        return Fraction(Decimal(value))
    except (ValueError, ZeroDivisionError, InvalidOperation):
        return None


def _finite_decimal_text(value: Fraction) -> str | None:
    denominator = value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    if denominator != 1:
        return None
    scale = max(twos, fives)
    multiplier = (2 ** (scale - twos)) * (5 ** (scale - fives))
    scaled = value.numerator * multiplier
    sign = "-" if scaled < 0 else ""
    digits = str(abs(scaled))
    if scale == 0:
        return sign + digits
    digits = digits.rjust(scale + 1, "0")
    whole, fractional = digits[:-scale], digits[-scale:]
    fractional = fractional.rstrip("0")
    return sign + whole + (("." + fractional) if fractional else "")


def format_exact_number(value: Fraction | Decimal | int) -> str:
    """Canonical exact display: finite decimal where possible, otherwise p/q."""
    if isinstance(value, bool):
        raise TypeError("boolean_is_not_a_number")
    if isinstance(value, int):
        exact = Fraction(value, 1)
    elif isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("non_finite_number")
        exact = Fraction(value)
    elif isinstance(value, Fraction):
        exact = value
    else:
        raise TypeError("unsupported_exact_number_type")
    decimal_text = _finite_decimal_text(exact)
    return decimal_text if decimal_text is not None else f"{exact.numerator}/{exact.denominator}"


def _is_canonical_exact_number(text: str, exact: Fraction) -> bool:
    # Preserve an explicitly supplied reduced fraction even when it also has
    # a finite decimal representation (for example 3/4); never round it.
    if "/" in text:
        return exact.denominator > 1 and text == f"{exact.numerator}/{exact.denominator}"
    return format_exact_number(exact) == text



# Exact rational multipliers to SI base units. Offset-based units (for example
# Celsius) are intentionally absent; they require affine conversion semantics.
_UNIT_SCALE_TO_BASE: dict[str, Fraction] = {
    "1": Fraction(1), "%": Fraction(1, 100), "percent": Fraction(1, 100),
    "m": Fraction(1), "cm": Fraction(1, 100), "mm": Fraction(1, 1000),
    "km": Fraction(1000),
    "s": Fraction(1), "sec": Fraction(1), "min": Fraction(60), "h": Fraction(3600),
    "year": Fraction(31557600), "yr": Fraction(31557600),
    "kg": Fraction(1), "g": Fraction(1, 1000),
    "A": Fraction(1), "K": Fraction(1), "mol": Fraction(1), "cd": Fraction(1),
    "m^2": Fraction(1), "cm^2": Fraction(1, 10000),
    "m^3": Fraction(1), "L": Fraction(1, 1000),
    "m/s": Fraction(1), "m/s^2": Fraction(1),
    "Hz": Fraction(1), "N": Fraction(1), "J": Fraction(1), "W": Fraction(1),
    "item": Fraction(1), "items": Fraction(1),
    "person": Fraction(1), "people": Fraction(1),
}
_UNIT_CONVERSION_FAMILY: dict[str, str] = {
    "1": "dimensionless", "%": "dimensionless", "percent": "dimensionless",
    "m": "length", "cm": "length", "mm": "length", "km": "length",
    "s": "time", "sec": "time", "min": "time", "h": "time",
    "year": "time", "yr": "time",
    "kg": "mass", "g": "mass",
    "A": "current", "K": "temperature", "mol": "amount", "cd": "luminous_intensity",
    "m^2": "area", "cm^2": "area", "m^3": "volume", "L": "volume",
    "m/s": "speed", "m/s^2": "acceleration", "Hz": "frequency",
    "N": "force", "J": "energy", "W": "power",
    "item": "item_count", "items": "item_count",
    "person": "person_count", "people": "person_count",
}


def convert_exact_unit_value(
    value: str | Fraction | Decimal | int,
    source_unit: str,
    target_unit: str,
) -> str:
    """Convert a quantity exactly; reject unknown, incompatible, or affine units.

    Conversion uses rational scale factors only, so no binary float is created.
    Units with the same physical dimension but different semantic count families
    (such as persons and items) are not interchangeable.
    """
    if not isinstance(source_unit, str) or not isinstance(target_unit, str):
        raise TypeError("unit_names_must_be_strings")
    source_dimension = unit_dimension(source_unit)
    target_dimension = unit_dimension(target_unit)
    if source_dimension is None or target_dimension is None:
        raise ValueError("unknown_unit")
    if source_dimension != target_dimension:
        raise ValueError("incompatible_unit_dimensions")
    if _UNIT_CONVERSION_FAMILY.get(source_unit) != _UNIT_CONVERSION_FAMILY.get(target_unit):
        raise ValueError("incompatible_unit_families")
    if source_unit not in _UNIT_SCALE_TO_BASE or target_unit not in _UNIT_SCALE_TO_BASE:
        raise ValueError("unit_conversion_not_supported")

    if isinstance(value, bool):
        raise TypeError("boolean_is_not_a_number")
    if isinstance(value, str):
        exact = parse_exact_number(value)
        if exact is None or not _is_canonical_exact_number(value, exact):
            raise ValueError("value_must_be_canonical_exact_number")
    elif isinstance(value, int):
        exact = Fraction(value)
    elif isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("non_finite_number")
        exact = Fraction(value)
    elif isinstance(value, Fraction):
        exact = value
    else:
        raise TypeError("unsupported_exact_number_type")

    converted = exact * _UNIT_SCALE_TO_BASE[source_unit] / _UNIT_SCALE_TO_BASE[target_unit]
    return format_exact_number(converted)


def unit_dimension(unit: str | None) -> tuple[tuple[str, int], ...] | None:
    """Return a canonical dimension vector, or None for an unregistered unit."""
    if unit is None:
        return ()
    dimensions = _UNIT_DIMENSIONS.get(unit)
    if dimensions is None:
        return None
    return tuple(sorted((axis, power) for axis, power in dimensions.items() if power))


def _dimension_dict(dimension: tuple[tuple[str, int], ...]) -> dict[str, int]:
    return {axis: power for axis, power in dimension}


_ALLOWED_FUNCTIONS = {
    "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh",
    "exp", "log", "ln", "sqrt", "abs", "floor", "ceil",
}
_ALLOWED_CONSTANTS = {"pi", "E", "I"}
_COMPARISON = re.compile(r"(<=|>=|==|!=|=|<|>)")


def _constraint_names(expression: str, expected_symbols: set[str]) -> tuple[set[str] | None, str | None]:
    """Parse a bounded mathematical expression into a strict, non-executing AST.

    No eval/exec, attribute access, indexing, comprehensions, lambdas, or
    arbitrary function calls are accepted. Variable names must match the
    declared variable references exactly.
    """
    import ast
    from decimal import Decimal, InvalidOperation

    if not isinstance(expression, str) or not expression or len(expression) > 500:
        return None, "invalid_constraint_expression"
    comparison_matches = list(_COMPARISON.finditer(expression))
    if len(comparison_matches) > 1:
        return None, "constraint_multiple_comparisons"
    comparison = comparison_matches[0] if comparison_matches else None
    if comparison:
        left, right = expression[:comparison.start()].strip(), expression[comparison.end():].strip()
        operator = comparison.group(1)
        if not left or not right:
            return None, "constraint_missing_comparison_operand"
    else:
        left, right, operator = expression.strip(), None, None

    # v2 expressions use mathematical caret notation; map it to Python's AST power node.
    parts = [left] + ([right] if right is not None else [])
    discovered: set[str] = set()
    total_nodes = 0

    def parse_side(source: str) -> str | None:
        nonlocal total_nodes
        # Bound nesting before invoking the parser to avoid pathological
        # recursive parse work on attacker-controlled expressions.
        nesting = 0
        for char in source:
            if char == "(":
                nesting += 1
                if nesting > 48:
                    return "constraint_expression_complexity_exceeded"
            elif char == ")":
                nesting -= 1
                if nesting < 0:
                    return "constraint_expression_syntax_invalid"
        if nesting != 0:
            return "constraint_expression_syntax_invalid"
        normalized_source = source.replace("^", "**")
        try:
            tree = ast.parse(normalized_source, mode="eval")
        except (SyntaxError, ValueError, TypeError, RecursionError):
            return "constraint_expression_syntax_invalid"

        def visit(node: ast.AST, depth: int = 0) -> str | None:
            nonlocal total_nodes
            total_nodes += 1
            if total_nodes > 180 or depth > 24:
                return "constraint_expression_complexity_exceeded"
            if isinstance(node, ast.Expression):
                return visit(node.body, depth + 1)
            if isinstance(node, ast.Constant):
                if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                    return "constraint_literal_type_unsupported"
                segment = ast.get_source_segment(normalized_source, node)
                try:
                    value = Decimal(segment or str(node.value))
                except (InvalidOperation, ValueError):
                    return "constraint_numeric_literal_invalid"
                if not value.is_finite() or abs(value) > Decimal("1e100"):
                    return "constraint_numeric_literal_out_of_range"
                return None
            if isinstance(node, ast.Name):
                if node.id in expected_symbols:
                    discovered.add(node.id)
                    return None
                if node.id in _ALLOWED_CONSTANTS:
                    return None
                return "constraint_symbol_unresolved"
            if isinstance(node, ast.BinOp):
                if not isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.FloorDiv)):
                    return "constraint_operator_unsupported"
                if isinstance(node.op, ast.Pow):
                    exponent = node.right
                    if isinstance(exponent, ast.UnaryOp) and isinstance(exponent.op, (ast.UAdd, ast.USub)):
                        literal = exponent.operand
                        if not isinstance(literal, ast.Constant) or isinstance(literal.value, bool) or not isinstance(literal.value, int):
                            return "constraint_power_out_of_range"
                        power = -literal.value if isinstance(exponent.op, ast.USub) else literal.value
                    elif isinstance(exponent, ast.Constant) and not isinstance(exponent.value, bool) and isinstance(exponent.value, int):
                        power = exponent.value
                    else:
                        return "constraint_power_out_of_range"
                    if abs(power) > 12:
                        return "constraint_power_out_of_range"
                left_error = visit(node.left, depth + 1)
                return left_error or visit(node.right, depth + 1)
            if isinstance(node, ast.UnaryOp):
                if not isinstance(node.op, (ast.UAdd, ast.USub)):
                    return "constraint_unary_operator_unsupported"
                return visit(node.operand, depth + 1)
            if isinstance(node, ast.Call):
                if not isinstance(node.func, ast.Name) or node.func.id not in _ALLOWED_FUNCTIONS:
                    return "constraint_function_not_allowlisted"
                if node.keywords or not 1 <= len(node.args) <= 3:
                    return "constraint_function_arity_invalid"
                for argument in node.args:
                    error = visit(argument, depth + 1)
                    if error:
                        return error
                return None
            return "constraint_ast_node_unsupported"

        return visit(tree)

    for part in parts:
        error = parse_side(part)
        if error:
            return None, error
    if discovered != expected_symbols:
        return None, "constraint_variable_reference_mismatch"
    return discovered, None



def typed_math_ir_v2_from_dict(
    payload: Mapping[str, Any],
    source_lengths: Mapping[str, int] | None = None,
) -> TypedMathIRV2:
    """Decode an untrusted JSON object into a typed IR v2 value.

    The JSON Schema is checked before constructing dataclasses. Unknown fields,
    malformed nested objects, non-finite numbers, and raw-text-bearing payloads
    are rejected with stable error codes; submitted values are never echoed.
    """
    if not isinstance(payload, Mapping):
        raise ValueError("ir_payload_must_be_object")
    schema = json.loads(IR_V2_SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        errors = list(Draft202012Validator(schema).iter_errors(dict(payload)))
    except Exception as exc:
        raise ValueError("ir_schema_validation_failed") from exc
    if errors:
        raise ValueError("ir_schema_validation_failed")

    has_source_spans = bool(payload.get("source_spans")) or any(
        item.get("source_span") is not None
        for group in ("quantities", "relations", "constraints")
        for item in payload.get(group, [])
    )
    if has_source_spans and source_lengths is None:
        raise ValueError("ir_source_lengths_required")
    if source_lengths is not None and (
        not isinstance(source_lengths, Mapping)
        or any(not isinstance(key, str) or not key or type(value) is not int or value < 0
               for key, value in source_lengths.items())
    ):
        raise ValueError("ir_source_lengths_invalid")

    def span(value: Any) -> IRV2SourceSpan | None:
        if value is None:
            return None
        if not isinstance(value, Mapping):
            raise ValueError("ir_source_span_invalid")
        return IRV2SourceSpan(
            source_id=value["source_id"], start=value["start"], end=value["end"]
        )

    try:
        variables = tuple(
            IRV2Variable(
                id=item["id"], symbol=item["symbol"],
                domain=item["domain"], unit=item.get("unit"),
                entity_ref=item.get("entity_ref"),
            )
            for item in payload["variables"]
        )
        quantities = tuple(
            IRV2Quantity(
                id=item["id"], value=item["value"], unit=item.get("unit"),
                dimension=tuple((axis, power) for axis, power in item["dimension"]),
                source_span=span(item.get("source_span")),
            )
            for item in payload["quantities"]
        )
        entities = tuple(
            IRV2Entity(
                id=item["id"], label=item["label"], kind=item["kind"],
                quantity_refs=tuple(item["quantity_refs"]),
            )
            for item in payload["entities"]
        )
        relations = tuple(
            IRV2Relation(
                id=item["id"], predicate=item["predicate"],
                subject_refs=tuple(item["subject_refs"]),
                object_refs=tuple(item["object_refs"]),
                source_span=span(item.get("source_span")),
            )
            for item in payload["relations"]
        )
        constraints = tuple(
            IRV2Constraint(
                id=item["id"], kind=item["kind"], expression=item["expression"],
                variable_refs=tuple(item["variable_refs"]),
                source_span=span(item.get("source_span")),
            )
            for item in payload["constraints"]
        )
        result = TypedMathIRV2(
            schema_version=payload["schema_version"],
            intent=payload["intent"],
            variables=variables,
            quantities=quantities,
            entities=entities,
            relations=relations,
            unknowns=tuple(payload["unknowns"]),
            constraints=constraints,
            assumptions=tuple(payload["assumptions"]),
            source_spans=tuple(span(item) for item in payload["source_spans"]),
            ambiguity_flags=tuple(payload["ambiguity_flags"]),
            raw_text_present=payload["raw_text_present"],
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("ir_payload_decode_failed") from exc

    validation = validate_typed_ir_v2(result, source_lengths=source_lengths)
    if not validation.valid:
        raise ValueError("ir_semantic_validation_failed")
    return result


def validate_typed_ir_v2(
    ir: TypedMathIRV2,
    source_length: int | None = None,
    source_lengths: Mapping[str, int] | None = None,
) -> IRV2Validation:
    """Validate schema, globally unique IDs, references, units and exact values.

    source_length preserves the previous compatibility API. New callers should
    supply source_lengths so each source span is bound to a known source ID.
    """
    schema = json.loads(IR_V2_SCHEMA_PATH.read_text(encoding="utf-8"))
    errors: list[str] = []
    warnings: list[str] = []
    for err in Draft202012Validator(schema).iter_errors(ir.to_dict()):
        errors.append("schema:" + "/".join(str(x) for x in err.absolute_path) + ":" + err.validator)

    if ir.schema_version != IR_SCHEMA_V2_VERSION:
        errors.append("unsupported_ir_version")
    if ir.raw_text_present:
        errors.append("raw_text_must_not_be_stored_in_ir")

    all_objects = (
        list(ir.variables) + list(ir.quantities) + list(ir.entities)
        + list(ir.relations) + list(ir.constraints)
    )
    all_ids = [item.id for item in all_objects]
    if len(all_ids) != len(set(all_ids)):
        errors.append("duplicate_ir_object_id")

    def ids(items: tuple[Any, ...], label: str) -> set[str]:
        values = [item.id for item in items]
        if len(values) != len(set(values)):
            errors.append("duplicate_" + label + "_id")
        return set(values)

    variable_ids = ids(ir.variables, "variable")
    quantity_ids = ids(ir.quantities, "quantity")
    entity_ids = ids(ir.entities, "entity")
    ids(ir.relations, "relation")
    ids(ir.constraints, "constraint")

    symbols = [item.symbol for item in ir.variables]
    if len(symbols) != len(set(symbols)):
        errors.append("duplicate_variable_symbol")
    for item in ir.variables:
        if not item.symbol.isidentifier():
            errors.append("invalid_variable_symbol")
        if item.domain not in {"real", "integer", "natural", "rational", "complex"}:
            errors.append("unsupported_variable_domain")
        if item.unit is not None and item.unit not in _UNIT_DIMENSIONS:
            errors.append("unsupported_variable_unit")
        if item.entity_ref is not None and item.entity_ref not in entity_ids:
            errors.append("variable_entity_reference_unresolved")

    for item in ir.quantities:
        exact = parse_exact_number(item.value)
        if exact is None or not _is_canonical_exact_number(item.value, exact):
            errors.append("quantity_value_not_canonical_exact_number")
        axes = [axis for axis, _ in item.dimension]
        if len(axes) != len(set(axes)):
            errors.append("duplicate_dimension_axis")
        if any(
            axis not in _DIMENSION_AXES
            or type(power) is not int
            or power == 0
            or abs(power) > 12
            for axis, power in item.dimension
        ):
            errors.append("invalid_dimension_vector")
        if item.unit is not None:
            expected_dimension = unit_dimension(item.unit)
            if expected_dimension is None:
                errors.append("unsupported_quantity_unit")
            elif _dimension_dict(item.dimension) != _dimension_dict(expected_dimension):
                errors.append("unit_dimension_mismatch")

    for item in ir.entities:
        if item.kind not in {"person", "object", "place", "set", "measurement", "other"}:
            errors.append("unsupported_entity_kind")
        if len(item.quantity_refs) != len(set(item.quantity_refs)):
            errors.append("duplicate_entity_quantity_reference")
        if any(ref not in quantity_ids for ref in item.quantity_refs):
            errors.append("entity_quantity_reference_unresolved")

    for item in ir.relations:
        if item.predicate not in _RELATIONS:
            errors.append("unsupported_relation_predicate")
        if not item.subject_refs:
            errors.append("empty_relation_subject")
        if item.predicate != "unknown_relation" and not item.object_refs:
            errors.append("empty_relation_object")
        if item.predicate in {"sum_of", "difference_of", "product_of", "ratio_of"} and len(item.object_refs) < 2:
            errors.append("relation_arity_invalid")
        refs = item.subject_refs + item.object_refs
        if len(refs) != len(set(refs)):
            errors.append("duplicate_relation_reference")
        if any(ref not in entity_ids | quantity_ids | variable_ids for ref in refs):
            errors.append("relation_reference_unresolved")

    if len(ir.unknowns) != len(set(ir.unknowns)):
        errors.append("duplicate_unknown_reference")
    if any(ref not in variable_ids for ref in ir.unknowns):
        errors.append("unknown_variable_reference")

    variable_by_id = {item.id: item.symbol for item in ir.variables}
    for item in ir.constraints:
        if item.kind not in {"equation", "inequality", "expression"}:
            errors.append("unsupported_constraint_kind")
        if not item.expression or len(item.expression) > 500:
            errors.append("invalid_constraint_expression")
        if len(item.variable_refs) != len(set(item.variable_refs)):
            errors.append("duplicate_constraint_variable_reference")
        if any(ref not in variable_ids for ref in item.variable_refs):
            errors.append("constraint_variable_reference_unresolved")
            continue
        expected_symbols = {variable_by_id[ref] for ref in item.variable_refs}
        comparison = _COMPARISON.search(item.expression)
        if item.kind == "expression" and comparison:
            errors.append("expression_constraint_must_not_contain_comparison")
            continue
        if item.kind == "equation" and (comparison is None or comparison.group(1) not in {"=", "=="}):
            errors.append("equation_constraint_requires_equality")
            continue
        if item.kind == "inequality" and (comparison is None or comparison.group(1) not in {"<", "<=", ">", ">=", "!="}):
            errors.append("inequality_constraint_requires_comparison")
            continue
        _, parse_error = _constraint_names(item.expression, expected_symbols)
        if parse_error:
            errors.append(parse_error)

    spans = list(ir.source_spans) + [
        item.source_span for item in ir.quantities + ir.relations + ir.constraints
        if item.source_span is not None
    ]
    for span in spans:
        if not span.source_id or span.start < 0 or span.end <= span.start:
            errors.append("invalid_source_span")
            continue
        if source_lengths is not None:
            length = source_lengths.get(span.source_id)
            if length is None:
                errors.append("source_span_source_unresolved")
            elif span.end > length:
                errors.append("source_span_out_of_bounds")
        elif source_length is not None and span.end > source_length:
            errors.append("source_span_out_of_bounds")

    if ir.ambiguity_flags:
        warnings.append("clarification_required")
    if not ir.constraints and not ir.relations:
        warnings.append("no_relations_or_constraints_available")
    if any(item.unit is None for item in ir.quantities):
        warnings.append("quantity_unit_unspecified")
    return IRV2Validation(not errors, tuple(sorted(set(errors))), tuple(sorted(set(warnings))))
