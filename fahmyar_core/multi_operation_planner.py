"""Fail-closed preview planning for explicitly structured multi-operation DAGs.

This module validates graph topology and each operation's existing input contract.
Edges express ordering only: this milestone does not bind or copy solver outputs
between nodes, derive graphs from natural-language text, execute solvers, persist
user data, or claim independent result verification.
"""
from __future__ import annotations

from heapq import heappop, heappush
import re
from typing import Any

from .planner import plan_math_request

MAX_MULTI_OPERATION_NODES = 32
MAX_DEPENDENCIES_PER_NODE = 32
_NODE_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,47}$")
_NODE_KEYS = {"node_id", "operation", "data", "depends_on"}


def _invalid(code: str, *, node_index: int | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "schema": "fahmyar.multi_operation_plan",
        "version": "1.0.0",
        "status": "invalid_input",
        "code": code,
        "message": "ساختار گراف یا قرارداد یکی از عملیات معتبر نیست؛ هیچ محاسبه‌ای انجام نشد.",
        "execution_performed": False,
        "persistence": "disabled",
    }
    if node_index is not None:
        result["node_index"] = node_index
    return result


def _topological_order(
    node_ids: list[str], dependencies: dict[str, tuple[str, ...]]
) -> tuple[str, ...] | None:
    """Return a deterministic order, or None when the graph contains a cycle."""
    indegree = {node_id: len(dependencies[node_id]) for node_id in node_ids}
    followers: dict[str, list[str]] = {node_id: [] for node_id in node_ids}
    for node_id, parents in dependencies.items():
        for parent in parents:
            followers[parent].append(node_id)

    ready: list[str] = []
    for node_id, degree in indegree.items():
        if degree == 0:
            heappush(ready, node_id)

    order: list[str] = []
    while ready:
        current = heappop(ready)
        order.append(current)
        for child in sorted(followers[current]):
            indegree[child] -= 1
            if indegree[child] == 0:
                heappush(ready, child)

    if len(order) != len(node_ids):
        return None
    return tuple(order)


def plan_multi_operation_request(payload: dict[str, Any]) -> dict[str, Any]:
    """Build a redacted preview for a caller-supplied, explicit operation DAG.

    Dependencies are ordering constraints only. Until an operation-specific
    typed output/input binding contract exists, values cannot flow across nodes.
    """
    if not isinstance(payload, dict) or set(payload) != {"nodes"}:
        return _invalid("request_shape_invalid")

    raw_nodes = payload.get("nodes")
    if (
        not isinstance(raw_nodes, list)
        or not 1 <= len(raw_nodes) <= MAX_MULTI_OPERATION_NODES
    ):
        return _invalid("node_count_out_of_bounds")

    node_ids: list[str] = []
    operations: dict[str, str] = {}
    dependencies: dict[str, tuple[str, ...]] = {}
    plans: dict[str, dict[str, Any]] = {}

    for index, raw in enumerate(raw_nodes):
        if not isinstance(raw, dict) or set(raw) - _NODE_KEYS:
            return _invalid("node_shape_invalid", node_index=index)
        if not {"node_id", "operation", "data"} <= set(raw):
            return _invalid("node_required_fields_missing", node_index=index)

        node_id = raw.get("node_id")
        operation = raw.get("operation")
        data = raw.get("data")
        raw_dependencies = raw.get("depends_on", [])

        if not isinstance(node_id, str) or not _NODE_ID.fullmatch(node_id):
            return _invalid("node_identifier_invalid", node_index=index)
        if node_id in operations:
            return _invalid("duplicate_node_identifier", node_index=index)
        if not isinstance(operation, str) or not 1 <= len(operation) <= 80:
            return _invalid("operation_identifier_invalid", node_index=index)
        if not isinstance(data, dict):
            return _invalid("operation_data_shape_invalid", node_index=index)
        if (
            not isinstance(raw_dependencies, list)
            or len(raw_dependencies) > MAX_DEPENDENCIES_PER_NODE
            or any(not isinstance(item, str) or not _NODE_ID.fullmatch(item) for item in raw_dependencies)
        ):
            return _invalid("dependency_list_invalid", node_index=index)
        if len(raw_dependencies) != len(set(raw_dependencies)):
            return _invalid("duplicate_dependency", node_index=index)
        if node_id in raw_dependencies:
            return _invalid("self_dependency", node_index=index)

        node_ids.append(node_id)
        operations[node_id] = operation
        dependencies[node_id] = tuple(sorted(raw_dependencies))

        # Reuse the production Planner's current registry, semantic validation,
        # exact IR v2 bridge and redaction rules for each graph node.
        node_plan = plan_math_request({"operation": operation, "data": data})
        if node_plan.get("status") != "planned":
            return _invalid("node_operation_contract_rejected", node_index=index)
        plans[node_id] = node_plan

    known_ids = set(node_ids)
    for index, node_id in enumerate(node_ids):
        if any(parent not in known_ids for parent in dependencies[node_id]):
            return _invalid("dependency_reference_unresolved", node_index=index)

    order = _topological_order(node_ids, dependencies)
    if order is None:
        return _invalid("dependency_cycle_detected")

    edges = sorted(
        (
            {"from": parent, "to": node_id}
            for node_id, parents in dependencies.items()
            for parent in parents
        ),
        key=lambda edge: (edge["to"], edge["from"]),
    )

    nodes: list[dict[str, Any]] = []
    for node_id in node_ids:
        node_plan = plans[node_id]
        semantic = node_plan.get("semantic_validation", {})
        nodes.append({
            "node_id": node_id,
            "operation": operations[node_id],
            "depends_on": list(dependencies[node_id]),
            "input_validation_status": "PASS",
            "semantic_validation_status": (
                semantic.get("status", "UNKNOWN")
                if isinstance(semantic, dict) else "UNKNOWN"
            ),
            "typed_ir_v2_status": (
                "PASS" if isinstance(node_plan.get("typed_math_ir_v2"), dict) else "UNKNOWN"
            ),
            "execution_status": "NOT_RUN",
            "verification_status": "NOT_RUN",
        })

    return {
        "schema": "fahmyar.multi_operation_plan",
        "version": "1.0.0",
        "status": "planned",
        "scope": "explicit_structured_graph_only",
        "node_count": len(nodes),
        "nodes": nodes,
        "edges": edges,
        "topological_order": list(order),
        "dependency_semantics": "ordering_only",
        "inter_node_value_binding": "NOT_IMPLEMENTED",
        "automatic_natural_language_decomposition": "NOT_IMPLEMENTED",
        "solver_execution": "NOT_RUN",
        "independent_verification": "NOT_RUN",
        "explanation_from_execution_trace": "NOT_RUN",
        "execution_performed": False,
        "persistence": "disabled",
        "privacy_note": "مقادیر ورودی و عبارت‌های خام در پیش‌نمایش بازتاب داده نمی‌شوند.",
    }
