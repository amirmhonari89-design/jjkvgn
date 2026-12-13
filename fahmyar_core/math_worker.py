"""One-shot, resource-bounded worker for structured math solving and verification.

This module is launched as ``python -m fahmyar_core.math_worker``. It accepts
one JSON request on stdin and emits one JSON response on stdout. It never logs
submitted expressions or raw exceptions.
"""
from __future__ import annotations

import json
import hmac
import os
import sys
from typing import Any

CPU_LIMIT_SECONDS = 8
MEMORY_LIMIT_BYTES = 768 * 1024 * 1024
MAX_INPUT_BYTES = 32 * 1024
MAX_OUTPUT_BYTES = 1024 * 1024


def _apply_posix_limits() -> dict[str, Any]:
    import resource

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_LIMIT_SECONDS, CPU_LIMIT_SECONDS + 1))
    if hasattr(resource, "RLIMIT_AS"):
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    if hasattr(resource, "RLIMIT_NOFILE"):
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    return {
        "platform": "posix",
        "cpu_seconds": CPU_LIMIT_SECONDS,
        "address_space_bytes": MEMORY_LIMIT_BYTES,
        "memory_enforced": hasattr(resource, "RLIMIT_AS"),
    }


def _apply_windows_job_limits(
    cpu_limit_seconds: int = CPU_LIMIT_SECONDS,
    memory_limit_bytes: int = MEMORY_LIMIT_BYTES,
) -> dict[str, Any]:
    """Apply CPU and memory limits using a Windows Job Object.

    Optional overrides exist only to support disposable native OS-limit
    probes. The production worker always calls this with the fixed defaults.
    """
    if not isinstance(cpu_limit_seconds, int) or not 1 <= cpu_limit_seconds <= CPU_LIMIT_SECONDS:
        raise ValueError("windows_job_cpu_limit_out_of_bounds")
    if not isinstance(memory_limit_bytes, int) or not 32 * 1024 * 1024 <= memory_limit_bytes <= MEMORY_LIMIT_BYTES:
        raise ValueError("windows_job_memory_limit_out_of_bounds")
    import ctypes
    from ctypes import wintypes

    class BasicLimitInformation(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class IoCounters(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class ExtendedLimitInformation(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimitInformation),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    kernel32.SetInformationJobObject.restype = wintypes.BOOL
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        raise OSError("job_object_create_failed")

    process = kernel32.OpenProcess(0x0100 | 0x0001 | 0x0400, False, os.getpid())
    if not process:
        kernel32.CloseHandle(job)
        raise OSError("worker_process_open_failed")

    info = ExtendedLimitInformation()
    info.BasicLimitInformation.PerProcessUserTimeLimit = cpu_limit_seconds * 10_000_000
    # PROCESS_TIME | JOB_MEMORY | KILL_ON_JOB_CLOSE
    info.BasicLimitInformation.LimitFlags = 0x00000002 | 0x00000100 | 0x00000200 | 0x00002000
    info.ProcessMemoryLimit = memory_limit_bytes
    info.JobMemoryLimit = memory_limit_bytes
    ok = kernel32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
    if not ok:
        kernel32.CloseHandle(process)
        kernel32.CloseHandle(job)
        raise OSError("job_object_limits_failed")
    ok = kernel32.AssignProcessToJobObject(job, process)
    kernel32.CloseHandle(process)
    if not ok:
        kernel32.CloseHandle(job)
        raise OSError("worker_job_assignment_failed")
    # Keep the job handle open for the worker's lifetime. The OS closes all
    # process handles on normal exit; closing it in atexit would trigger
    # KILL_ON_JOB_CLOSE while the worker is still finalizing its own exit.
    return {
        "platform": "windows_job_object",
        "cpu_seconds": cpu_limit_seconds,
        "process_memory_bytes": memory_limit_bytes,
        "memory_enforced": True,
    }


def _apply_resource_limits() -> dict[str, Any]:
    if os.name == "nt":
        return _apply_windows_job_limits()
    return _apply_posix_limits()


def _resource_usage() -> dict[str, Any]:
    import time
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]
        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        process = kernel32.GetCurrentProcess()
        if not psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb):
            raise OSError("worker_memory_measurement_failed")
        cpu_seconds = time.process_time()
        return {
            "peak_rss_bytes": int(counters.PeakWorkingSetSize),
            "committed_bytes": int(counters.PagefileUsage),
            "cpu_used_seconds": cpu_seconds,
        }

    import resource
    usage = resource.getrusage(resource.RUSAGE_SELF)
    peak = int(usage.ru_maxrss)
    if sys.platform.startswith("linux"):
        peak *= 1024
    return {"peak_rss_bytes": peak, "cpu_used_seconds": float(usage.ru_utime + usage.ru_stime)}


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    base_keys = {"operation", "data"}
    has_ir_v2_binding = "typed_ir_v2_fingerprint" in payload
    expected_keys = base_keys | ({"typed_ir_v2_fingerprint"} if has_ir_v2_binding else set())
    if set(payload) != expected_keys:
        raise ValueError("invalid_worker_request_shape")
    operation = payload.get("operation")
    data = payload.get("data")
    if not isinstance(operation, str) or not 1 <= len(operation) <= 80 or not isinstance(data, dict):
        raise ValueError("invalid_worker_request_fields")

    ir_v2_execution = None
    if has_ir_v2_binding:
        supplied_fingerprint = payload.get("typed_ir_v2_fingerprint")
        if (not isinstance(supplied_fingerprint, str) or len(supplied_fingerprint) != 64
                or any(ch not in "0123456789abcdef" for ch in supplied_fingerprint)):
            raise ValueError("invalid_typed_ir_v2_fingerprint")
        # Rebuild the IR inside the isolated worker. The digest binds the parent
        # preflight to this exact operation/data pair; no source-bearing IR is
        # sent through a second IPC copy or written to logs.
        from .ir_bridge_v2 import build_operation_ir_v2, typed_ir_v2_fingerprint
        rebuilt_ir = build_operation_ir_v2(operation, data).ir
        actual_fingerprint = typed_ir_v2_fingerprint(rebuilt_ir)
        if not hmac.compare_digest(actual_fingerprint, supplied_fingerprint):
            raise ValueError("typed_ir_v2_execution_binding_mismatch")
        ir_v2_execution = {
            "status": "PASS",
            "schema_version": rebuilt_ir.schema_version,
            "binding": "operation_data_to_ir_v2_digest",
            "solver_adapter": "legacy_structured_arguments",
        }

    from .math_workbench import solve_math_request
    from .verification import verify_math_result

    # Compatibility boundary: the IR-v2 gate must pass in this worker before
    # the current versioned handler registry receives its structured payload.
    solver_output = solve_math_request({"operation": operation, "data": data})
    verification = verify_math_result(operation, data, solver_output)
    result = {
        "solver_output": solver_output,
        "verification": verification.to_dict(),
    }
    if ir_v2_execution is not None:
        result["typed_ir_v2_execution"] = ir_v2_execution
    return result


def main() -> int:
    try:
        profile = _apply_resource_limits()
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            return 64
        payload = json.loads(raw.decode("utf-8"))
        if not isinstance(payload, dict):
            return 64
        result = _run(payload)
        profile.update(_resource_usage())
        result["worker_controls"] = profile
        encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(encoded) > MAX_OUTPUT_BYTES:
            return 65
        sys.stdout.buffer.write(encoded)
        sys.stdout.buffer.flush()
        return 0
    except BaseException:
        # No raw exception or request value is written to stderr/stdout.
        return 70


if __name__ == "__main__":
    raise SystemExit(main())
