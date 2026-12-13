"""Exact operation-membership audit for the active solver/verifier registries."""
from __future__ import annotations

import ast
import json
from pathlib import Path

from fahmyar_core.advanced_math import ADVANCED_OPERATIONS
from fahmyar_core.math_workbench import OPERATIONS
from fahmyar_core.verification_batch11 import SUPPORTED_OPERATIONS as BATCH11

ROOT = Path(__file__).resolve().parents[1]
VERIFY_TREE = ast.parse((ROOT / "fahmyar_core" / "verification.py").read_text(encoding="utf-8"))


def _operation_literals(node: ast.AST) -> set[str]:
    found: set[str] = set()
    for item in ast.walk(node):
        if not isinstance(item, ast.Compare) or not isinstance(item.left, ast.Name) or item.left.id != "operation":
            continue
        for comparator in item.comparators:
            try:
                value = ast.literal_eval(comparator)
                if isinstance(value, str):
                    found.add(value)
            except Exception:
                pass
            if isinstance(comparator, (ast.Set, ast.List, ast.Tuple)):
                try:
                    found.update(value for value in ast.literal_eval(comparator) if isinstance(value, str))
                except Exception:
                    pass
    return found


def batch_membership() -> set[str]:
    covered: set[str] = set()
    for function in (node for node in VERIFY_TREE.body if isinstance(node, ast.FunctionDef) and node.name.startswith("_verify_batch")):
        covered.update(_operation_literals(function))
        for node in ast.walk(function):
            if isinstance(node, ast.Assign):
                if any(isinstance(target, ast.Name) and target.id == "supported" for target in node.targets) and isinstance(node.value, (ast.Set, ast.List, ast.Tuple)):
                    try:
                        covered.update(value for value in ast.literal_eval(node.value) if isinstance(value, str))
                    except Exception:
                        pass
    return covered


def legacy_fallback_membership() -> set[str]:
    function = next(node for node in VERIFY_TREE.body if isinstance(node, ast.FunctionDef) and node.name == "verify_math_result")
    # The router's explicit fallback branches appear after the batch calls.
    return _operation_literals(function)


def coverage_sets() -> tuple[set[str], set[str], set[str], set[str]]:
    batch_1_to_10 = batch_membership()
    fallback = legacy_fallback_membership()
    batch11 = set(BATCH11)
    return batch_1_to_10, fallback, batch11, batch_1_to_10 | fallback | batch11


def main() -> int:
    registry_path = ROOT / "reports" / "MATH_OPERATIONS_REGISTRY_v4.0.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry_ops = {record["operation"] for record in registry["records"]}
    solver_ops = set(OPERATIONS) | set(ADVANCED_OPERATIONS)
    batches_1_10, fallback, batch11, covered = coverage_sets()
    missing_solver = sorted(registry_ops - solver_ops)
    extra_solver = sorted(solver_ops - registry_ops)
    uncovered = sorted(registry_ops - covered)
    outside_registry = sorted(covered - registry_ops)
    print(f"REGISTRY_OPERATIONS={len(registry_ops)}")
    print(f"SOLVER_OPERATIONS={len(solver_ops)}")
    print(f"BATCH_1_TO_10_EXPLICIT={len(batches_1_10 & registry_ops)}")
    print(f"LEGACY_FALLBACK_EXPLICIT={len(fallback & registry_ops)}")
    print(f"BATCH_11_EXPLICIT={len(batch11 & registry_ops)}")
    print(f"TOTAL_COVERED={len(covered & registry_ops)}")
    print(f"UNCOVERED={len(uncovered)}")
    print(f"MISSING_SOLVER={missing_solver}")
    print(f"EXTRA_SOLVER={extra_solver}")
    print(f"OUTSIDE_REGISTRY_VERIFIER_REFERENCES={outside_registry}")
    print(f"UNCOVERED_OPERATIONS={uncovered}")
    if missing_solver or extra_solver or uncovered or outside_registry:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
