#!/usr/bin/env python3
"""Reproducible local microbenchmark; NOT a cloud/Workers benchmark."""
from __future__ import annotations

import argparse
import json
import statistics
import time
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fahmyar_core.engine import analyze
from fastapi.testclient import TestClient
from fahmyar_core.api import app


def pct(values: list[float], q: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))
    return ordered[index]


def summarize(samples_ms: list[float]) -> dict:
    return {
        "iterations": len(samples_ms),
        "median_ms": round(statistics.median(samples_ms), 6) if samples_ms else None,
        "p95_ms": round(pct(samples_ms, 0.95), 6) if samples_ms else None,
        "p99_ms": round(pct(samples_ms, 0.99), 6) if samples_ms else None,
        "max_ms": round(max(samples_ms), 6) if samples_ms else None,
    }


def direct_benchmark(iterations: int, equation: str, steps: list[dict]) -> dict:
    analyze(equation, steps)  # warm-up
    samples = []
    total_cpu_start = time.process_time_ns()
    total_wall_start = time.perf_counter_ns()
    for _ in range(iterations):
        cpu_start = time.process_time_ns()
        analyze(equation, steps)
        cpu_end = time.process_time_ns()
        samples.append((cpu_end - cpu_start) / 1_000_000)
    total_wall_ms = (time.perf_counter_ns() - total_wall_start) / 1_000_000
    total_cpu_ms = (time.process_time_ns() - total_cpu_start) / 1_000_000
    result = summarize(samples)
    result.update({
        "total_process_cpu_ms": round(total_cpu_ms, 6),
        "total_wall_ms": round(total_wall_ms, 6),
        "requests_per_wall_second": round(iterations / (total_wall_ms / 1000), 3) if total_wall_ms else None,
    })
    return result


def api_benchmark(iterations: int, payload: dict) -> dict:
    client = TestClient(app)
    warm = client.post("/api/analyze", json=payload)
    if warm.status_code != 200:
        raise RuntimeError(f"API warmup failed: HTTP {warm.status_code}")
    samples = []
    statuses = {}
    total_cpu_start = time.process_time_ns()
    total_wall_start = time.perf_counter_ns()
    for _ in range(iterations):
        cpu_start = time.process_time_ns()
        response = client.post("/api/analyze", json=payload)
        cpu_end = time.process_time_ns()
        statuses[str(response.status_code)] = statuses.get(str(response.status_code), 0) + 1
        if response.status_code != 200:
            raise RuntimeError(f"API iteration failed: HTTP {response.status_code}")
        samples.append((cpu_end - cpu_start) / 1_000_000)
    total_wall_ms = (time.perf_counter_ns() - total_wall_start) / 1_000_000
    total_cpu_ms = (time.process_time_ns() - total_cpu_start) / 1_000_000
    result = summarize(samples)
    result.update({
        "total_process_cpu_ms": round(total_cpu_ms, 6),
        "total_wall_ms": round(total_wall_ms, 6),
        "requests_per_wall_second": round(iterations / (total_wall_ms / 1000), 3) if total_wall_ms else None,
        "http_status_counts": statuses,
        "sample_output_status": warm.json().get("status"),
        "sample_answer": (warm.json().get("answer_candidate") or {}).get("value"),
    })
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=1000)
    parser.add_argument("--api-iterations", type=int, default=100)
    parser.add_argument("--out", type=Path, default=Path("reports/LOCAL_BENCHMARK_0.1.6-alpha.json"))
    args = parser.parse_args()
    if args.iterations < 1 or args.api_iterations < 1:
        parser.error("iteration counts must be positive")

    cases = {
        "typical": ("3(x-4)=21", [
            {"expression": "3x-12=21", "line_role": "equation"},
            {"expression": "3x=33", "line_role": "equation"},
            {"expression": "x=11", "line_role": "answer_statement"},
        ]),
        "fraction": ("(1/2)x+3=7", [
            {"expression": "(1/2)x=4", "line_role": "equation"},
            {"expression": "x=8", "line_role": "answer_statement"},
        ]),
    }
    results = {}
    for name, (equation, steps) in cases.items():
        results[name] = direct_benchmark(args.iterations, equation, steps)
    typical_payload = {
        "equation": cases["typical"][0],
        "steps": cases["typical"][1],
        "input_mode": "typed",
    }
    api = api_benchmark(args.api_iterations, typical_payload)

    report = {
        "report_id": "FAHMYAR-LOCAL-BENCH-0.1.6-001",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "package_version": "0.1.6-alpha",
        "environment_scope": "LOCAL_DEVELOPMENT_PROCESS_ONLY_NOT_CLOUD_NOT_WORKERS",
        "method": "process_time_ns per call plus perf_counter_ns total; warm-up excluded",
        "direct_engine": results,
        "fastapi_testclient": api,
        "limitations": [
            "TestClient runs in the local development process; it is not a deployed server benchmark.",
            "Process CPU measurements are not directly comparable to Cloudflare Workers CPU accounting.",
            "No network, cold-start, quota, concurrency, logging, or region behavior is measured.",
            "Do not use these measurements to claim compliance with a hosted 10 ms CPU limit.",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
