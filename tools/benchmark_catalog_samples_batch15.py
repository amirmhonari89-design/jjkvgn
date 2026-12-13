#!/usr/bin/env python3
"""Measure one existing accepted synthetic sample for every registered operation.

This is a reproducible development-host sample benchmark, not a worst-case,
cloud, concurrency, or formal performance guarantee.
"""
from __future__ import annotations

import ast
import hashlib
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from fahmyar_core.math_workbench import solve_math_request, supported_math_operations
from fahmyar_core.verification import verify_math_result

ROOT = Path(__file__).resolve().parents[1]


def literal(node: ast.AST, env: dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in env:
            raise ValueError("unknown_literal_name")
        return env[node.id]
    if isinstance(node, ast.List):
        return [literal(item, env) for item in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(literal(item, env) for item in node.elts)
    if isinstance(node, ast.Dict):
        return {literal(k, env): literal(v, env) for k, v in zip(node.keys, node.values)}
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = literal(node.operand, env)
        return -value if isinstance(node.op, ast.USub) else +value
    return ast.literal_eval(node)


def collect_samples() -> dict[str, list[tuple[str, dict[str, Any]]]]:
    found: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for path in sorted((ROOT / "tests").glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, SyntaxError):
            continue
        env: dict[str, Any] = {}
        # Resolve simple top-level constants such as ODE_DATA before reading CASES.
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        try:
                            env[target.id] = literal(node.value, env)
                        except Exception:
                            pass
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                if any(isinstance(t, ast.Name) and t.id in {"SAMPLES", "CASES", "EDGE_CASES", "fixtures"} for t in node.targets):
                    try:
                        value = literal(node.value, env)
                    except Exception:
                        continue
                    items = value.items() if isinstance(value, dict) else value if isinstance(value, (list, tuple)) else ()
                    for item in items:
                        if isinstance(value, dict):
                            operation, data = item
                        elif isinstance(item, (list, tuple)) and len(item) >= 2:
                            operation, data = item[0], item[1]
                        else:
                            continue
                        if isinstance(operation, str) and isinstance(data, dict):
                            found[operation].append((path.name, data))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"result", "solve"} and len(node.args) >= 2:
                try:
                    operation = literal(node.args[0], env)
                    data = literal(node.args[1], env)
                except Exception:
                    continue
                if isinstance(operation, str) and isinstance(data, dict):
                    found[operation].append((path.name, data))
    return found


def main() -> int:
    catalog = {row["operation"] for row in supported_math_operations()}
    samples = collect_samples()
    missing_fixtures = sorted(catalog - set(samples))
    rows: list[dict[str, Any]] = []
    fingerprints = hashlib.sha256()

    for operation in sorted(catalog):
        chosen = None
        output = None
        solve_ms = None
        source = None
        for source_name, data in samples.get(operation, []):
            started = time.perf_counter_ns()
            candidate = solve_math_request({"operation": operation, "data": data})
            elapsed = (time.perf_counter_ns() - started) / 1_000_000
            if isinstance(candidate, dict) and candidate.get("status") == "solved":
                chosen, output, solve_ms, source = data, candidate, elapsed, source_name
                break
        if chosen is None or output is None:
            rows.append({"operation": operation, "status": "NO_SOLVED_FIXTURE", "fixture_candidates": len(samples.get(operation, []))})
            continue

        verify_started = time.perf_counter_ns()
        verdict = verify_math_result(operation, chosen, output)
        verify_ms = (time.perf_counter_ns() - verify_started) / 1_000_000
        request = {"operation": operation, "data": chosen}
        fingerprints.update(hashlib.sha256(json.dumps(request, ensure_ascii=False, sort_keys=True, default=str).encode()).digest())
        rows.append({
            "operation": operation,
            "fixture_source": source,
            "solver_status": output.get("status"),
            "verification_status": getattr(verdict, "status", "unknown"),
            "solve_ms": round(solve_ms, 6),
            "verify_ms": round(verify_ms, 6),
            "total_ms": round(solve_ms + verify_ms, 6),
        })

    solved = [row for row in rows if row.get("status") is None]
    totals = [row["total_ms"] for row in solved]
    solve_values = [row["solve_ms"] for row in solved]
    verify_values = [row["verify_ms"] for row in solved]
    try:
        import resource
        max_rss_kib = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except (ImportError, AttributeError, OSError):
        max_rss_kib = None

    report = {
        "audit_id": "FAHMYAR-CATALOG-SAMPLE-BENCH-BATCH15",
        "catalog_operation_count": len(catalog),
        "operations_with_solved_fixture": len(solved),
        "operations_without_solved_fixture": [row["operation"] for row in rows if row.get("status") == "NO_SOLVED_FIXTURE"],
        "missing_fixture_operations": missing_fixtures,
        "verification_status_counts": {
            status: sum(row.get("verification_status") == status for row in solved)
            for status in sorted({row.get("verification_status") for row in solved})
        },
        "latency_ms": {
            "solver_median": round(statistics.median(solve_values), 6) if solve_values else None,
            "solver_max": round(max(solve_values), 6) if solve_values else None,
            "verifier_median": round(statistics.median(verify_values), 6) if verify_values else None,
            "verifier_max": round(max(verify_values), 6) if verify_values else None,
            "end_to_end_median": round(statistics.median(totals), 6) if totals else None,
            "end_to_end_p95": round(sorted(totals)[min(len(totals)-1, int(0.95*(len(totals)-1)))], 6) if totals else None,
            "end_to_end_max": round(max(totals), 6) if totals else None,
        },
        "process_max_rss_kib": max_rss_kib,
        "fixture_request_fingerprint_sha256": fingerprints.hexdigest(),
        "cases": rows,
        "environment_scope": "development_host_single_process_curated_samples_only",
        "limitations": [
            "One accepted synthetic sample per operation; not worst-case valid inputs.",
            "No concurrency, network, cold-start, cloud quota, process isolation, or adversarial CPU/RAM exhaustion was tested.",
            "Process RSS is host-specific and is not a Render/Cloudflare resource measurement.",
        ],
    }
    out = ROOT / "reports" / "CATALOG_SAMPLE_BENCHMARK_BATCH15.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("catalog_operation_count", "operations_with_solved_fixture", "operations_without_solved_fixture", "verification_status_counts", "latency_ms", "process_max_rss_kib", "fixture_request_fingerprint_sha256")}, ensure_ascii=False, indent=2))
    print(f"REPORT={out.relative_to(ROOT)}")
    return 0 if len(solved) == len(catalog) else 1


if __name__ == "__main__":
    raise SystemExit(main())
