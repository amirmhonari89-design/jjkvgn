"""Native POSIX smoke test for CPU and address-space enforcement primitives.

Uses disposable child processes and deliberately small test-only budgets.
It does not run a FAHMYAR request and does not weaken production limits.
"""
from __future__ import annotations

import json
import multiprocessing
import os
from pathlib import Path
import signal
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "g1_os_resource_limits_batch19.json"


def _memory_limit_probe(send_connection) -> None:
    import resource
    pages = int(Path("/proc/self/statm").read_text().split()[0])
    current_virtual_bytes = pages * os.sysconf("SC_PAGE_SIZE")
    test_limit = current_virtual_bytes + 32 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (test_limit, test_limit))
    blocked = False
    try:
        _ = bytearray(256 * 1024 * 1024)
    except MemoryError:
        blocked = True
    send_connection.send_bytes(json.dumps({
        "memory_limit_enforced": blocked,
        "baseline_virtual_bytes": current_virtual_bytes,
        "test_address_space_limit_bytes": test_limit,
    }).encode("utf-8"))
    send_connection.close()


def _cpu_limit_probe() -> None:
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (1, 2))
    value = 0
    while True:
        value = (value + 1) % 1_000_003


def main() -> int:
    report = {
        "schema": "fahmyar.g1.os-resource-primitives.v1",
        "platform": sys.platform,
        "production_limits_unchanged": True,
        "memory_probe": {"status": "not_run"},
        "cpu_probe": {"status": "not_run"},
        "limitations": [
            "This checks the POSIX kernel primitives in disposable processes using lower test-only budgets.",
            "It does not prove worst-case resource use of every FAHMYAR operation.",
            "Windows Job Object enforcement requires a separate native Windows run.",
        ],
    }
    if os.name != "posix" or not Path("/proc/self/statm").exists():
        report["reason"] = "posix_proc_statm_unavailable"
    else:
        ctx = multiprocessing.get_context("spawn")
        parent, child = ctx.Pipe(duplex=False)
        memory_process = ctx.Process(target=_memory_limit_probe, args=(child,), daemon=True)
        memory_process.start()
        child.close()
        if parent.poll(5):
            memory_result = json.loads(parent.recv_bytes(4096).decode("utf-8"))
            memory_process.join(timeout=2)
            report["memory_probe"] = {
                "status": "pass" if memory_result.get("memory_limit_enforced") else "fail",
                **memory_result,
                "exitcode": memory_process.exitcode,
            }
        else:
            memory_process.terminate()
            memory_process.join(timeout=1)
            report["memory_probe"] = {"status": "fail", "reason": "memory_probe_timeout"}
        parent.close()
        memory_process.close()

        cpu_process = ctx.Process(target=_cpu_limit_probe, daemon=True)
        cpu_process.start()
        cpu_process.join(timeout=4)
        if cpu_process.is_alive():
            cpu_process.terminate()
            cpu_process.join(timeout=1)
            report["cpu_probe"] = {"status": "fail", "reason": "cpu_limit_not_triggered_in_time"}
        else:
            expected_exit = -int(signal.SIGXCPU)
            report["cpu_probe"] = {
                "status": "pass" if cpu_process.exitcode == expected_exit else "fail",
                "exitcode": cpu_process.exitcode,
                "expected_exitcode": expected_exit,
                "signal": "SIGXCPU",
            }
        cpu_process.close()

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"REPORT={REPORT}")
    return 0 if report["memory_probe"]["status"] == "pass" and report["cpu_probe"]["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
