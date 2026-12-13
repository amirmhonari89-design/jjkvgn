"""Read-only cross-registry, verifier, schema and privacy audit.

This command reports implemented coverage and explicitly labels missing
semantic-contract modules as NOT_INTEGRATED rather than treating them as PASS.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from jsonschema import Draft202012Validator
from fahmyar_core.contracts import load_operation_contract_registry
from fahmyar_core.math_workbench import supported_math_operations
from fahmyar_core.typed_ir_v2 import IR_V2_SCHEMA_PATH, IR_SCHEMA_V2_VERSION
from tools.audit_verifier_coverage import coverage_sets


def build_quality_report() -> dict[str, Any]:
    operations = {item["operation"] for item in supported_math_operations()}
    contracts = load_operation_contract_registry()["operations"]
    registry_path = ROOT / "reports" / "MATH_OPERATIONS_REGISTRY_v4.0.json"
    registry_doc = json.loads(registry_path.read_text(encoding="utf-8"))
    report_ops = {item["operation"] for item in registry_doc["records"]}

    batch1_10, fallback, batch11, covered = coverage_sets()
    schema = json.loads(IR_V2_SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)

    schema_accepts_decimal = Draft202012Validator(schema).is_valid({
        "schema_version": "2.0",
        "intent": "quality_decimal_probe",
        "variables": [],
        "quantities": [{
            "id": "q_decimal", "value": "12.5", "unit": None,
            "dimension": [], "source_span": None,
        }],
        "entities": [], "relations": [], "unknowns": [],
        "constraints": [], "assumptions": [], "source_spans": [],
        "ambiguity_flags": [], "raw_text_present": False,
    })

    semantic_module = ROOT / "fahmyar_core" / "semantic_contracts.py"
    if semantic_module.is_file():
        from fahmyar_core.semantic_contracts import semantic_contract_coverage
        semantic = semantic_contract_coverage()
        semantic_coverage = {
            "status": "PASS" if semantic.get("required_field_coverage_status") == "PASS" else "PARTIAL",
            "implemented": semantic["semantic_contract_implemented_count"],
            "not_implemented": semantic["semantic_contract_not_implemented_count"],
            "total": semantic["operation_count"],
            "unexpected_semantic_rules": semantic.get("unexpected_semantic_rules", []),
            "unexpected_rule_fields": semantic.get("unexpected_rule_fields", {}),
            "required_field_coverage_status": semantic.get("required_field_coverage_status", "UNKNOWN"),
            "missing_required_operations": sorted(
                name for name, item in semantic["operations"].items()
                if item["missing_required_fields"]
            ),
        }
    else:
        semantic_coverage = {
            "status": "NOT_INTEGRATED",
            "implemented": None,
            "not_implemented": None,
            "total": len(operations),
        }

    checks = {
        "solver_registry_matches_release_registry": operations == report_ops,
        "field_contracts_cover_solver_registry": set(contracts) == operations,
        "verifier_membership_covers_registry": covered & report_ops == report_ops and covered - report_ops == set(),
        "expected_operation_count_126": len(operations) == 126,
        "typed_ir_schema_valid": True,
        "typed_ir_schema_forbids_raw_text": schema["properties"]["raw_text_present"].get("const") is False,
        "typed_ir_decimal_schema_accepts_12_5": schema_accepts_decimal,
        "semantic_required_fields_covered": (
            semantic_coverage["status"] == "PASS"
            and semantic_coverage["implemented"] == len(operations)
            and semantic_coverage["not_implemented"] == 0
            and not semantic_coverage.get("unexpected_semantic_rules", [])
            and not semantic_coverage.get("unexpected_rule_fields", {})
            and not semantic_coverage.get("missing_required_operations", [])
        ),
    }
    return {
        "schema": "fahmyar.mre_quality_audit",
        "version": "1.0.0",
        "operation_count": len(operations),
        "verifier_coverage": {
            "batch_1_to_10": len(batch1_10 & report_ops),
            "legacy_fallback": len(fallback & report_ops),
            "batch_11": len(batch11 & report_ops),
            "total_unique": len(covered & report_ops),
            "uncovered": sorted(report_ops - covered),
        },
        "semantic_contract_coverage": semantic_coverage,
        "typed_ir": {
            "schema_version": IR_SCHEMA_V2_VERSION,
            "schema_path": str(IR_V2_SCHEMA_PATH.relative_to(ROOT)),
            "raw_text_persisted_by_ir": False,
            "decimal_schema_probe_12_5": schema_accepts_decimal,
        },
        "checks": checks,
        "structural_status": "PASS" if all(checks.values()) else "FAIL",
        "completion_status": "PARTIAL" if semantic_coverage["status"] != "PASS" else "READY_FOR_REVIEW",
        "non_claims": [
            "this static report does not execute all 126 solver operations",
            "verifier route membership does not prove each verifier is mathematically independent",
            "semantic contract coverage checks required and unexpected field coverage but does not prove handler correctness",
            "no cloud host, distributed replica, or external provider is exercised",
            "passing CI is not a release or security certification",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = build_quality_report()
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output:
        target = args.output if args.output.is_absolute() else ROOT / args.output
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if report["structural_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
