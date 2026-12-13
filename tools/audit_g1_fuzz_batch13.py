#!/usr/bin/env python3
"""Deterministic bounded fuzz smoke for the safe expression parser and 126-operation dispatcher.

This is not a CPU/memory stress test or a formal security audit. It checks that
random bounded malformed inputs abstain safely, do not raise uncaught exceptions,
and are not reflected in returned error payloads.
"""
from __future__ import annotations

import hashlib
import json
import random
import string
import time
from collections import Counter
from pathlib import Path

from fahmyar_core.advanced_math import AdvancedMathError, parse_expr_safe
from fahmyar_core.math_workbench import solve_math_request, supported_math_operations

SEED = 20261211
PARSER_CASES = 10_000
CASES_PER_OPERATION = 100
CHARS = string.ascii_letters + string.digits + "+-*/%^(),. _=[]{};:\\\n" + "سلام۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩😀"
ALLOWED_STATUSES = {"solved", "invalid_input", "unsupported_scope", "unverified", "error"}


def _canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")


def run_audit() -> dict:
    rng = random.Random(SEED)
    parser_counts: Counter[str] = Counter()
    parser_input_hash = hashlib.sha256()
    parser_output_hash = hashlib.sha256()
    unexpected_parser: list[str] = []
    started = time.perf_counter()

    for _ in range(PARSER_CASES):
        source = "".join(rng.choice(CHARS) for _ in range(rng.randint(0, 520)))
        parser_input_hash.update(hashlib.sha256(source.encode("utf-8")).digest())
        try:
            parsed = parse_expr_safe(source)
            parser_counts["accepted"] += 1
            parser_output_hash.update(hashlib.sha256(str(parsed).encode("utf-8")).digest())
        except AdvancedMathError as exc:
            parser_counts["bounded_reject"] += 1
            parser_output_hash.update(hashlib.sha256(type(exc).__name__.encode()).digest())
        except Exception as exc:  # uncaught parser exception is a failure
            parser_counts["unexpected_exception"] += 1
            unexpected_parser.append(type(exc).__name__)
            parser_output_hash.update(hashlib.sha256(type(exc).__name__.encode()).digest())

    parser_seconds = round(time.perf_counter() - started, 4)
    operations = supported_math_operations()
    operation_counts: Counter[str] = Counter()
    request_hash = hashlib.sha256()
    response_hash = hashlib.sha256()
    crashes: list[str] = []
    possible_reflections = 0
    started = time.perf_counter()

    for operation in operations:
        for _ in range(CASES_PER_OPERATION):
            data: dict[str, object] = {}
            for _ in range(rng.randint(0, 5)):
                key = "".join(rng.choice(string.ascii_lowercase + "_") for _ in range(rng.randint(1, 12)))
                kind = rng.randrange(5)
                if kind == 0:
                    value: object = None
                elif kind == 1:
                    value = rng.randint(-10**6, 10**6)
                elif kind == 2:
                    value = "".join(rng.choice(CHARS) for _ in range(rng.randint(0, 80)))
                elif kind == 3:
                    value = [rng.randint(-100, 100) for _ in range(rng.randint(0, 8))]
                else:
                    value = {"x": rng.randint(-9, 9)}
                data[key] = value
            request = {"operation": operation["operation"], "data": data}
            request_hash.update(hashlib.sha256(_canonical(request)).digest())
            try:
                output = solve_math_request(request)
                if not isinstance(output, dict) or output.get("status") not in ALLOWED_STATUSES:
                    crashes.append(operation["operation"])
                    operation_counts["invalid_output_shape"] += 1
                    response_hash.update(hashlib.sha256(b"invalid_output_shape").digest())
                    continue
                operation_counts[str(output.get("status"))] += 1
                response_hash.update(hashlib.sha256(_canonical(output)).digest())
                for value in data.values():
                    if isinstance(value, str) and len(value) > 20 and value in _canonical(output).decode("utf-8", "ignore"):
                        possible_reflections += 1
                        break
            except Exception as exc:
                crashes.append(operation["operation"] + ":" + type(exc).__name__)
                operation_counts["uncaught_exception"] += 1
                response_hash.update(hashlib.sha256(type(exc).__name__.encode()).digest())

    operation_seconds = round(time.perf_counter() - started, 4)
    total_cases = PARSER_CASES + len(operations) * CASES_PER_OPERATION
    passed = not unexpected_parser and not crashes and possible_reflections == 0
    return {
        "audit_id": "FAHMYAR-G1-BOUNDED-FUZZ-BATCH13",
        "seed": SEED,
        "parser": {
            "cases": PARSER_CASES,
            "counts": dict(parser_counts),
            "unexpected_exceptions": len(unexpected_parser),
            "input_fingerprint_sha256": parser_input_hash.hexdigest(),
            "output_fingerprint_sha256": parser_output_hash.hexdigest(),
            "elapsed_seconds": parser_seconds,
        },
        "operation_dispatch": {
            "operation_count": len(operations),
            "cases_per_operation": CASES_PER_OPERATION,
            "cases": len(operations) * CASES_PER_OPERATION,
            "statuses": dict(operation_counts),
            "uncaught_exceptions_or_bad_outputs": len(crashes),
            "possible_input_reflections": possible_reflections,
            "request_fingerprint_sha256": request_hash.hexdigest(),
            "response_fingerprint_sha256": response_hash.hexdigest(),
            "elapsed_seconds": operation_seconds,
        },
        "total_cases": total_cases,
        "status": "PASS_WITHIN_BOUNDED_FUZZ_SCOPE" if passed else "FAIL",
        "limitations": [
            "Fixed-seed synthetic malformed-input smoke only; not blind or independently custodied.",
            "Does not test expensive valid symbolic inputs, CPU/memory exhaustion, process isolation, concurrency, or network-host behavior.",
            "Accepted parser strings are counted but are not treated as proof of mathematical correctness.",
        ],
    }


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    output_path = root / "reports" / "G1_BOUNDED_FUZZ_BATCH13.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report = run_audit()
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"audit_id": report["audit_id"], "total_cases": report["total_cases"],
                      "parser": report["parser"]["counts"],
                      "operation_statuses": report["operation_dispatch"]["statuses"],
                      "uncaught": report["operation_dispatch"]["uncaught_exceptions_or_bad_outputs"],
                      "possible_reflections": report["operation_dispatch"]["possible_input_reflections"],
                      "status": report["status"], "output": str(output_path.relative_to(root))},
                     ensure_ascii=False, indent=2))
    return 0 if report["status"].startswith("PASS") else 1


if __name__ == "__main__":
    raise SystemExit(main())
