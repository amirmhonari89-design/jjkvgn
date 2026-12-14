"""Bounded preview planner and structured Math IR for Fahmyar.

Planning is deliberately side-effect free: it never invokes a solver, persists
user content, or returns raw operand values. Symbolic preflight uses the same
allowlisted parser contract as the engine and is labelled as preflight, not proof.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

PLANNER_VERSION = "0.3.0"
IR_VERSION = "1.1"
CONTRACT_VERSION = "1.0.0"


@dataclass(frozen=True)
class OperandDescriptor:
    name: str
    json_type: str


@dataclass(frozen=True)
class ExpressionDescriptor:
    field: str
    parse_status: str
    symbols: tuple[str, ...] = ()
    node_count: int | None = None
    tree_depth: int | None = None
    operator_types: tuple[str, ...] = ()


def _json_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return "unsupported"


def _expr_summary(expr: Any, field: str) -> ExpressionDescriptor:
    import sympy as sp

    nodes = 0
    depth_max = 0
    operators: set[str] = set()
    stack = [(expr, 1)]
    while stack:
        node, depth = stack.pop()
        nodes += 1
        depth_max = max(depth_max, depth)
        if nodes > 180 or depth_max > 64:
            raise ValueError("expression_preflight_budget_exceeded")
        if isinstance(node, sp.Basic) and node.args:
            operators.add(type(node).__name__)
            stack.extend((child, depth + 1) for child in node.args)
    return ExpressionDescriptor(
        field=field,
        parse_status="PASS",
        symbols=tuple(sorted(str(symbol) for symbol in expr.free_symbols)),
        node_count=nodes,
        tree_depth=depth_max,
        operator_types=tuple(sorted(operators)),
    )


def _parse_relation_summary(source: Any, field: str) -> dict[str, Any]:
    import re
    from .advanced_math import parse_expr_safe

    if not isinstance(source, str) or len(source) > 420:
        raise ValueError("relation_must_be_bounded_text")
    pattern = re.compile(r"<=|>=|!=|==|(?<![<>=!])=(?!=)|(?<![<>=!])<(?!=)|(?<![<>=!])>(?!=)")
    matches = list(pattern.finditer(source))
    if len(matches) != 1:
        raise ValueError("relation_count")
    match = matches[0]
    left = parse_expr_safe(source[:match.start()])
    right = parse_expr_safe(source[match.end():])
    return _expr_summary(left - right, field).__dict__


def _parse_expression_fields(data: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    from .advanced_math import AdvancedMathError, parse_expr_safe

    parsed: list[dict[str, Any]] = []
    issues: dict[str, str] = {}
    expression_fields = ("expression", "integrand", "left", "right", "polynomial", "formula", "rhs")
    for field in expression_fields:
        if field not in data:
            continue
        value = data[field]
        if not isinstance(value, str):
            issues[field] = "expression_field_must_be_text"
            continue
        try:
            summary = asdict(_expr_summary(parse_expr_safe(value), field))
            summary["symbols"] = list(summary["symbols"])
            summary["operator_types"] = list(summary["operator_types"])
            parsed.append(summary)
        except AdvancedMathError as exc:
            issues[field] = exc.code
        except ValueError:
            issues[field] = "expression_preflight_budget_exceeded"

    for field in ("equation", "inequality"):
        if field not in data:
            continue
        try:
            summary = _parse_relation_summary(data[field], field)
            summary["symbols"] = list(summary["symbols"])
            summary["operator_types"] = list(summary["operator_types"])
            parsed.append(summary)
        except AdvancedMathError as exc:
            issues[field] = exc.code
        except (TypeError, ValueError, AttributeError):
            issues[field] = "relation_preflight_rejected"

    for field in ("expressions", "components", "equations"):
        if field not in data:
            continue
        values = data[field]
        if not isinstance(values, list) or not 1 <= len(values) <= 80:
            issues[field] = "expression_list_shape_invalid"
            continue
        for index, value in enumerate(values):
            label = f"{field}[{index}]"
            try:
                if field == "equations":
                    summary = _parse_relation_summary(value, label)
                else:
                    if not isinstance(value, str):
                        raise ValueError("expression_item_must_be_text")
                    summary = asdict(_expr_summary(parse_expr_safe(value), label))
                summary["symbols"] = list(summary["symbols"])
                summary["operator_types"] = list(summary["operator_types"])
                parsed.append(summary)
            except AdvancedMathError as exc:
                issues[label] = exc.code
            except (TypeError, ValueError, AttributeError):
                issues[label] = "expression_preflight_rejected"
    return parsed, issues


def _solver_profile(operation: str, domain: str, phase: str) -> tuple[str, str, str]:
    """Return an advisory solver family, execution mode and resource profile."""
    if operation.startswith(("symbolic.", "school.", "calculus.", "multivariable.", "differential_equations.", "optimization.")):
        return "symbolic", "bounded_symbolic", "symbolic_bounded"
    if operation.startswith(("numerical.",)):
        return "numerical", "bounded_numeric", "iterative_bounded"
    if operation.startswith(("graph.", "discrete.")):
        return "graph", "bounded_graph_algorithm", "graph_bounded"
    if operation.startswith(("logic.", "proof.")):
        return "discrete_logic", "bounded_truth_table_or_identity", "combinatorial_bounded"
    if operation.startswith(("statistics.", "probability.")):
        return "statistics_probability", "bounded_statistical_kernel", "data_bounded"
    if operation.startswith(("linear_algebra.", "vectors.")):
        return "linear_algebra", "bounded_matrix_or_vector_kernel", "matrix_bounded"
    if operation.startswith(("number_theory.", "combinatorics.")):
        return "integer_math", "bounded_integer_kernel", "integer_bounded"
    if operation.startswith(("geometry.", "coordinate_geometry.", "trigonometry.")):
        return "geometry", "bounded_geometry_kernel", "geometry_bounded"
    if domain in {"arithmetic", "algebra", "fractions", "percentages", "ratios", "complex_numbers"}:
        return "exact_arithmetic", "exact_fraction_or_decimal_kernel", "exact_bounded"
    return "deterministic_registry", "closed_operation_dispatch", f"phase_{phase.lower()}_bounded"


def _verifier_profile(operation: str, solver_family: str) -> tuple[str, str]:
    if operation == "school.solve_equation":
        return "substitute_reported_roots_into_original_relation", "NOT_RUN"
    if operation in {"linear_algebra.solve_system", "numerical.linear_solve"}:
        return "compute_residual_Ax_minus_b_and_rank_consistency", "NOT_RUN"
    if operation in {"discrete.shortest_path", "graph.dijkstra", "graph.max_flow", "graph.strongly_connected_components", "graph.topological_sort"}:
        return "validate_structure_and_recompute_path_or_flow_invariants", "NOT_RUN"
    if operation.startswith("statistics.") or operation.startswith("probability."):
        return "check_domain_bounds_sample_size_and_distribution_invariants", "NOT_RUN"
    if operation.startswith("logic."):
        return "independent_boolean_truth_table_evaluation", "NOT_RUN"
    if operation.startswith("number_theory."):
        return "independent_integer_identity_or_divisibility_check", "NOT_RUN"
    if solver_family == "symbolic":
        return "substitution_or_symbolic_residual_check_where_defined", "NOT_RUN"
    return "operation_specific_independent_or_invariant_check", "NOT_RUN"


def _build_planner_dag(
    expressions: list[dict[str, Any]],
    solver_family: str,
    execution_mode: str,
    resource_profile: str,
    verifier_method: str,
) -> dict[str, Any]:
    """Build a redacted single-operation dependency DAG; never execute its nodes."""
    nodes = [
        {
            "node_id": "contract_validation",
            "node_type": "input_contract_validation",
            "status": "PASS",
            "scope": "required_optional_field_names_only",
        },
        {
            "node_id": "expression_preflight",
            "node_type": "safe_expression_preflight",
            "status": "PASS" if expressions else "NOT_APPLICABLE",
            "parsed_expression_count": len(expressions),
            "parsed_field_names": sorted({
                item["field"] for item in expressions
                if isinstance(item, dict) and isinstance(item.get("field"), str)
            }),
        },
        {
            "node_id": "solver_dispatch",
            "node_type": "closed_registry_solver_dispatch",
            "status": "NOT_RUN",
            "solver_family": solver_family,
            "execution_mode": execution_mode,
            "resource_profile": resource_profile,
        },
        {
            "node_id": "independent_verification",
            "node_type": "result_verification",
            "status": "NOT_RUN",
            "method": verifier_method,
        },
        {
            "node_id": "explanation_rendering",
            "node_type": "evidence_bound_explanation",
            "status": "NOT_RUN",
            "evidence_policy": "verified_solver_trace_only",
        },
    ]
    edges = [
        {"from": "contract_validation", "to": "expression_preflight"},
        {"from": "expression_preflight", "to": "solver_dispatch"},
        {"from": "solver_dispatch", "to": "independent_verification"},
        {"from": "independent_verification", "to": "explanation_rendering"},
    ]
    return {
        "schema": "fahmyar.planner_dag",
        "version": "1.0",
        "status": "PREVIEW_ONLY",
        "scope": "single_operation",
        "multi_operation_decomposition": "NOT_IMPLEMENTED",
        "nodes": nodes,
        "edges": edges,
        "topological_order": [
            "contract_validation",
            "expression_preflight",
            "solver_dispatch",
            "independent_verification",
            "explanation_rendering",
        ],
        "resource_assessment": {
            "profile": resource_profile,
            "basis": "static_operation_family_mapping",
            "measured_for_request": False,
            "enforcement": "math_isolation_at_execution",
        },
        "execution_performed": False,
    }


def plan_math_request(payload: dict[str, Any]) -> dict[str, Any]:
    """Build a redacted Math IR preview and execution plan; never execute math."""
    if not isinstance(payload, dict) or set(payload) != {"operation", "data"}:
        return {
            "status": "invalid_input",
            "code": "invalid_request_shape",
            "message": "درخواست باید دقیقاً شامل operation و data باشد.",
            "planner_version": PLANNER_VERSION,
            "execution_performed": False,
            "persistence": "disabled",
        }

    operation = payload.get("operation")
    data = payload.get("data")
    if not isinstance(operation, str) or not operation or len(operation) > 80 or not isinstance(data, dict):
        return {
            "status": "invalid_input",
            "code": "invalid_operation_or_data_shape",
            "message": "نام عملیات یا ساختار داده معتبر نیست.",
            "planner_version": PLANNER_VERSION,
            "execution_performed": False,
            "persistence": "disabled",
        }
    if len(data) > 64 or any(not isinstance(key, str) or len(key) > 80 for key in data):
        return {
            "status": "invalid_input",
            "code": "input_shape_budget_exceeded",
            "message": "تعداد یا نام فیلدهای ورودی از سقف پیش‌نمایش بیشتر است.",
            "planner_version": PLANNER_VERSION,
            "execution_performed": False,
            "persistence": "disabled",
        }

    # Import at call time to avoid a module import cycle with the workbench.
    from . import __version__
    from .math_workbench import supported_math_operations

    registry = {item["operation"]: item for item in supported_math_operations()}
    metadata = registry.get(operation)
    if metadata is None:
        return {
            "status": "unsupported_scope",
            "code": "unsupported_operation",
            "message": "این عملیات در رجیستری بستهٔ نسخهٔ فعلی ثبت نشده است.",
            "planner_version": PLANNER_VERSION,
            "execution_performed": False,
            "persistence": "disabled",
        }

    from .contracts import ContractRegistryError, get_operation_contract, load_operation_contract_registry
    try:
        contract_registry = load_operation_contract_registry()
        if set(contract_registry["operations"]) != set(registry):
            raise ContractRegistryError("operation_contract_registry_registry_mismatch")
        contract = get_operation_contract(operation)
    except ContractRegistryError:
        return {
            "status": "internal_error",
            "code": "operation_contract_unavailable",
            "message": "قرارداد ورودی این عملیات در این build قابل اتکا نیست؛ اجرا متوقف شد.",
            "planner_version": PLANNER_VERSION,
            "execution_performed": False,
            "persistence": "disabled",
        }
    if contract is None or contract.get("domain") != metadata["domain"] or contract.get("phase") != metadata["phase"]:
        return {
            "status": "internal_error",
            "code": "operation_contract_mismatch",
            "message": "قرارداد ورودی با رجیستری عملیات تطبیق ندارد؛ اجرا متوقف شد.",
            "planner_version": PLANNER_VERSION,
            "execution_performed": False,
            "persistence": "disabled",
        }

    allowed_fields = set(contract["required"]) | set(contract["optional"])
    provided_fields = set(data)
    missing_fields = sorted(set(contract["required"]) - provided_fields)
    unknown_field_count = len(provided_fields - allowed_fields)
    field_set_pass = not missing_fields and unknown_field_count == 0
    if not field_set_pass:
        return {
            "status": "invalid_input",
            "code": "operation_input_contract_mismatch",
            "message": "نام فیلدهای ورودی با قرارداد ثبت‌شدهٔ این عملیات سازگار نیست.",
            "input_contract": {
                "version": CONTRACT_VERSION,
                "status": "FAIL",
                "missing_required_fields": missing_fields,
                "unknown_field_count": unknown_field_count,
                "validation_scope": "required_optional_field_names_only",
            },
            "planner_version": PLANNER_VERSION,
            "execution_performed": False,
            "persistence": "disabled",
        }

    # Boolean logic has its own bounded propositional grammar; do not send
    # its operators through the arithmetic/symbolic expression parser.
    preflight_data = (
        {key: value for key, value in data.items() if key != "expression"}
        if operation == "logic.truth_table" else data
    )
    expressions, expression_issues = _parse_expression_fields(preflight_data)
    if expression_issues:
        return {
            "status": "invalid_input",
            "code": "expression_preflight_rejected",
            "message": "پیش‌بررسی عبارت با دستور زبان امن و محدود سازگار نیست؛ ورودی را اصلاح کن.",
            "expression_issues": expression_issues,
            "planner_version": PLANNER_VERSION,
            "execution_performed": False,
            "persistence": "disabled",
        }

    # Only registered field names are emitted. Unknown field names and all values
    # are excluded from preview responses to reduce accidental metadata disclosure.
    operands = [
        asdict(OperandDescriptor(name=key, json_type=_json_type(data[key])))
        for key in sorted(provided_fields & allowed_fields)
    ]
    solver_family, execution_mode, resource_profile = _solver_profile(operation, metadata["domain"], metadata["phase"])
    verifier_method, verifier_status = _verifier_profile(operation, solver_family)
    from .semantic_contracts import validate_operation_semantics
    semantic_result = validate_operation_semantics(operation, data)
    if semantic_result.status == "FAIL":
        return {
            "status": "invalid_input",
            "code": "semantic_contract_rejected",
            "message": "اعتبارسنجی نوع یا قید معنایی ورودی موفق نبود؛ اجرا متوقف شد.",
            "semantic_validation": {"status": "FAIL", "errors": list(semantic_result.errors)},
            "planner_version": PLANNER_VERSION,
            "execution_performed": False,
            "persistence": "disabled",
        }

    planner_dag = _build_planner_dag(
        expressions, solver_family, execution_mode, resource_profile, verifier_method
    )
    planner_dag["nodes"][0]["semantic_validation_status"] = semantic_result.status

    return {
        "status": "planned",
        "planner_version": PLANNER_VERSION,
        "product_version": __version__,
        "ir": {
            "schema": "fahmyar.math_ir.preview",
            "version": IR_VERSION,
            "source_kind": "structured_json_request",
            "operation": operation,
            "domain": metadata["domain"],
            "phase": metadata["phase"],
            "operands": operands,
            "parsed_expressions": expressions,
            "assumptions": [],
            "assumption_policy": "none_inferred",
            "input_contract_status": "FIELD_SET_PASS",
            "input_contract_version": CONTRACT_VERSION,
            "value_validation_status": "NOT_RUN",
        },
        "input_contract": {
            "version": CONTRACT_VERSION,
            "status": "FIELD_SET_PASS",
            "validation_scope": "required_optional_field_names_only",
            "value_type_validation": "PASS" if semantic_result.status == "PASS" else "NOT_RUN",
            "semantic_validation": semantic_result.status,
        },
        "solver_plan": {
            "solver_family": solver_family,
            "execution_mode": execution_mode,
            "resource_profile": resource_profile,
            "dispatch": "closed_allowlisted_registry",
            "execution_status": "NOT_RUN",
        },
        "verification_plan": {
            "method": verifier_method,
            "status": verifier_status,
            "independence_note": "این پاسخ فقط روش پیشنهادی را معرفی می‌کند؛ اجرای verifier مستقل در این endpoint انجام نمی‌شود.",
        },
        "planner_dag": planner_dag,
        "semantic_validation": {"status": semantic_result.status, "checks": list(semantic_result.checks), "errors": list(semantic_result.errors)},
        "execution_performed": False,
        "persistence": "disabled",
        "privacy_note": "مقادیر ورودی در خروجی تکرار نمی‌شوند و این endpoint دادهٔ مسئله را ذخیره نمی‌کند.",
    }


def plan_typed_ir_v2_operation_request(
    ir: Any,
    operation: str,
    field_bindings: dict[str, Any],
    constants: dict[str, Any] | None = None,
    source_lengths: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Plan a typed IR v2 request using the operation's semantic input contract.

    This is still a preview: it never invokes a solver, persists the IR, or
    echoes input values. Operation-specific adapters fail closed on ambiguity.
    """
    from .typed_ir_v2 import TypedMathIRV2
    from .typed_ir_v2_operation_adapter import adapt_ir_v2_to_operation_input

    if not isinstance(ir, TypedMathIRV2):
        return {
            "status": "invalid_input",
            "code": "typed_ir_v2_required",
            "execution_performed": False,
            "persistence": "disabled",
        }
    adapted = adapt_ir_v2_to_operation_input(
        ir, operation, field_bindings, constants, source_lengths=source_lengths
    )
    if adapted.status != "ADAPTED" or adapted.data is None:
        return {
            "status": "invalid_input" if adapted.status == "REJECTED" else adapted.status.lower(),
            "code": "typed_ir_v2_adapter_" + adapted.status.lower(),
            "input_contract": "typed_math_ir_v2",
            "semantic_adapter_status": adapted.status,
            "adapter_errors": list(adapted.errors),
            "adapter_warnings": list(adapted.warnings),
            "execution_performed": False,
            "persistence": "disabled",
        }

    plan = plan_math_request({"operation": operation, "data": adapted.data})
    if plan.get("status") != "planned":
        return {
            "status": plan.get("status", "invalid_input"),
            "code": plan.get("code", "typed_ir_v2_planner_rejected"),
            "input_contract": "typed_math_ir_v2",
            "semantic_adapter_status": adapted.status,
            "execution_performed": False,
            "persistence": "disabled",
        }
    if isinstance(plan.get("ir"), dict):
        plan["ir"]["source_kind"] = "typed_math_ir_v2"
        plan["ir"]["schema_version"] = ir.schema_version
    if isinstance(plan.get("input_contract"), dict):
        plan["input_contract"]["source_schema"] = ir.schema_version
        plan["input_contract"]["semantic_adapter_status"] = adapted.status
    plan["input_contract"] = plan.get("input_contract", {})
    plan["input_contract"]["unit_context"] = adapted.unit_context or {}
    plan["adapter_warnings"] = list(adapted.warnings)
    plan["execution_performed"] = False
    plan["persistence"] = "disabled"
    return plan
