"""Verifier-gated exact-numeric DAG execution for the current safe IR-v2 slice."""
from __future__ import annotations
from heapq import heappop, heappush
from typing import Any
import re
import time

from .ir_bridge_v2 import build_operation_ir_v2, typed_ir_v2_fingerprint
from .ir_v2_operation_adapter import can_lower_operation, lower_typed_ir_v2
from .math_isolation import execute_isolated_math_request
from .typed_ir_v2 import format_exact_number, parse_exact_number
from .trace_explanations import build_verified_execution_explanation

MAX_NODES = 8
MAX_TOTAL_EXECUTION_SECONDS = 40.0
_NODE_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,47}$")


def _invalid(code: str, node_id: str | None = None) -> dict[str, Any]:
    result = {
        "schema": "fahmyar.multi_operation_execution", "version": "1.0.0",
        "status": "invalid_input", "code": code, "execution_performed": False,
        "persistence": "disabled", "provider": "none", "result_values_released": False,
    }
    if node_id is not None:
        result["node_id"] = node_id
    return result


def _topological_order(ids: list[str], deps: dict[str, tuple[str, ...]]) -> tuple[str, ...] | None:
    degree = {key: len(deps[key]) for key in ids}
    children = {key: [] for key in ids}
    for target, sources in deps.items():
        for source in sources:
            children[source].append(target)
    ready = []
    for key, count in degree.items():
        if count == 0:
            heappush(ready, key)
    ordered = []
    while ready:
        source = heappop(ready)
        ordered.append(source)
        for target in sorted(children[source]):
            degree[target] -= 1
            if degree[target] == 0:
                heappush(ready, target)
    return tuple(ordered) if len(ordered) == len(ids) else None


def execute_multi_operation_request(payload: dict[str, Any]) -> dict[str, Any]:
    """Run up to eight arithmetic nodes, binding only independently verified exact values."""
    if not isinstance(payload, dict) or set(payload) != {"nodes", "bindings", "confirm_execution"}:
        return _invalid("request_shape_invalid")
    if payload.get("confirm_execution") is not True:
        return _invalid("explicit_confirmation_required")
    raw_nodes, raw_bindings = payload.get("nodes"), payload.get("bindings")
    if not isinstance(raw_nodes, list) or not 1 <= len(raw_nodes) <= MAX_NODES:
        return _invalid("node_count_out_of_bounds")
    if not isinstance(raw_bindings, list) or len(raw_bindings) > MAX_NODES:
        return _invalid("binding_count_out_of_bounds")

    ids: list[str] = []
    nodes: dict[str, dict[str, Any]] = {}
    deps: dict[str, tuple[str, ...]] = {}
    for raw in raw_nodes:
        if not isinstance(raw, dict) or set(raw) != {"node_id", "operation", "data", "depends_on"}:
            return _invalid("node_shape_invalid")
        node_id, operation, data, dependencies = (
            raw.get("node_id"), raw.get("operation"), raw.get("data"), raw.get("depends_on")
        )
        if not isinstance(node_id, str) or not _NODE_ID.fullmatch(node_id):
            return _invalid("node_identifier_invalid")
        if node_id in nodes:
            return _invalid("duplicate_node_identifier", node_id)
        if operation != "arithmetic.evaluate" or not can_lower_operation(operation):
            return _invalid("operation_outside_verified_execution_allowlist", node_id)
        if not isinstance(data, dict) or set(data) not in (set(), {"expression"}):
            return _invalid("node_input_shape_invalid", node_id)
        if "expression" in data and (
            not isinstance(data["expression"], str) or not data["expression"].strip()
            or len(data["expression"]) > 420
        ):
            return _invalid("numeric_expression_invalid", node_id)
        if not isinstance(dependencies, list) or len(dependencies) > MAX_NODES:
            return _invalid("dependency_list_invalid", node_id)
        if any(not isinstance(item, str) or not _NODE_ID.fullmatch(item) for item in dependencies):
            return _invalid("dependency_identifier_invalid", node_id)
        if len(dependencies) != len(set(dependencies)) or node_id in dependencies:
            return _invalid("dependency_list_invalid", node_id)
        ids.append(node_id)
        nodes[node_id] = {"operation": operation, "data": data}
        deps[node_id] = tuple(sorted(dependencies))

    known = set(ids)
    for node_id, sources in deps.items():
        if any(source not in known for source in sources):
            return _invalid("dependency_reference_unresolved", node_id)

    bindings: dict[str, dict[str, str]] = {}
    for item in raw_bindings:
        if not isinstance(item, dict) or set(item) != {
            "source_node", "source_path", "target_node", "target_field", "value_type"
        }:
            return _invalid("binding_shape_invalid")
        source, target = item.get("source_node"), item.get("target_node")
        if source not in known or target not in known or source == target:
            return _invalid("binding_reference_invalid")
        if (
            item.get("source_path") != "result.exact"
            or item.get("target_field") != "expression"
            or item.get("value_type") != "exact_number"
        ):
            return _invalid("binding_type_not_supported")
        if target in bindings:
            return _invalid("duplicate_target_binding", target)
        if source not in deps[target]:
            return _invalid("binding_dependency_edge_missing", target)
        bindings[target] = item

    for node_id, node in nodes.items():
        direct = "expression" in node["data"]
        bound = node_id in bindings
        if direct == bound:
            return _invalid("node_requires_exactly_one_expression_source", node_id)

    order = _topological_order(ids, deps)
    if order is None:
        return _invalid("dependency_cycle_detected")
    edge_set = {(source, target) for target, sources in deps.items() for source in sources}
    binding_set = {(item["source_node"], target) for target, item in bindings.items()}
    if edge_set != binding_set:
        return _invalid("unsupported_order_only_dependency")

    deadline = time.monotonic() + MAX_TOTAL_EXECUTION_SECONDS
    exact_results: dict[str, str] = {}
    node_statuses: list[dict[str, str]] = []
    public_results: list[dict[str, str]] = []
    execution_trace: list[dict[str, Any]] = []
    for node_id in order:
        if time.monotonic() >= deadline:
            return {
                "schema": "fahmyar.multi_operation_execution", "version": "1.0.0",
                "status": "execution_timeout", "code": "multi_operation_total_deadline_exceeded",
                "execution_performed": True, "persistence": "disabled", "provider": "none",
                "result_values_released": False, "nodes": node_statuses,
                "execution_trace": execution_trace,
                "explanation": build_verified_execution_explanation(execution_trace, complete=False),
            }
        if node_id in bindings:
            exact = exact_results.get(bindings[node_id]["source_node"])
            parsed = parse_exact_number(exact) if exact is not None else None
            if parsed is None:
                return _invalid("binding_source_value_not_exact_number", node_id)
            expression = format_exact_number(parsed)
        else:
            expression = nodes[node_id]["data"]["expression"]

        request_data = {"expression": expression}
        ir = build_operation_ir_v2("arithmetic.evaluate", request_data).ir
        typed_data = lower_typed_ir_v2(ir)
        worker_ir = build_operation_ir_v2("arithmetic.evaluate", typed_data).ir
        fingerprint = typed_ir_v2_fingerprint(worker_ir)
        solver_output, verification, _controls = execute_isolated_math_request(
            {"operation": "arithmetic.evaluate", "data": typed_data},
            typed_ir_v2_fingerprint=fingerprint,
        )
        solver_status = str(solver_output.get("status", "UNKNOWN")).upper()
        verifier_status = str(verification.get("status", "UNKNOWN")).upper()
        status_record = {
            "node_id": node_id, "solver_status": solver_status,
            "verifier_status": verifier_status,
        }
        node_statuses.append(status_record)
        execution_trace.append({
            "node_id": node_id,
            "operation": "arithmetic.evaluate",
            "input_source": (
                "verified_upstream_exact_result" if node_id in bindings
                else "explicit_numeric_expression"
            ),
            "solver_status": solver_status,
            "verifier_status": verifier_status,
        })
        if solver_status != "SOLVED" or verifier_status != "PASS":
            return {
                "schema": "fahmyar.multi_operation_execution", "version": "1.0.0",
                "status": "stopped_unverified",
                "code": "node_did_not_receive_solver_and_verifier_pass",
                "execution_performed": True, "persistence": "disabled",
                "provider": "none", "result_values_released": False,
                "nodes": node_statuses, "execution_trace": execution_trace,
                "explanation": build_verified_execution_explanation(execution_trace, complete=False),
            }
        result = solver_output.get("result")
        raw_exact = result.get("exact") if isinstance(result, dict) else None
        parsed_result = parse_exact_number(raw_exact) if isinstance(raw_exact, str) else None
        if parsed_result is None:
            return {
                "schema": "fahmyar.multi_operation_execution", "version": "1.0.0",
                "status": "stopped_unverified", "code": "result_not_exact_numeric",
                "execution_performed": True, "persistence": "disabled",
                "provider": "none", "result_values_released": False,
                "nodes": node_statuses,
            }
        canonical = format_exact_number(parsed_result)
        exact_results[node_id] = canonical
        execution_trace[-1]["exact_result"] = canonical
        public_results.append({"node_id": node_id, "exact": canonical})

    return {
        "schema": "fahmyar.multi_operation_execution", "version": "1.0.0",
        "status": "solved", "node_count": len(order), "topological_order": list(order),
        "nodes": node_statuses, "results": public_results,
        "execution_trace": execution_trace,
        "explanation": build_verified_execution_explanation(execution_trace, complete=True),
        "binding_policy": "exact_numeric_result_to_expression_after_verifier_pass",
        "execution_performed": True, "persistence": "disabled", "provider": "none",
        "result_values_released": True,
    }
