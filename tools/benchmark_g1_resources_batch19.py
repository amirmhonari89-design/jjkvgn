"""Bounded synthetic workload benchmark for G1 Batch 19.

Runs only deterministic synthetic math requests through the same isolated
solve+verify path used by the API. It records resource measurements, never
user data or expressions in a public log outside this report.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import statistics
import threading
import time
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fahmyar_core.math_isolation import (
    MathIsolationBusy,
    execute_isolated_math_request,
)


REPORT = ROOT / "reports" / "g1_resource_benchmark_batch19.json"

CASES = [
    ("polynomial_irrational_roots", {"operation": "algebra.polynomial.solve", "data": {"equation": "x^2-2=0"}}),
    ("polynomial_repeated_root", {"operation": "algebra.polynomial.solve", "data": {"equation": "x^2=0"}}),
    ("polynomial_complex_roots", {"operation": "algebra.polynomial.solve", "data": {"equation": "x^2+2*x+5=0"}}),
    ("transcendental_derivative_order8", {"operation": "calculus.derivative", "data": {"expression": "exp(x)*sin(x)", "variable": "x", "order": 8}}),
    ("mixed_derivative_rational_coefficients", {"operation": "calculus.derivative", "data": {"expression": "sin(x)^2+x^7/3", "variable": "x", "order": 4}}),
    ("gaussian_antiderivative", {"operation": "calculus.integral", "data": {"expression": "exp(-x^2)", "variable": "x"}}),
    ("rational_polynomial_antiderivative", {"operation": "calculus.integral", "data": {"expression": "x^8/7-3*x^2+5", "variable": "x"}}),
    ("definite_polynomial_integral", {"operation": "calculus.integral", "data": {"expression": "x^4+2*x^2+1", "variable": "x", "lower": "-2", "upper": "3"}}),
    ("definite_rational_coefficient_integral", {"operation": "calculus.integral", "data": {"expression": "x^4+1/3*x^2", "variable": "x", "lower": "1/2", "upper": "5/2"}}),
    ("infinite_solution_set", {"operation": "school.solve_equation", "data": {"equation": "sin(x)=0", "variable": "x"}}),
    ("rational_domain_factor_subset", {"operation": "symbolic.cancel", "data": {"expression": "(x^2-4)/(x^2-3*x+2)"}}),
]


def run_case(name: str, payload: dict) -> dict:
    started = time.perf_counter()
    solver, verification, controls = execute_isolated_math_request(payload)
    elapsed = time.perf_counter() - started
    return {
        "case": name,
        "solver_status": solver.get("status"),
        "verification_status": verification.get("status"),
        "verifier_id": verification.get("verifier_id"),
        "parent_wall_seconds": round(elapsed, 6),
        "worker_duration_seconds": round(float(controls["worker_duration_seconds"]), 6),
        "worker_cpu_seconds": round(float(controls["cpu_used_seconds"]), 6),
        "worker_peak_rss_bytes": int(controls["peak_rss_bytes"]),
        "memory_enforced": bool(controls["memory_enforced"]),
        "worker_platform": controls.get("platform"),
        "worker_started_monotonic": controls["worker_started_monotonic"],
        "worker_finished_monotonic": controls["worker_finished_monotonic"],
    }


def run_concurrency() -> dict:
    barrier = threading.Barrier(2)
    jobs = [
        ("parallel_derivative", CASES[1][1]),
        ("parallel_integral", CASES[2][1]),
    ]

    def task(item):
        name, payload = item
        barrier.wait(timeout=5)
        try:
            return run_case(name, payload)
        except MathIsolationBusy:
            return {"case": name, "status": "busy"}

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(task, jobs))
    intervals = [x for x in results if "worker_duration_seconds" in x]
    overlapped = False
    if len(intervals) == 2:
        # Monotonic clocks are shared across processes on a single host.
        a, b = intervals
        overlapped = max(a["worker_started_monotonic"], b["worker_started_monotonic"]) < min(
            a["worker_finished_monotonic"], b["worker_finished_monotonic"]
        )
    return {
        "requested_workers": 2,
        "completed_workers": len(intervals),
        "results": results,
        "both_completed": len(intervals) == 2,
        "overlap_confirmed": overlapped,
        "note": "Overlap is established by comparing the monotonic start/end intervals measured inside the two worker processes.",
    }


def main() -> int:
    records = [run_case(name, payload) for name, payload in CASES]
    rss_values = [x["worker_peak_rss_bytes"] for x in records]
    wall_values = [x["parent_wall_seconds"] for x in records]
    report = {
        "schema": "fahmyar.g1.resource-benchmark.v2",
        "synthetic_only": True,
        "environment": {
            "python_platform": __import__("platform").platform(),
            "python_version": __import__("platform").python_version(),
        },
        "limits": {
            "cpu_seconds_per_worker": 8,
            "memory_bytes_per_worker": 768 * 1024 * 1024,
            "wall_timeout_seconds": 12,
            "max_concurrent_workers_per_app_process": 2,
            "overload_policy": "reject_without_queue",
        },
        "case_count": len(records),
        "all_solver_status_solved": all(x["solver_status"] == "solved" for x in records),
        "all_verification_status_pass": all(x["verification_status"] == "pass" for x in records),
        "all_memory_limits_reported": all(x["memory_enforced"] for x in records),
        "max_worker_peak_rss_bytes": max(rss_values),
        "median_worker_peak_rss_bytes": int(statistics.median(rss_values)),
        "max_parent_wall_seconds": max(wall_values),
        "median_parent_wall_seconds": statistics.median(wall_values),
        "concurrency": run_concurrency(),
        "cases": records,
        "limitations": [
            "Synthetic bounded workload only; not a proof of worst-case behavior for every valid mathematical expression.",
            "Measurements are for this Linux audit environment and must not be extrapolated to a cloud host or Windows.",
            "Windows Job Object enforcement requires native Windows runtime validation.",
            "The worker memory ceiling is per worker; two concurrent workers can reserve up to 1.5 GiB in addition to the API process and OS.",
        ],
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in (
        "case_count", "all_solver_status_solved", "all_verification_status_pass",
        "max_worker_peak_rss_bytes", "median_worker_peak_rss_bytes",
        "max_parent_wall_seconds", "concurrency", "limitations"
    )}, ensure_ascii=False, indent=2))
    print(f"REPORT={REPORT}")
    return 0 if report["all_solver_status_solved"] and report["all_verification_status_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
