#!/usr/bin/env python3
"""Contract-aware structural audit for Fahmyar's no-execution planner preview.

It checks the exact finite operation registry, required/optional field-name
contracts, fail-closed behavior, redaction, determinism, and parser rejection.
It does NOT validate value types/ranges/semantics or execute solvers/verifiers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fahmyar_core.contracts import load_operation_contract_registry
from fahmyar_core.math_workbench import supported_math_operations
from fahmyar_core.planner import plan_math_request


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def sample_data(required: list[str]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for field in required:
        if field in {"expression", "integrand", "left", "right", "polynomial", "formula", "rhs"}:
            data[field] = "x + 1"
        elif field == "equation":
            data[field] = "x = 1"
        elif field == "inequality":
            data[field] = "x > 1"
        elif field in {"expressions", "components"}:
            data[field] = ["x + 1", "y - 2"]
        elif field == "equations":
            data[field] = ["x = 1"]
        elif field in {"variable", "dependent_variable", "independent_variable", "method", "alternative", "distribution", "mode"}:
            data[field] = "x"
        elif field in {"variables", "symbols", "components_names"}:
            data[field] = ["x"]
        elif field in {"matrix", "A"}:
            data[field] = [[1, 0], [0, 1]]
        elif field in {"vector", "b", "values", "data", "remainders", "moduli", "nodes", "edges", "points", "samples"}:
            data[field] = [1, 2]
        elif field in {"interval", "bounds", "range", "domain"}:
            data[field] = [0, 1]
        elif field in {"n", "k", "order", "degree", "count", "samples", "seed", "trials", "successes", "size", "max_depth", "precision"}:
            data[field] = 2
        elif field in {"lower", "upper", "start", "end", "x0", "x1", "a", "b0", "tolerance", "confidence", "rate", "mean", "sigma", "probability", "p", "q"}:
            data[field] = 1
        else:
            data[field] = "sample"
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    operations = supported_math_operations()
    contracts_registry = load_operation_contract_registry()
    contracts = contracts_registry["operations"]
    cases: list[dict[str, Any]] = []
    failures: list[str] = []

    def record(name: str, passed: bool, output: Any, **extra: Any) -> None:
        cases.append({"case": name, "passed": bool(passed), "output_sha256": sha(output), **extra})
        if not passed:
            failures.append(name)

    registry_equal = len(operations) == 126 and set(contracts) == {item["operation"] for item in operations}
    record("contract_registry:matches_126_operation_registry", registry_equal, {"count": len(contracts)})

    for metadata in operations:
        operation = metadata["operation"]
        contract = contracts[operation]
        missing_result = plan_math_request({"operation": operation, "data": {}})
        missing_ok = (
            missing_result.get("status") == "invalid_input"
            and missing_result.get("code") == "operation_input_contract_mismatch"
            and missing_result.get("input_contract", {}).get("status") == "FAIL"
            and missing_result.get("input_contract", {}).get("missing_required_fields") == contract["required"]
            and missing_result.get("execution_performed") is False
        )
        record(f"missing_required:{operation}", missing_ok, missing_result)

        complete_data = sample_data(contract["required"])
        accepted = plan_math_request({"operation": operation, "data": complete_data})
        accept_ok = (
            accepted.get("status") == "planned"
            and accepted.get("ir", {}).get("operation") == operation
            and accepted.get("ir", {}).get("phase") == metadata["phase"]
            and accepted.get("input_contract", {}).get("status") == "FIELD_SET_PASS"
            and accepted.get("input_contract", {}).get("value_type_validation") == "NOT_RUN"
            and accepted.get("input_contract", {}).get("semantic_validation") == "NOT_RUN"
            and accepted.get("solver_plan", {}).get("execution_status") == "NOT_RUN"
            and accepted.get("verification_plan", {}).get("status") == "NOT_RUN"
            and accepted.get("execution_performed") is False
            and accepted.get("persistence") == "disabled"
        )
        record(f"field_set_only_acceptance:{operation}", accept_ok, accepted)

    sentinel = "SENSITIVE_VALUE_SENTINEL_9f3b1"
    request = {"operation": "calculus.derivative", "data": {"expression": "x^2 + 1", "variable": "x", "order": 1}}
    first = plan_math_request(request)
    second = plan_math_request(request)
    record(
        "determinism:identical_request",
        canonical(first) == canonical(second),
        second,
    )

    hostile_fields = {"expression": "x^2", "variable": "x", "unexpected_private_field": sentinel}
    redaction = plan_math_request({"operation": "calculus.derivative", "data": hostile_fields})
    rendered = canonical(redaction).decode("utf-8")
    redaction_ok = sentinel not in rendered and "unexpected_private_field" not in rendered
    record("redaction:unknown_key_and_value", redaction_ok, redaction)

    hostile_inputs = [
        "__import__('os').system('id')",
        "open('/etc/passwd')",
        "sin.__globals__",
        "sqrt(x).__class__",
        "lambda x: x",
        "x.__reduce__",
    ]
    for index, hostile in enumerate(hostile_inputs):
        result = plan_math_request({"operation": "symbolic.simplify", "data": {"expression": hostile}})
        ok = result.get("status") == "invalid_input" and hostile not in canonical(result).decode("utf-8")
        record(
            f"parser_rejection:{index + 1}", ok, result,
            input_sha256=hashlib.sha256(hostile.encode("utf-8")).hexdigest(),
        )

    oversized = {"operation": "arithmetic.evaluate", "data": {f"field_{n}": n for n in range(65)}}
    size_result = plan_math_request(oversized)
    record(
        "budget:too_many_fields",
        size_result.get("status") == "invalid_input" and size_result.get("code") == "input_shape_budget_exceeded",
        size_result,
    )

    report = {
        "audit_id": "FAHMYAR-PLANNER-CONTRACT-AUDIT-0.8.0-alpha",
        "planner_version": "0.2.0",
        "math_ir_preview_version": "1.1",
        "operation_contract_schema_version": contracts_registry["version"],
        "method": "same-process exact-registry comparison, 126 fail-closed missing-field cases, 126 field-set-only acceptance cases, redaction, determinism, parser-hostile, and budget tests",
        "operation_count": len(operations),
        "check_count": len(cases),
        "pass_count": sum(1 for row in cases if row["passed"]),
        "failure_count": len(failures),
        "cases": cases,
        "failures": failures,
        "status": "PASS" if not failures else "FAIL",
        "scope_qualifier": "structural field-name contract preview only; not value/schema semantic validation, solver correctness, verifier correctness, third-party review, or production deployment",
        "explicit_not_run": [
            "json_value_type_validation",
            "value_range_and_semantic_validation",
            "solver_execution",
            "independent_verifier_execution",
            "independent_external_review",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("operation_count", "check_count", "pass_count", "failure_count", "status")}, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
