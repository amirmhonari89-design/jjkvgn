"""Parent-side supervisor for bounded one-shot math workers."""
from __future__ import annotations

import json
import multiprocessing
import os
from pathlib import Path
import sys
from threading import BoundedSemaphore
import time
from typing import Any

MAX_WORKER_INPUT_BYTES = 32 * 1024
MAX_WORKER_OUTPUT_BYTES = 1024 * 1024
WORKER_TIMEOUT_SECONDS = 12.0
MAX_CONCURRENT_WORKERS = 2
_WORKER_SLOTS = BoundedSemaphore(MAX_CONCURRENT_WORKERS)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent



def configured_global_admission():
    """Select an explicitly configured atomic backend; never silently downgrade."""
    dsn = os.environ.get("FAHMYAR_GLOBAL_STATE_DSN", "").strip()
    path = os.environ.get("FAHMYAR_GLOBAL_STATE_DB", "").strip()
    if dsn and path:
        raise MathIsolationError("global_admission_configuration_ambiguous")
    if not dsn and not path:
        return None, MAX_CONCURRENT_WORKERS, "per_process_semaphore_only"
    try:
        limit = int(os.environ.get("FAHMYAR_GLOBAL_WORKER_LIMIT", str(MAX_CONCURRENT_WORKERS)))
    except (TypeError, ValueError) as exc:
        raise MathIsolationError("global_admission_configuration_invalid") from exc
    if not 1 <= limit <= 128:
        raise MathIsolationError("global_admission_configuration_invalid")
    try:
        if dsn:
            from .postgres_atomic_state import PostgreSQLAtomicStateStore
            return PostgreSQLAtomicStateStore(dsn), limit, "shared_postgresql"
        from .atomic_state import SQLiteAtomicStateStore
        return SQLiteAtomicStateStore(path), limit, "shared_host_sqlite"
    except Exception as exc:
        raise MathIsolationError("global_admission_store_unavailable") from exc


class MathIsolationError(RuntimeError):
    """A generic fail-closed worker error safe for API translation."""


class MathIsolationBusy(MathIsolationError):
    pass


class MathIsolationTimeout(MathIsolationError):
    pass


class MathIsolationInputError(MathIsolationError):
    pass


def _worker_process_entry(connection) -> None:
    """Spawn target. Clear inherited secrets before importing any project code."""
    import time
    worker_started = time.monotonic()
    try:
        # A spawned interpreter inherits the parent's environment. Remove it
        # before importing provider/API modules; only runtime essentials remain.
        runtime_environment_keys = (
            "PATH", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "TMPDIR",
            "LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH",
        )
        runtime_environment = {key: os.environ[key] for key in runtime_environment_keys if os.environ.get(key)}
        os.environ.clear()
        os.environ.update(runtime_environment)
        os.environ.update({
            "PYTHONIOENCODING": "utf-8",
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": "0",
        })
        os.chdir(str(_PROJECT_ROOT))
        from .math_worker import _apply_resource_limits, _resource_usage, _run, MAX_INPUT_BYTES, MAX_OUTPUT_BYTES
        profile = _apply_resource_limits()
        baseline_usage = _resource_usage()
        raw = connection.recv_bytes(MAX_INPUT_BYTES)
        payload = json.loads(raw.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("invalid_worker_request")
        result = _run(payload)
        final_usage = _resource_usage()
        profile["peak_rss_bytes"] = final_usage["peak_rss_bytes"]
        profile["cpu_used_seconds"] = max(0.0, final_usage["cpu_used_seconds"] - baseline_usage["cpu_used_seconds"])
        worker_finished = time.monotonic()
        profile["worker_started_monotonic"] = worker_started
        profile["worker_finished_monotonic"] = worker_finished
        profile["worker_duration_seconds"] = worker_finished - worker_started
        result["worker_controls"] = profile
        encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(encoded) > MAX_OUTPUT_BYTES:
            raise ValueError("worker_output_too_large")
        connection.send_bytes(encoded)
    except BaseException:
        # No raw exception, provider secret, or submitted value is emitted.
        pass
    finally:
        try:
            connection.close()
        except Exception:
            pass


def execute_isolated_math_request(
    payload: dict[str, Any],
    *,
    typed_ir_v2_fingerprint: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Run solver and verifier together in a resource-bounded child process.

    The optional IR-v2 digest is re-created and checked inside the worker before
    legacy handler dispatch. The semaphore is per application process. Excess
    work is rejected, not queued without bound.
    """
    if not isinstance(payload, dict):
        raise MathIsolationInputError("invalid_math_request")
    worker_payload = dict(payload)
    if typed_ir_v2_fingerprint is not None:
        if (not isinstance(typed_ir_v2_fingerprint, str) or len(typed_ir_v2_fingerprint) != 64
                or any(ch not in "0123456789abcdef" for ch in typed_ir_v2_fingerprint)):
            raise MathIsolationInputError("invalid_typed_ir_v2_fingerprint")
        worker_payload["typed_ir_v2_fingerprint"] = typed_ir_v2_fingerprint
    try:
        encoded = json.dumps(worker_payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, OverflowError) as exc:
        raise MathIsolationInputError("invalid_math_request") from exc
    if len(encoded) > MAX_WORKER_INPUT_BYTES:
        raise MathIsolationInputError("math_request_too_large")
    if not _WORKER_SLOTS.acquire(blocking=False):
        raise MathIsolationBusy("math_worker_capacity_reached")

    process = None
    parent_connection = None
    child_connection = None
    admission_store = None
    admission_lease = None
    admission_scope = "per_process_semaphore_only"
    try:
        admission_store, global_limit, admission_scope = configured_global_admission()
        if admission_store is not None:
            now = int(time.time())
            try:
                admission_lease = admission_store.acquire_worker_slot(
                    global_limit, now + int(WORKER_TIMEOUT_SECONDS) + 35, now
                )
            except Exception as exc:
                # Database/locking failures are translated to a safe closed
                # error instead of leaking backend details through the API.
                raise MathIsolationError("math_global_admission_unavailable") from exc
            if admission_lease is None:
                raise MathIsolationBusy("math_global_worker_capacity_reached")
        # Spawn is preferred in services. Interactive interpreters without a
        # re-importable __main__ path use fork on POSIX to remain executable.
        import __main__
        main_file = getattr(__main__, "__file__", None)
        interactive_main = not main_file or str(main_file).startswith("<") or not Path(main_file).is_file()
        start_method = "fork" if os.name != "nt" and interactive_main else "spawn"
        context = multiprocessing.get_context(start_method)
        parent_connection, child_connection = context.Pipe(duplex=True)
        process = context.Process(target=_worker_process_entry, args=(child_connection,), daemon=True)
        process.start()
        child_connection.close()
        child_connection = None
        parent_connection.send_bytes(encoded)

        if not parent_connection.poll(WORKER_TIMEOUT_SECONDS):
            process.terminate()
            process.join(timeout=1.0)
            if process.is_alive():
                process.kill()
                process.join(timeout=1.0)
            raise MathIsolationTimeout("math_worker_wall_timeout")

        try:
            raw = parent_connection.recv_bytes(MAX_WORKER_OUTPUT_BYTES)
        except (EOFError, OSError, ValueError) as exc:
            raise MathIsolationError("math_worker_failed_or_resource_limited") from exc
        process.join(timeout=1.0)
        if process.is_alive():
            process.terminate()
            process.join(timeout=1.0)
            if process.is_alive():
                process.kill()
                process.join(timeout=1.0)
        if process.exitcode != 0:
            raise MathIsolationError("math_worker_failed_or_resource_limited")
        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise MathIsolationError("math_worker_invalid_response") from exc
        if not isinstance(result, dict):
            raise MathIsolationError("math_worker_invalid_response")
        solver_output = result.get("solver_output")
        verification = result.get("verification")
        controls = result.get("worker_controls")
        if not isinstance(solver_output, dict) or not isinstance(verification, dict) or not isinstance(controls, dict):
            raise MathIsolationError("math_worker_response_shape_invalid")
        if controls.get("memory_enforced") is not True:
            raise MathIsolationError("math_worker_resource_limits_unavailable")
        if not isinstance(controls.get("peak_rss_bytes"), int) or controls["peak_rss_bytes"] <= 0:
            raise MathIsolationError("math_worker_memory_measurement_unavailable")
        if controls["peak_rss_bytes"] > 768 * 1024 * 1024:
            raise MathIsolationError("math_worker_memory_budget_exceeded")
        if not isinstance(controls.get("cpu_used_seconds"), (int, float)) or controls["cpu_used_seconds"] < 0:
            raise MathIsolationError("math_worker_cpu_measurement_unavailable")
        if verification.get("status") not in {"pass", "fail", "unknown", "not_run"}:
            raise MathIsolationError("math_worker_verification_status_invalid")
        if typed_ir_v2_fingerprint is not None:
            ir_gate = result.get("typed_ir_v2_execution")
            if (not isinstance(ir_gate, dict) or ir_gate.get("status") != "PASS"
                    or ir_gate.get("schema_version") != "2.0"
                    or ir_gate.get("binding") != "operation_data_to_ir_v2_digest"
                    or ir_gate.get("solver_adapter") != "legacy_structured_arguments"):
                raise MathIsolationError("math_worker_typed_ir_v2_gate_failed")
            controls["typed_ir_v2_worker_gate"] = "PASS"
        else:
            controls["typed_ir_v2_worker_gate"] = "NOT_REQUESTED"
        controls["global_admission_scope"] = admission_scope
        controls["cross_replica_global_limit_enforced"] = False
        return solver_output, verification, controls
    except MathIsolationError:
        raise
    except (OSError, EOFError, RuntimeError) as exc:
        if process is not None and process.is_alive():
            process.terminate()
            process.join(timeout=1.0)
            if process.is_alive():
                process.kill()
                process.join(timeout=1.0)
        raise MathIsolationError("math_worker_launch_failed") from exc
    finally:
        for connection in (parent_connection, child_connection):
            if connection is not None:
                try:
                    connection.close()
                except Exception:
                    pass
        if process is not None:
            try:
                process.close()
            except Exception:
                pass
        if admission_store is not None and admission_lease is not None:
            try:
                admission_store.release_worker_slot(admission_lease)
            except Exception:
                # The bounded lease expires if cleanup cannot reach the store.
                pass
        _WORKER_SLOTS.release()


def public_execution_controls(controls: dict[str, Any]) -> dict[str, Any]:
    """Return useful execution evidence without host uptime/monotonic timestamps."""
    memory_limit = controls.get("address_space_bytes", controls.get("process_memory_bytes"))
    return {
        "platform": controls.get("platform"),
        "cpu_limit_seconds": controls.get("cpu_seconds"),
        "memory_limit_bytes": memory_limit,
        "memory_enforced": controls.get("memory_enforced") is True,
        "wall_timeout_seconds": WORKER_TIMEOUT_SECONDS,
        "max_concurrent_workers_per_process": MAX_CONCURRENT_WORKERS,
        "overload_policy": "reject_without_queue",
        "peak_rss_bytes": controls.get("peak_rss_bytes"),
        "cpu_used_seconds": controls.get("cpu_used_seconds"),
        "worker_duration_seconds": controls.get("worker_duration_seconds"),
        "global_admission_scope": controls.get("global_admission_scope", "per_process_semaphore_only"),
        "cross_replica_global_limit_enforced": controls.get("cross_replica_global_limit_enforced") is True,
        "typed_ir_v2_worker_gate": controls.get("typed_ir_v2_worker_gate", "NOT_REQUESTED"),
    }
