"""Evidence matrix for each registered solver operation.

Static routing evidence is deliberately distinct from demonstrated mathematical proof.
Optional-field gaps and missing per-operation test categories remain visible.
"""
from __future__ import annotations
import argparse
import ast
import json
import inspect
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fahmyar_core.advanced_math import ADVANCED_OPERATIONS
from fahmyar_core.contracts import load_operation_contract_registry
from fahmyar_core.math_workbench import OPERATIONS, solve_math_request, supported_math_operations
from fahmyar_core.semantic_contracts import _RULES
from fahmyar_core.verification import verify_math_result

_TESTS_DIR = ROOT / "tests"
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))
from test_planner import _sample_data_for_contract

VERIFY_PATH = ROOT / "fahmyar_core" / "verification.py"
BATCH11_PATH = ROOT / "fahmyar_core" / "verification_batch11.py"


def _literal_operation_names(node: ast.AST) -> set[str]:
    names: set[str] = set()
    for item in ast.walk(node):
        if not isinstance(item, ast.Compare) or not isinstance(item.left, ast.Name):
            continue
        if item.left.id != "operation":
            continue
        for comparator in item.comparators:
            try:
                value = ast.literal_eval(comparator)
            except Exception:
                continue
            if isinstance(value, str):
                names.add(value)
            elif isinstance(value, (tuple, list, set)):
                names.update(part for part in value if isinstance(part, str))
    return names


def _verification_routes() -> dict[str, str]:
    tree = ast.parse(VERIFY_PATH.read_text(encoding="utf-8"))
    functions = {
        node.name: node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    routes: dict[str, str] = {}
    for name, node in functions.items():
        if name.startswith("_verify_batch"):
            for operation in _literal_operation_names(node):
                routes.setdefault(operation, name.removeprefix("_verify_"))
    try:
        batch11_tree = ast.parse(BATCH11_PATH.read_text(encoding="utf-8"))
        for node in batch11_tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if any(isinstance(target, ast.Name) and target.id == "SUPPORTED_OPERATIONS" for target in targets):
                    value = ast.literal_eval(node.value)
                    for operation in value:
                        routes.setdefault(operation, "batch11")
    except Exception:
        pass
    router = functions.get("verify_math_result")
    if router is not None:
        for operation in _literal_operation_names(router):
            routes.setdefault(operation, "router_fallback")
    return routes


def _cross_field_operation_names() -> set[str]:
    tree = ast.parse((ROOT / "fahmyar_core" / "semantic_contracts.py").read_text(encoding="utf-8"))
    function = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "validate_operation_semantics"
    )
    names: set[str] = set()
    for item in ast.walk(function):
        if isinstance(item, ast.Compare) and isinstance(item.left, ast.Name) and item.left.id == "operation":
            for value in item.comparators:
                try:
                    literal = ast.literal_eval(value)
                except Exception:
                    continue
                if isinstance(literal, str):
                    names.add(literal)
                elif isinstance(literal, (tuple, list, set)):
                    names.update(part for part in literal if isinstance(part, str))
    return names




def _operation_branch_field_usage() -> dict[str, set[str]]:
    """Collect data-field accesses occurring inside operation-specific branches."""
    tree = ast.parse((ROOT / "fahmyar_core" / "semantic_contracts.py").read_text(encoding="utf-8"))
    function = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "validate_operation_semantics"
    )

    def operation_literals(expression: ast.AST) -> set[str]:
        values: set[str] = set()
        for item in ast.walk(expression):
            if not isinstance(item, ast.Compare) or not isinstance(item.left, ast.Name):
                continue
            if item.left.id != "operation":
                continue
            for comparator in item.comparators:
                try:
                    value = ast.literal_eval(comparator)
                except Exception:
                    continue
                if isinstance(value, str):
                    values.add(value)
                elif isinstance(value, (tuple, list, set)):
                    values.update(part for part in value if isinstance(part, str))
        return values

    def data_fields(node: ast.AST) -> set[str]:
        found: set[str] = set()
        for item in ast.walk(node):
            if isinstance(item, ast.Subscript) and isinstance(item.value, ast.Name) and item.value.id == "data":
                try:
                    value = ast.literal_eval(item.slice)
                except Exception:
                    value = None
                if isinstance(value, str):
                    found.add(value)
            if isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute):
                if isinstance(item.func.value, ast.Name) and item.func.value.id == "data" and item.func.attr == "get" and item.args:
                    try:
                        value = ast.literal_eval(item.args[0])
                    except Exception:
                        value = None
                    if isinstance(value, str):
                        found.add(value)
            if isinstance(item, ast.Compare):
                expressions = [item.left, *item.comparators]
                if any(isinstance(expr, ast.Name) and expr.id == "data" for expr in expressions):
                    for expr in expressions:
                        try:
                            value = ast.literal_eval(expr)
                        except Exception:
                            value = None
                        if isinstance(value, str):
                            found.add(value)
        return found

    usage: dict[str, set[str]] = {}
    for item in ast.walk(function):
        if isinstance(item, ast.If):
            operations = operation_literals(item.test)
            if not operations:
                continue
            fields = data_fields(item)
            for operation in operations:
                usage.setdefault(operation, set()).update(fields)
    return usage


def _runtime_handler_map() -> dict[str, Any]:
    """Resolve each public operation to its actual registered Python callable."""
    handlers: dict[str, Any] = {}
    for operation, (_domain, handler) in OPERATIONS.items():
        handlers[operation] = handler
    for operation, (_domain, _phase, handler) in ADVANCED_OPERATIONS.items():
        if operation in handlers:
            raise RuntimeError("duplicate_runtime_handler_registration")
        handlers[operation] = handler
    return handlers


def _handler_source_evidence(handler: Any) -> dict[str, Any]:
    """Capture source traceability, not a claim that the handler was reviewed."""
    callable_name = getattr(handler, "__qualname__", getattr(handler, "__name__", type(handler).__name__))
    module_name = getattr(handler, "__module__", "unknown")
    code = getattr(handler, "__code__", None)
    source_file = None
    try:
        candidate = inspect.getsourcefile(handler)
        if candidate:
            source_file = str(Path(candidate).resolve().relative_to(ROOT))
    except (OSError, TypeError, ValueError):
        source_file = None
    return {
        "callable": callable_name,
        "module": module_name,
        "source_file": source_file,
        "source_line": getattr(code, "co_firstlineno", None),
        "implementation_kind": (
            "registered_lambda_adapter"
            if getattr(handler, "__name__", "") == "<lambda>"
            else "named_python_callable"
        ),
        "evidence_scope": "runtime_registry_and_source_location_only",
    }


def _test_literal_signals(operation_names: set[str]) -> dict[str, int]:
    counts = {name: 0 for name in operation_names}
    for path in sorted((ROOT / "tests").rglob("*.py")):
        try:
            source = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for name in operation_names:
            if re.search(r"['\"]" + re.escape(name) + r"['\"]", source):
                counts[name] += 1
    return counts


def _runtime_operation_evidence(operation: str, required_fields: list[str]) -> dict[str, Any]:
    """Run one bounded synthetic sample and record the actual verifier state.

    The sample is synthetic and sourced from the CI operation fixture. A PASS is
    evidence for this one case only, never a proof for all branches or inputs.
    """
    try:
        sample = _sample_data_for_contract(required_fields, operation)
        solved = solve_math_request({"operation": operation, "data": sample})
    except Exception:
        return {
            "solver_status": "FAIL",
            "verifier_status": "NOT_RUN",
            "verifier_id": "not_run_after_solver_exception",
            "verifier_check_count": 0,
            "verifier_reason_count": 1,
        }

    if not isinstance(solved, dict) or solved.get("status") != "solved":
        return {
            "solver_status": "FAIL",
            "verifier_status": "NOT_RUN",
            "verifier_id": "not_run_solver_did_not_solve",
            "verifier_check_count": 0,
            "verifier_reason_count": 1,
        }

    try:
        verdict = verify_math_result(operation, sample, solved)
        status = str(verdict.status).lower()
        mapped = {
            "pass": "PASS",
            "fail": "FAIL",
            "unknown": "UNKNOWN",
            "not_run": "NOT_RUN",
        }.get(status, "UNKNOWN")
        return {
            "solver_status": "PASS",
            "verifier_status": mapped,
            "verifier_id": str(verdict.verifier_id),
            "verifier_check_count": len(verdict.checks),
            "verifier_reason_count": len(verdict.reasons),
        }
    except Exception:
        return {
            "solver_status": "PASS",
            "verifier_status": "FAIL",
            "verifier_id": "verifier_exception",
            "verifier_check_count": 0,
            "verifier_reason_count": 1,
        }


def build_report() -> dict[str, Any]:
    operation_records = {item["operation"]: item for item in supported_math_operations()}
    contracts = load_operation_contract_registry()["operations"]
    core = set(OPERATIONS)
    advanced = set(ADVANCED_OPERATIONS)
    runtime_handlers = _runtime_handler_map()
    routes = _verification_routes()
    cross_field = _cross_field_operation_names()
    test_signals = _test_literal_signals(set(operation_records))
    branch_field_usage = _operation_branch_field_usage()
    rows: dict[str, Any] = {}

    for name, metadata in sorted(operation_records.items()):
        contract = contracts[name]
        required = set(contract["required"])
        optional = set(contract["optional"])
        rules = set(_RULES.get(name, {}))
        missing_required = sorted(required - rules)
        manual_fields = set(branch_field_usage.get(name, set()))
        optional_with_rules = sorted(optional & rules)
        optional_with_manual_checks = sorted(optional - rules & manual_fields)
        missing_optional = sorted(optional - rules - manual_fields)
        unexpected = sorted(rules - required - optional)
        handler = (
            "math_workbench.OPERATIONS" if name in core
            else "advanced_math.ADVANCED_OPERATIONS" if name in advanced
            else "MISSING"
        )
        handler_callable = _handler_source_evidence(runtime_handlers[name]) if name in runtime_handlers else {
            "callable": None, "module": None, "source_file": None,
            "source_line": None, "implementation_kind": "MISSING",
            "evidence_scope": "runtime_registry_and_source_location_only",
        }
        route = routes.get(name)
        runtime_evidence = _runtime_operation_evidence(name, contract["required"])
        rows[name] = {
            "domain": metadata["domain"],
            "runtime_solver_status": runtime_evidence["solver_status"],
            "runtime_verifier_status": runtime_evidence["verifier_status"],
            "runtime_verifier_id": runtime_evidence["verifier_id"],
            "runtime_verifier_check_count": runtime_evidence["verifier_check_count"],
            "runtime_verifier_reason_count": runtime_evidence["verifier_reason_count"],
            "runtime_case_status": (
                "FAIL" if runtime_evidence["solver_status"] == "FAIL" or runtime_evidence["verifier_status"] == "FAIL"
                else "PASS" if runtime_evidence["solver_status"] == "PASS" and runtime_evidence["verifier_status"] == "PASS"
                else "UNKNOWN"
            ),
            "runtime_solver_smoke_test": "DEFINED_IN_CI_FOR_ALL_126" if "test_all_126_valid_samples_reach_real_solver_and_no_verifier_fails" in (ROOT / "tests" / "test_planner.py").read_text(encoding="utf-8") else "NOT_DEFINED",
            "empty_payload_rejection_test": "DEFINED_IN_CI_FOR_ALL_126" if "test_all_126_registered_handlers_reject_empty_payloads" in (ROOT / "tests" / "test_planner.py").read_text(encoding="utf-8") else "NOT_DEFINED",
            "test_matrix_scope": (
                "valid_runtime_sample; empty_payload; required_field_missing_and_null; "
                "optional_field_null; unexpected_field; mathematical_boundary_and_inconsistent_cases_partial"
            ),
            "required_field_null_rejection_test": (
                "DEFINED_IN_CI_FOR_ALL_126" if "test_all_126_required_fields_reject_null_values" in
                (ROOT / "tests" / "test_planner.py").read_text(encoding="utf-8") else "NOT_DEFINED"
            ),
            "optional_field_null_rejection_test": (
                "DEFINED_IN_CI_FOR_ALL_126" if "test_all_126_required_and_optional_field_guards" in
                (ROOT / "tests" / "test_planner.py").read_text(encoding="utf-8") else
                "DEFINED_IN_CI_FOR_ALL_126" if "test_all_126_required_optional_and_unknown_field_guards" in
                (ROOT / "tests" / "test_planner.py").read_text(encoding="utf-8") else "NOT_DEFINED"
            ),
            "phase": metadata["phase"],
            "handler_registry": handler,
            "handler_callable": handler_callable["callable"],
            "handler_module": handler_callable["module"],
            "handler_source_file": handler_callable["source_file"],
            "handler_source_line": handler_callable["source_line"],
            "handler_implementation_kind": handler_callable["implementation_kind"],
            "handler_source_evidence_scope": handler_callable["evidence_scope"],
            "required_fields": sorted(required),
            "optional_fields": sorted(optional),
            "fields_with_semantic_rules": sorted(rules),
            "missing_required_field_rules": missing_required,
            "missing_optional_field_rules": missing_optional,
            "optional_fields_with_field_rules": optional_with_rules,
            "optional_fields_with_manual_branch_checks": optional_with_manual_checks,
            "optional_fields_missing_detectable_validation": missing_optional,
            "operation_branch_data_field_accesses": sorted(manual_fields),
            "unexpected_semantic_rule_fields": unexpected,
            "cross_field_rule_static_signal": name in cross_field,
            "verifier_route_static_signal": route or "NO_STATIC_ROUTE_UNKNOWN",
            "verifier_evidence_level": (
                "ROUTER_MEMBERSHIP_ONLY_NOT_PROOF" if route else "UNKNOWN_REQUIRES_RUNTIME_CASES"
            ),
            "test_file_literal_signal_count": test_signals[name],
            "per_operation_valid_boundary_invalid_inconsistent_test_matrix": "NOT_PROVEN",
            "handler_preconditions_postconditions_review": "NOT_COMPLETE",
            "review_status": "PARTIAL",
        }

    names = set(operation_records)
    contract_names = set(contracts)
    handler_names = set(runtime_handlers)
    summary = {
        "operation_count": len(rows),
        "handler_count": len(handler_names),
        "handler_missing_count": len(names - handler_names),
        "operations_with_runtime_callable_source": sum(
            bool(r["handler_callable"] and r["handler_source_file"] and r["handler_source_line"])
            for r in rows.values()
        ),
        "operations_with_lambda_adapter": sum(
            r["handler_implementation_kind"] == "registered_lambda_adapter" for r in rows.values()
        ),
        "contract_registry_missing_count": len(names - contract_names),
        "operations_with_missing_required_rules": sum(bool(r["missing_required_field_rules"]) for r in rows.values()),
        "operations_with_missing_optional_rules": sum(bool(r["missing_optional_field_rules"]) for r in rows.values()),
        "operations_with_optional_fields_missing_detectable_validation": sum(bool(r["optional_fields_missing_detectable_validation"]) for r in rows.values()),
        "optional_field_total": sum(len(r["optional_fields"]) for r in rows.values()),
        "optional_fields_with_detectable_validation_total": sum(len(r["optional_fields_with_field_rules"]) + len(r["optional_fields_with_manual_branch_checks"]) for r in rows.values()),
        "operations_with_cross_field_static_signal": sum(bool(r["cross_field_rule_static_signal"]) for r in rows.values()),
        "operations_with_verifier_route_static_signal": sum(r["verifier_route_static_signal"] != "NO_STATIC_ROUTE_UNKNOWN" for r in rows.values()),
        "operations_with_no_test_literal_signal": sum(r["test_file_literal_signal_count"] == 0 for r in rows.values()),
        "operations_with_complete_test_matrix": 0,
        "operations_with_runtime_solver_smoke_test": sum(r["runtime_solver_smoke_test"] == "DEFINED_IN_CI_FOR_ALL_126" for r in rows.values()),
        "operations_with_empty_payload_rejection_test": sum(r["empty_payload_rejection_test"] == "DEFINED_IN_CI_FOR_ALL_126" for r in rows.values()),
        "operations_with_required_field_null_rejection_test": sum(
            r["required_field_null_rejection_test"] == "DEFINED_IN_CI_FOR_ALL_126" for r in rows.values()
        ),
        "operations_with_optional_field_null_rejection_test": sum(
            r["optional_field_null_rejection_test"] == "DEFINED_IN_CI_FOR_ALL_126" for r in rows.values()
        ),
        "runtime_solver_pass_count": sum(r["runtime_solver_status"] == "PASS" for r in rows.values()),
        "runtime_solver_fail_count": sum(r["runtime_solver_status"] == "FAIL" for r in rows.values()),
        "runtime_verifier_pass_count": sum(r["runtime_verifier_status"] == "PASS" for r in rows.values()),
        "runtime_verifier_fail_count": sum(r["runtime_verifier_status"] == "FAIL" for r in rows.values()),
        "runtime_verifier_unknown_count": sum(r["runtime_verifier_status"] == "UNKNOWN" for r in rows.values()),
        "runtime_verifier_not_run_count": sum(r["runtime_verifier_status"] == "NOT_RUN" for r in rows.values()),
        "runtime_case_pass_count": sum(r["runtime_case_status"] == "PASS" for r in rows.values()),
        "runtime_case_fail_count": sum(r["runtime_case_status"] == "FAIL" for r in rows.values()),
        "runtime_case_unknown_count": sum(r["runtime_case_status"] == "UNKNOWN" for r in rows.values()),
    }
    hard_pass = (
        len(rows) == 126 and names == contract_names and not (names - handler_names)
        and not any(r["unexpected_semantic_rule_fields"] for r in rows.values())
    )
    return {
        "schema": "fahmyar.operation_evidence_matrix",
        "version": "1.0.0",
        "overall_status": "PARTIAL_NOT_RELEASE_READY",
        "hard_registry_invariants": "PASS" if hard_pass else "FAIL",
        "summary": summary,
        "interpretation": {
            "semantic_rule_coverage": "A rule key is not proof that optional values, handler branches or postconditions are covered.",
            "verifier_route": "A static route does not prove that every runtime input returns PASS.",
            "test_literal_signal": "A literal operation name in a test file is only a traceability hint, not a test-case matrix.",
            "handler_source_evidence": "Runtime callable names and source locations establish traceability only; they do not prove that every handler branch or invariant was manually reviewed.",
            "unknown_policy": "Unproven verifier branches must remain UNKNOWN; do not promote them to PASS.",
            "runtime_verifier_case": "One synthetic CI sample per operation; PASS is not a proof over all input branches.",
        },
        "operations": rows,
    }


def _markdown(report: dict[str, Any]) -> str:
    lines = [
        "# ماتریس شواهد ممیزی ۱۲۶ عملیات",
        "",
        f"وضعیت کلی: **{report['overall_status']}**",
        "",
        "این ماتریس، مسیر handler و verifier را از اثبات صحت ریاضی جدا می‌کند. وجود مسیر در کد یا نام عملیات در تست، به‌تنهایی اثبات مستقل نیست.",
        "",
        "| عملیات | Handler | تابع واقعی | محل سورس | قواعد الزامی جاافتاده | optional جاافتاده | verifier ایستا | runtime verifier | وضعیت |",
        "|---|---|---|---|---:|---:|---|---|---|",
    ]
    for name, row in report["operations"].items():
        lines.append(
            f"| {name} | {row['handler_registry']} | {row['handler_callable']} "
            f"| {row['handler_source_file']}:{row['handler_source_line']} | {len(row['missing_required_field_rules'])} "
            f"| {len(row['optional_fields_missing_detectable_validation'])} | {row['verifier_route_static_signal']} "
            f"| {row['runtime_verifier_status']} | **{row['review_status']}** |"
        )
    lines.extend(["", "## خلاصه", ""])
    for key, value in report["summary"].items():
        lines.append(f"- {key}: {value}")
    lines.extend([
        "",
        "## محدودیت شواهد",
        "",
        "- نام تابع و مسیر خط سورس برای هر handler ثبت می‌شود، اما این traceability جایگزین ممیزی دستی پیش‌شرط/پس‌شرط نیست.",
        "- پیش‌شرط و پس‌شرط اختصاصی handlerها هنوز برای همهٔ عملیات بازبینی مستقل نشده است.",
        "- تست‌های عمومی حذف/Null فیلدهای الزامی و Null فیلدهای اختیاری برای همهٔ ۱۲۶ عملیات ثبت شده‌اند؛ این تست‌ها جایگزین ماتریس ریاضی دامنه‌ای و موارد ناسازگار نیستند.",
        "- ماتریس معتبر، مرزی، نامعتبر و ناسازگار ریاضی برای هر عملیات هنوز کامل نیست.",
        "- مسیرهای verifier فقط شواهد مسیریابی ایستا هستند؛ نتیجهٔ runtime می‌تواند UNKNOWN بماند.",
        "- این گزارش تأیید صحت همهٔ ۱۲۶ عملیات نیست.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = build_report()
    out_json = ROOT / "reports" / "MATH_OPERATION_EVIDENCE_MATRIX_v1.0.json"
    out_md = ROOT / "reports" / "MATH_OPERATION_EVIDENCE_MATRIX_v1.0_FA.md"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    out_md.write_text(_markdown(report), encoding="utf-8")
    summary = report["summary"]
    print(
        "OPERATION_EVIDENCE_MATRIX:"
        f"ops={summary['operation_count']};"
        f"required_rule_gaps={summary['operations_with_missing_required_rules']};"
        f"optional_rule_gaps={summary['operations_with_missing_optional_rules']};"
        f"verifier_route_signals={summary['operations_with_verifier_route_static_signal']};"
        f"runtime_smoke={summary['operations_with_runtime_solver_smoke_test']}/126;"
        f"empty_payload={summary['operations_with_empty_payload_rejection_test']}/126;"
        f"runtime_verifier_pass={summary['runtime_verifier_pass_count']};"
        f"runtime_verifier_fail={summary['runtime_verifier_fail_count']};"
        f"runtime_verifier_unknown={summary['runtime_verifier_unknown_count']};"
        f"runtime_verifier_not_run={summary['runtime_verifier_not_run_count']};"
        "boundary_inconsistent_matrices=PARTIAL;status=PARTIAL_NOT_RELEASE_READY"
    )
    runtime_failures = summary["runtime_solver_fail_count"] + summary["runtime_verifier_fail_count"]
    return 0 if report["hard_registry_invariants"] == "PASS" and runtime_failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
