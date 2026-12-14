"""Bounded multi-operation DAG planning and verified sequential execution."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import json
import hmac
import re
import threading
import time
from typing import Any, Callable, Mapping

from .contracts import get_operation_contract
from .math_isolation import (
    MathIsolationBusy, MathIsolationError, MathIsolationInputError,
    MathIsolationTimeout, execute_isolated_math_request, public_execution_controls,
)
from .math_result_policy import assess_math_result, verification_payload
from .typed_ir_v2 import TypedMathIRV2, validate_typed_ir_v2
from .typed_ir_v2_operation_adapter import adapt_ir_v2_to_operation_input

MAX_DAG_NODES = 8
MAX_BINDING_DEPTH = 6
MAX_BINDING_LEAVES = 64
MAX_TOTAL_EXECUTION_SECONDS = 45.0
_NODE_ID = re.compile(r"^[a-z][a-z0-9_-]{0,47}$")


class DAGValidationError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class DAGPlan:
    status: str
    fingerprint: str
    order: tuple[str, ...]
    nodes: tuple[dict[str, Any], ...]
    edges: tuple[dict[str, str], ...]
    errors: tuple[str, ...] = ()


class DAGCancellationRegistry:
    """Small in-memory, best-effort cancellation registry; never stores request payloads."""

    def __init__(self, max_active: int = 128):
        self._lock = threading.Lock()
        self._events: dict[str, tuple[threading.Event, float]] = {}
        self._max_active = max_active

    def register(self, request_id: str) -> threading.Event:
        if not isinstance(request_id, str) or not re.fullmatch(r"[A-Fa-f0-9-]{8,64}", request_id):
            raise DAGValidationError("invalid_dag_request_id")
        with self._lock:
            now = time.monotonic()
            self._events = {
                key: value for key, value in self._events.items()
                if value[1] > now
            }
            if len(self._events) >= self._max_active:
                raise DAGValidationError("dag_cancellation_capacity_reached")
            if request_id in self._events:
                raise DAGValidationError("dag_request_id_already_active")
            event = threading.Event()
            self._events[request_id] = (event, now + 600.0)
            return event

    def cancel(self, request_id: str) -> bool:
        with self._lock:
            item = self._events.get(request_id)
            if item is None or item[1] <= time.monotonic():
                self._events.pop(request_id, None)
                return False
            item[0].set()
            return True

    def release(self, request_id: str) -> None:
        with self._lock:
            self._events.pop(request_id, None)


CANCELLATIONS = DAGCancellationRegistry()


def _walk_bindings(value: Any, *, depth: int = 0, leaves: list[int] | None = None):
    if leaves is None:
        leaves = [0]
    if depth > MAX_BINDING_DEPTH:
        raise DAGValidationError("dag_binding_depth_exceeded")
    if isinstance(value, dict):
        if "ref" in value or "node_output" in value:
            leaves[0] += 1
            if leaves[0] > MAX_BINDING_LEAVES:
                raise DAGValidationError("dag_binding_leaf_limit_exceeded")
            if "ref" in value and (
                set(value) - {"ref", "unit"} or not isinstance(value.get("ref"), str)
            ):
                raise DAGValidationError("dag_ir_reference_malformed")
            if "node_output" in value:
                spec = value["node_output"]
                if not isinstance(spec, dict) or set(spec) != {"node_id", "path"}:
                    raise DAGValidationError("dag_node_output_reference_malformed")
                node_id, path = spec.get("node_id"), spec.get("path")
                if not isinstance(node_id, str) or not _NODE_ID.fullmatch(node_id):
                    raise DAGValidationError("dag_node_output_id_invalid")
                if (
                    not isinstance(path, list) or not 1 <= len(path) <= 4
                    or any(not isinstance(part, (str, int)) or isinstance(part, bool) for part in path)
                ):
                    raise DAGValidationError("dag_node_output_path_invalid")
                yield ("node_output", node_id, path)
            else:
                yield ("ir_ref", value["ref"], None)
            return
        if not value:
            raise DAGValidationError("dag_empty_binding_object")
        for child in value.values():
            yield from _walk_bindings(child, depth=depth + 1, leaves=leaves)
        return
    if isinstance(value, list):
        if not value:
            raise DAGValidationError("dag_empty_binding_list")
        for child in value:
            yield from _walk_bindings(child, depth=depth + 1, leaves=leaves)
        return
    raise DAGValidationError("dag_binding_leaf_must_be_reference")


def _fingerprint(
    ir: TypedMathIRV2,
    nodes: list[dict[str, Any]],
    source_lengths: Mapping[str, int] | None = None,
) -> str:
    payload = {
        "schema_version": ir.schema_version,
        "ir": ir.to_dict(),
        "nodes": nodes,
        "source_lengths": dict(source_lengths or {}),
        "planner": "fahmyar-operation-dag/1.0",
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def plan_operation_dag(
    ir: TypedMathIRV2,
    node_specs: list[dict[str, Any]],
    source_lengths: Mapping[str, int] | None = None,
) -> DAGPlan:
    """Validate a bounded graph without executing any operation or persisting data."""
    if not isinstance(ir, TypedMathIRV2):
        raise DAGValidationError("typed_ir_v2_required")
    ir_validation = validate_typed_ir_v2(ir, source_lengths=source_lengths)
    if not ir_validation.valid:
        raise DAGValidationError("dag_typed_ir_validation_failed")
    if not isinstance(node_specs, list) or not 1 <= len(node_specs) <= MAX_DAG_NODES:
        raise DAGValidationError("dag_node_count_out_of_range")

    normalized: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}
    derived_dependencies: dict[str, set[str]] = {}
    edges: set[tuple[str, str, str]] = set()
    for spec in node_specs:
        if not isinstance(spec, dict) or set(spec) - {"id", "operation", "field_bindings", "constants", "depends_on"}:
            raise DAGValidationError("dag_node_shape_invalid")
        node_id = spec.get("id")
        operation = spec.get("operation")
        bindings = spec.get("field_bindings")
        constants = spec.get("constants", {})
        depends_on = spec.get("depends_on", [])
        if not isinstance(node_id, str) or not _NODE_ID.fullmatch(node_id):
            raise DAGValidationError("dag_node_id_invalid")
        if node_id in by_id:
            raise DAGValidationError("dag_node_id_duplicate")
        if not isinstance(operation, str) or not operation or len(operation) > 80:
            raise DAGValidationError("dag_operation_invalid")
        if not isinstance(bindings, dict) or not isinstance(constants, dict):
            raise DAGValidationError("dag_node_bindings_invalid")
        if not isinstance(depends_on, list) or any(
            not isinstance(item, str) or not _NODE_ID.fullmatch(item) for item in depends_on
        ):
            raise DAGValidationError("dag_dependencies_invalid")
        if len(depends_on) != len(set(depends_on)) or node_id in depends_on:
            raise DAGValidationError("dag_dependency_duplicate_or_self_reference")
        contract = get_operation_contract(operation)
        if contract is None:
            raise DAGValidationError("dag_operation_contract_missing")
        allowed_fields = set(contract["required"]) | set(contract["optional"])
        if set(bindings) & set(constants):
            raise DAGValidationError("dag_field_binding_constant_collision")
        if set(bindings) - allowed_fields or set(constants) - allowed_fields:
            raise DAGValidationError("dag_field_outside_operation_contract")
        missing = set(contract["required"]) - set(bindings) - set(constants)
        if missing:
            raise DAGValidationError("dag_required_fields_unbound")
        deps = set(depends_on)
        for binding in bindings.values():
            for kind, ref, _path in _walk_bindings(binding):
                if kind == "node_output":
                    if ref == node_id:
                        raise DAGValidationError("dag_node_self_output_reference")
                    deps.add(ref)
                    edges.add((ref, node_id, "verified_data"))
        for dep in deps:
            edges.add((dep, node_id, "dependency"))
        normalized_node = {
            "id": node_id,
            "operation": operation,
            "field_bindings": bindings,
            "constants": constants,
            "depends_on": sorted(deps),
        }
        by_id[node_id] = normalized_node
        derived_dependencies[node_id] = deps
        normalized.append(normalized_node)

    all_ids = set(by_id)
    for node_id, deps in derived_dependencies.items():
        if deps - all_ids:
            raise DAGValidationError("dag_dependency_unresolved")

    # Stable Kahn topological sort.
    remaining = {node_id: set(deps) for node_id, deps in derived_dependencies.items()}
    ordered: list[str] = []
    while remaining:
        ready = sorted(node_id for node_id, deps in remaining.items() if not deps)
        if not ready:
            raise DAGValidationError("dag_cycle_detected")
        for node_id in ready:
            ordered.append(node_id)
            remaining.pop(node_id)
        for deps in remaining.values():
            deps.difference_update(ready)

    # Static inputs are validated now; value-dependent inputs are revalidated
    # only after the referenced predecessor has independently passed.
    plan_nodes: list[dict[str, Any]] = []
    for node_id in ordered:
        node = by_id[node_id]
        uses_outputs = any(
            kind == "node_output"
            for value in node["field_bindings"].values()
            for kind, _ref, _path in _walk_bindings(value)
        )
        preflight = "DEFERRED_UNTIL_VERIFIED_DEPENDENCY" if uses_outputs else "PASS"
        if not uses_outputs:
            from .typed_ir_v2_operation_adapter import adapt_ir_v2_to_operation_input
            adapted = adapt_ir_v2_to_operation_input(
                ir, node["operation"], node["field_bindings"], node["constants"],
                source_lengths=source_lengths,
            )
            if adapted.status != "ADAPTED":
                raise DAGValidationError("dag_static_input_rejected:" + adapted.status.lower())
            preflight = "PASS"
        plan_nodes.append({
            "id": node_id,
            "operation": node["operation"],
            "depends_on": node["depends_on"],
            "input_fields": sorted(set(node["field_bindings"]) | set(node["constants"])),
            "input_value_preflight": preflight,
        })

    canonical_specs = [by_id[node_id] for node_id in sorted(by_id)]
    fingerprint = _fingerprint(ir, canonical_specs, source_lengths)
    return DAGPlan(
        status="PLANNED",
        fingerprint=fingerprint,
        order=tuple(ordered),
        nodes=tuple(plan_nodes),
        edges=tuple({"from": source, "to": target, "kind": kind} for source, target, kind in sorted(edges)),
    )


def execute_operation_dag(
    ir: TypedMathIRV2,
    node_specs: list[dict[str, Any]],
    fingerprint: str,
    *,
    confirmed: bool,
    request_id: str,
    cancellation_check: Callable[[], bool] | None = None,
    source_lengths: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """Run each node in isolation; only PASS-verified outputs may feed successors."""
    if confirmed is not True:
        raise DAGValidationError("dag_confirmation_required")
    plan = plan_operation_dag(ir, node_specs, source_lengths=source_lengths)
    if not isinstance(fingerprint, str) or not hmac.compare_digest(plan.fingerprint, fingerprint):
        raise DAGValidationError("dag_fingerprint_mismatch")
    cancel_event = CANCELLATIONS.register(request_id)
    start = time.monotonic()
    node_by_id = {}
    for original in node_specs:
        node = dict(original)
        dependencies = set(node.get("depends_on", []))
        for binding in node["field_bindings"].values():
            for kind, source_id, _path in _walk_bindings(binding):
                if kind == "node_output":
                    dependencies.add(source_id)
        node["depends_on"] = sorted(dependencies)
        node_by_id[node["id"]] = node
    outputs: dict[str, dict[str, Any]] = {}
    trace: list[dict[str, Any]] = []
    try:
        for node_id in plan.order:
            elapsed = time.monotonic() - start
            if elapsed >= MAX_TOTAL_EXECUTION_SECONDS:
                return {
                    "status": "timed_out",
                    "request_id": request_id,
                    "plan_fingerprint": plan.fingerprint,
                    "trace": trace,
                    "execution_performed": bool(trace),
                    "persistence": "disabled",
                    "reason": "dag_total_wall_budget_exceeded",
                }
            if cancel_event.is_set() or (cancellation_check is not None and cancellation_check()):
                return {
                    "status": "cancelled",
                    "request_id": request_id,
                    "plan_fingerprint": plan.fingerprint,
                    "trace": trace,
                    "execution_performed": bool(trace),
                    "persistence": "disabled",
                    "reason": "dag_cancellation_requested",
                }
            node = node_by_id[node_id]
            if any(dep not in outputs for dep in node["depends_on"]):
                return {
                    "status": "blocked",
                    "request_id": request_id,
                    "plan_fingerprint": plan.fingerprint,
                    "trace": trace,
                    "execution_performed": bool(trace),
                    "persistence": "disabled",
                    "reason": "dag_dependency_not_verified",
                }

            adapted = adapt_ir_v2_to_operation_input(
                ir,
                node["operation"],
                node["field_bindings"],
                node["constants"],
                node_outputs=outputs,
                source_lengths=source_lengths,
            )
            if adapted.status != "ADAPTED" or adapted.data is None:
                trace.append({
                    "id": node_id, "operation": node["operation"],
                    "status": "input_rejected", "adapter_errors": list(adapted.errors),
                })
                return {
                    "status": "aborted",
                    "request_id": request_id,
                    "plan_fingerprint": plan.fingerprint,
                    "trace": trace,
                    "execution_performed": bool(trace),
                    "persistence": "disabled",
                    "reason": "dag_runtime_input_rejected",
                }

            try:
                solver_output, verification, controls = execute_isolated_math_request({
                    "operation": node["operation"], "data": adapted.data
                })
            except MathIsolationBusy:
                trace.append({"id": node_id, "operation": node["operation"], "status": "worker_busy"})
                return {
                    "status": "aborted", "request_id": request_id,
                    "plan_fingerprint": plan.fingerprint, "trace": trace,
                    "execution_performed": bool(trace), "persistence": "disabled",
                    "reason": "math_worker_busy",
                }
            except MathIsolationTimeout:
                trace.append({"id": node_id, "operation": node["operation"], "status": "worker_timeout"})
                return {
                    "status": "aborted", "request_id": request_id,
                    "plan_fingerprint": plan.fingerprint, "trace": trace,
                    "execution_performed": bool(trace), "persistence": "disabled",
                    "reason": "math_worker_timeout",
                }
            except (MathIsolationError, MathIsolationInputError):
                trace.append({"id": node_id, "operation": node["operation"], "status": "worker_failed"})
                return {
                    "status": "aborted", "request_id": request_id,
                    "plan_fingerprint": plan.fingerprint, "trace": trace,
                    "execution_performed": bool(trace), "persistence": "disabled",
                    "reason": "math_worker_failed",
                }

            decision = assess_math_result(solver_output, verification)
            verdict = verification_payload(verification)
            if not decision.answer_allowed:
                trace.append({
                    "id": node_id,
                    "operation": node["operation"],
                    "status": "verification_" + decision.verification_status,
                    "verifier_id": verdict.get("verifier_id"),
                    "verifier_reasons": verdict.get("reasons", []),
                    "execution_controls": public_execution_controls(controls),
                })
                return {
                    "status": "verification_blocked",
                    "request_id": request_id,
                    "plan_fingerprint": plan.fingerprint,
                    "trace": trace,
                    "execution_performed": True,
                    "persistence": "disabled",
                    "reason": "dag_predecessor_not_independently_verified",
                    "final_answer": None,
                }

            result = solver_output.get("result")
            outputs[node_id] = {
                "verification_status": "PASS",
                "result": result,
            }
            trace.append({
                "id": node_id,
                "operation": node["operation"],
                "status": "verified",
                "verifier_id": verdict.get("verifier_id"),
                "verification_checks": verdict.get("checks", []),
                "verification_evidence": verdict.get("evidence"),
                "result": result,
                "execution_controls": public_execution_controls(controls),
                "unit_context": adapted.unit_context or {},
            })

        final_id = plan.order[-1]
        return {
            "status": "completed",
            "request_id": request_id,
            "plan_fingerprint": plan.fingerprint,
            "execution_order": list(plan.order),
            "trace": trace,
            "final_node_id": final_id,
            "final_answer": outputs[final_id]["result"],
            "execution_performed": True,
            "persistence": "disabled",
            "provider": "none",
        }
    finally:
        CANCELLATIONS.release(request_id)
