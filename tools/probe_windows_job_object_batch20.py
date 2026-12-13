"""Native Windows Job Object resource-limit probes for FAHMYAR G1.

Run on native 64-bit Windows with the project test dependencies installed.
The probes use disposable child processes and smaller test-only limits; the
production worker defaults (8 CPU seconds / 768 MiB) are never changed.
"""
from __future__ import annotations

import json
import multiprocessing
import os
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "g1_windows_job_object_probe_batch20.json"


def _memory_probe_child(connection) -> None:
    from fahmyar_core.math_worker import _apply_windows_job_limits, _resource_usage
    try:
        baseline = int(_resource_usage()["committed_bytes"])
        test_limit = baseline + 32 * 1024 * 1024
        if test_limit > 768 * 1024 * 1024:
            connection.send_bytes(json.dumps({"status": "skip", "reason": "baseline_commit_too_high"}).encode())
            return
        profile = _apply_windows_job_limits(cpu_limit_seconds=8, memory_limit_bytes=test_limit)
        connection.send_bytes(json.dumps({
            "status": "armed",
            "baseline_committed_bytes": baseline,
            "test_memory_limit_bytes": test_limit,
            "profile": profile,
        }).encode())
        blocks = []
        blocked = False
        try:
            for _ in range(96):
                block = bytearray(4 * 1024 * 1024)
                for offset in range(0, len(block), 4096):
                    block[offset] = 1
                blocks.append(block)
        except MemoryError:
            blocked = True
        connection.send_bytes(json.dumps({
            "status": "pass" if blocked else "fail",
            "memory_limit_enforced": blocked,
            "allocated_chunks_before_stop": len(blocks),
            "test_memory_limit_bytes": test_limit,
        }).encode())
    except BaseException as exc:
        try:
            connection.send_bytes(json.dumps({"status": "error", "error_type": type(exc).__name__}).encode())
        except Exception:
            pass
    finally:
        connection.close()


def _cpu_probe_child(connection) -> None:
    from fahmyar_core.math_worker import _apply_windows_job_limits
    try:
        profile = _apply_windows_job_limits(cpu_limit_seconds=1, memory_limit_bytes=512 * 1024 * 1024)
        connection.send_bytes(json.dumps({"status": "armed", "profile": profile}).encode())
        value = 0
        while True:
            value = (value + 1) % 1_000_003
    except BaseException as exc:
        try:
            connection.send_bytes(json.dumps({"status": "error", "error_type": type(exc).__name__}).encode())
        except Exception:
            pass
        raise


def _receive(connection, timeout: float) -> dict | None:
    if not connection.poll(timeout):
        return None
    try:
        return json.loads(connection.recv_bytes(16 * 1024).decode("utf-8"))
    except Exception:
        return {"status": "invalid_probe_message"}


def main() -> int:
    report = {
        "schema": "fahmyar.g1.windows-job-object-probe.v1",
        "platform": os.name,
        "production_limits_unchanged": True,
        "memory_probe": {"status": "not_run"},
        "cpu_probe": {"status": "not_run"},
        "limitations": [
            "Run only on native Windows; POSIX compatibility layers are not equivalent.",
            "These are bounded test-only probes, not worst-case tests of all math operations.",
            "A successful native probe still requires host-level load testing for deployment.",
        ],
    }
    if os.name != "nt":
        report["reason"] = "native_windows_required"
    else:
        ctx = multiprocessing.get_context("spawn")

        parent, child = ctx.Pipe(duplex=False)
        memory_process = ctx.Process(target=_memory_probe_child, args=(child,), daemon=True)
        memory_process.start()
        child.close()
        armed = _receive(parent, 10)
        outcome = _receive(parent, 5) if armed and armed.get("status") == "armed" else None
        memory_process.join(timeout=1)
        parent_terminated_memory_probe = memory_process.is_alive()
        if parent_terminated_memory_probe:
            memory_process.terminate()
            memory_process.join(timeout=1)
        if armed and armed.get("status") == "skip":
            report["memory_probe"] = armed
        elif armed and armed.get("status") == "armed" and outcome and outcome.get("status") in {"pass", "fail"}:
            report["memory_probe"] = {**outcome, "armed_profile": armed}
        elif (
            armed and armed.get("status") == "armed"
            and not parent_terminated_memory_probe
            and memory_process.exitcode not in (None, 0)
        ):
            report["memory_probe"] = {
                "status": "pass",
                "memory_limit_enforced": True,
                "termination_after_limit_armed": True,
                "exitcode": memory_process.exitcode,
                "armed_profile": armed,
            }
        else:
            report["memory_probe"] = {
                "status": "fail",
                "parent_terminated_probe": parent_terminated_memory_probe,
                "armed_message": armed,
                "outcome": outcome,
                "exitcode": memory_process.exitcode,
            }
        parent.close()
        memory_process.close()

        parent, child = ctx.Pipe(duplex=False)
        cpu_process = ctx.Process(target=_cpu_probe_child, args=(child,), daemon=True)
        cpu_process.start()
        child.close()
        armed = _receive(parent, 10)
        if armed and armed.get("status") == "armed":
            # Job Object time limits are checked periodically in user-mode
            # CPU accounting. Allow slow/oversubscribed hosted runners enough
            # wall time to accrue the one-second test CPU budget.
            cpu_process.join(timeout=30)
            if cpu_process.is_alive():
                cpu_process.terminate()
                cpu_process.join(timeout=1)
                report["cpu_probe"] = {
                    "status": "fail",
                    "reason": "cpu_job_limit_not_triggered",
                    "wall_timeout_seconds": 30,
                    "armed_profile": armed,
                }
            else:
                report["cpu_probe"] = {
                    "status": "pass" if cpu_process.exitcode not in (None, 0) else "fail",
                    "exitcode": cpu_process.exitcode,
                    "armed_profile": armed,
                    "termination_observed": cpu_process.exitcode not in (None, 0),
                }
        else:
            cpu_process.join(timeout=1)
            if cpu_process.is_alive():
                cpu_process.terminate()
                cpu_process.join(timeout=1)
            report["cpu_probe"] = {"status": "fail", "armed_message": armed, "exitcode": cpu_process.exitcode}
        parent.close()
        cpu_process.close()

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"REPORT={REPORT}")
    ok = report["memory_probe"].get("status") == "pass" and report["cpu_probe"].get("status") == "pass"
    return 0 if ok else (2 if os.name != "nt" else 1)


if __name__ == "__main__":
    raise SystemExit(main())
