"""Build an evidence-aware acceptance matrix for all registered math operations.

The matrix separates handler/registry presence from semantic-field coverage and
mathematical verification. Verifier-route presence is not treated as proof of
independence or correctness; such claims stay UNKNOWN without reviewed evidence.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fahmyar_core.advanced_math import ADVANCED_OPERATIONS
from fahmyar_core.contracts import load_operation_contract_registry
from fahmyar_core.math_workbench import OPERATIONS
from fahmyar_core.semantic_contracts import semantic_contract_coverage
from fahmyar_core.verification_batch11 import SUPPORTED_OPERATIONS as BATCH11


def _literal_operation_names(node: ast.AST) -> set[str]:
    found: set[str] = set()
    for item in ast.walk(node):
        if not isinstance(item, ast.Compare) or not isinstance(item.left, ast.Name) or item.left.id != "operation":
            continue
        for comparator in item.comparators:
            try:
                value = ast.literal_eval(comparator)
            except Exception:
                value = None
            if isinstance(value, str):
                found.add(value)
            elif isinstance(comparator, (ast.Set, ast.List, ast.Tuple)):
                try:
                    found.update(x for x in ast.literal_eval(comparator) if isinstance(x, str))
                except Exception:
                    pass
    return found


def _assigned_supported_operations(node: ast.AST) -> set[str]:
    values: set[str] = set()
    for item in ast.walk(node):
        if not isinstance(item, ast.Assign):
            continue
        if not any(isinstance(target, ast.Name) and target.id == "supported" for target in item.targets):
            continue
        if isinstance(item.value, (ast.Set, ast.List, ast.Tuple)):
            try:
                values.update(x for x in ast.literal_eval(item.value) if isinstance(x, str))
            except Exception:
                pass
    return values


def verifier_route_groups() -> dict[str, list[str]]:
    source = (ROOT / "fahmyar_core" / "verification.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    result: dict[str, list[str]] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("_verify_batch"):
            names = _literal_operation_names(node) | _assigned_supported_operations(node)
            for name in names:
                result.setdefault(name, []).append(node.name)
    router = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "verify_math_result"
    )
    for name in _literal_operation_names(router):
        result.setdefault(name, []).append("verify_math_result:fallback")
    for name in BATCH11:
        result.setdefault(name, []).append("verification_batch11")
    return {name: sorted(set(groups)) for name, groups in result.items()}


def _test_references(operation_names: set[str]) -> dict[str, list[str]]:
    references: dict[str, list[str]] = {name: [] for name in operation_names}
    test_root = ROOT / "tests"
    for path in sorted(test_root.glob("test_*.py")):
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        for operation in operation_names:
            if operation in content:
                references[operation].append(path.relative_to(ROOT).as_posix())
    return references


def build_acceptance_matrix() -> dict[str, Any]:
    contracts = load_operation_contract_registry()["operations"]
    semantic = semantic_contract_coverage()
    semantic_ops = semantic["operations"]
    verifier_routes = verifier_route_groups()
    core_names = set(OPERATIONS)
    advanced_names = set(ADVANCED_OPERATIONS)
    registered = set(contracts)
    solver_names = core_names | advanced_names

    test_refs = _test_references(registered)
    rows: dict[str, dict[str, Any]] = {}
    for operation in sorted(registered | solver_names):
        contract = contracts.get(operation)
        semantic_item = semantic_ops.get(operation)
        if operation in core_names:
            domain, handler_callable = OPERATIONS[operation]
            phase = "B"
            handler, tier = getattr(handler_callable, "__name__", type(handler_callable).__name__), "core"
        elif operation in advanced_names:
            domain, phase, handler_callable = ADVANCED_OPERATIONS[operation]
            handler, tier = getattr(handler_callable, "__name__", type(handler_callable).__name__), "advanced"
        else:
            domain, phase, handler, tier = None, None, None, "unknown"

        handler_status = "PASS" if operation in solver_names and operation in registered else "FAIL"
        required_gaps = semantic_item["missing_required_fields"] if semantic_item else []
        optional_gaps = semantic_item.get("unvalidated_optional_fields", []) if semantic_item else []
        unexpected = semantic_item["unexpected_rule_fields"] if semantic_item else []
        if semantic_item and not required_gaps and not optional_gaps and not unexpected:
            semantic_status = "PASS"
        elif semantic_item and required_gaps:
            semantic_status = "FAIL"
        else:
            semantic_status = "UNKNOWN"

        route_groups = verifier_routes.get(operation, [])
        route_status = "PASS" if route_groups else "FAIL"
        # Only the exact stdlib/Fraction invariant batch is classified here as
        # implementation-independent. Other routes may reuse the same CAS or
        # are too broad to infer independence from static registry membership.
        if route_groups and route_groups == ["_verify_batch1"]:
            independence_status = "PASS"
            independence_evidence = "stdlib-exact-invariants; independent exact arithmetic for registered narrow scope"
        elif route_groups:
            independence_status = "UNKNOWN"
            independence_evidence = "route exists; static membership does not establish algorithmic independence"
        else:
            independence_status = "FAIL"
            independence_evidence = "no registered verifier route discovered"

        refs = test_refs.get(operation, [])
        test_status = "PASS" if refs else "UNKNOWN"
        final_status = (
            "PASS" if handler_status == "PASS"
            and semantic_status == "PASS"
            and route_status == "PASS"
            and independence_status == "PASS"
            and test_status == "PASS"
            else "FAIL" if handler_status == "FAIL" or route_status == "FAIL"
            else "UNKNOWN"
        )
        rows[operation] = {
            "operation": operation,
            "tier": tier,
            "domain": domain,
            "phase": phase,
            "handler": handler,
            "handler_status": handler_status,
            "required_fields": contract["required"] if contract else [],
            "optional_fields": contract["optional"] if contract else [],
            "semantic_status": semantic_status,
            "missing_required_semantic_fields": required_gaps,
            "unvalidated_optional_fields": optional_gaps,
            "unexpected_semantic_rule_fields": unexpected,
            "verifier_route_groups": route_groups,
            "verifier_route_status": route_status,
            "verifier_independence_status": independence_status,
            "verifier_independence_evidence": independence_evidence,
            "test_reference_status": test_status,
            "test_references": refs,
            "acceptance_status": final_status,
        }

    counts = {
        status: sum(row["acceptance_status"] == status for row in rows.values())
        for status in ("PASS", "FAIL", "UNKNOWN")
    }
    semantic_counts = {
        status: sum(row["semantic_status"] == status for row in rows.values())
        for status in ("PASS", "FAIL", "UNKNOWN")
    }
    verifier_counts = {
        "route_present": sum(row["verifier_route_status"] == "PASS" for row in rows.values()),
        "independently_classified": sum(row["verifier_independence_status"] == "PASS" for row in rows.values()),
        "unknown_independence": sum(row["verifier_independence_status"] == "UNKNOWN" for row in rows.values()),
        "no_route": sum(row["verifier_route_status"] == "FAIL" for row in rows.values()),
    }
    consistency = {
        "registry_operation_count": len(registered),
        "core_operation_count": len(core_names),
        "advanced_operation_count": len(advanced_names),
        "solver_operation_count": len(solver_names),
        "missing_solver_handlers": sorted(registered - solver_names),
        "extra_solver_handlers": sorted(solver_names - registered),
        "missing_contracts": sorted(solver_names - registered),
        "unexpected_contracts": sorted(registered - solver_names),
    }
    consistency["status"] = (
        "PASS" if len(registered) == 126 and len(core_names) == 52
        and len(advanced_names) == 74 and not consistency["missing_solver_handlers"]
        and not consistency["extra_solver_handlers"] else "FAIL"
    )
    return {
        "schema": "fahmyar.operation_acceptance_matrix",
        "version": "1.0.0",
        "generated_from_live_source": True,
        "summary": {
            "acceptance_status_counts": counts,
            "semantic_status_counts": semantic_counts,
            "verifier_status_counts": verifier_counts,
            "optional_field_gaps_count": sum(bool(row["unvalidated_optional_fields"]) for row in rows.values()),
            "operations_with_test_references": sum(row["test_reference_status"] == "PASS" for row in rows.values()),
        },
        "consistency": consistency,
        "status_definitions": {
            "PASS": "Only for the specific evidence-backed gate shown; never an assertion of universal correctness.",
            "FAIL": "A required structural gate is demonstrably missing or inconsistent.",
            "UNKNOWN": "Evidence is incomplete; absence of evidence is not promoted to PASS.",
        },
        "non_claims": [
            "test file references do not prove complete boundary or property coverage",
            "verifier route presence does not prove that the verifier returns PASS for all inputs",
            "verifier implementation independence is UNKNOWN unless separately evidenced",
            "handler registration does not prove every branch, optional field, precondition or postcondition is correct",
            "the matrix is static traceability; blind external evaluation and production runtime tests remain separate",
        ],
        "operations": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="validate consistency and print summary without writing")
    parser.add_argument("--output", default="reports/OPERATION_ACCEPTANCE_MATRIX_v1.0.json")
    args = parser.parse_args()
    report = build_acceptance_matrix()
    summary = report["summary"]
    consistency = report["consistency"]
    print("OPERATION_ACCEPTANCE_MATRIX")
    print(f"OPERATIONS={consistency['registry_operation_count']};CORE={consistency['core_operation_count']};ADVANCED={consistency['advanced_operation_count']}")
    print(f"ACCEPTANCE_PASS={summary['acceptance_status_counts']['PASS']};FAIL={summary['acceptance_status_counts']['FAIL']};UNKNOWN={summary['acceptance_status_counts']['UNKNOWN']}")
    print(f"SEMANTIC_PASS={summary['semantic_status_counts']['PASS']};FAIL={summary['semantic_status_counts']['FAIL']};UNKNOWN={summary['semantic_status_counts']['UNKNOWN']}")
    print(f"VERIFIER_ROUTE_PRESENT={summary['verifier_status_counts']['route_present']};INDEPENDENCE_PASS={summary['verifier_status_counts']['independently_classified']};UNKNOWN={summary['verifier_status_counts']['unknown_independence']};NO_ROUTE={summary['verifier_status_counts']['no_route']}")
    print(f"OPTIONAL_FIELD_GAP_OPERATIONS={summary['optional_field_gaps_count']}")
    print(f"CONSISTENCY={consistency['status']}")
    if consistency["status"] != "PASS":
        return 1
    if not args.check:
        destination = ROOT / args.output
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"REPORT_WRITTEN={destination.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
