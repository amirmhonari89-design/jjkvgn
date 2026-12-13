"""Check package version identity and inventory independent component versions."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tomllib
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fahmyar_core import __version__ as PRODUCT_VERSION
from fahmyar_core.math_workbench import ENGINE_VERSION
from fahmyar_core.planner import PLANNER_VERSION, IR_VERSION as LEGACY_IR_PREVIEW_VERSION
from fahmyar_core.typed_ir_v2 import IR_SCHEMA_V2_VERSION
from fahmyar_core.contracts import load_operation_contract_registry


def _pep440_normalize(value: str) -> str:
    # Normalize the currently supported alpha spelling without a runtime
    # dependency on packaging; the project package metadata uses PEP 440.
    return value.replace("-alpha", "a0").replace("-beta", "b0").replace("-rc", "rc")


def build_report() -> dict[str, Any]:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project_version = pyproject["project"]["version"]
    registry_version = load_operation_contract_registry()["version"]
    versions = {
        "distribution_metadata": project_version,
        "product_runtime": PRODUCT_VERSION,
        "math_engine": ENGINE_VERSION,
        "planner": PLANNER_VERSION,
        "legacy_ir_preview": LEGACY_IR_PREVIEW_VERSION,
        "typed_math_ir_v2": IR_SCHEMA_V2_VERSION,
        "operation_contract_registry": registry_version,
    }
    package_identity_pass = _pep440_normalize(project_version) == _pep440_normalize(PRODUCT_VERSION)
    return {
        "schema": "fahmyar.version_metadata_inventory",
        "version": "1.0.0",
        "status": "PASS" if package_identity_pass else "FAIL",
        "package_identity": "PASS" if package_identity_pass else "FAIL",
        "component_versions_are_independent": True,
        "components": versions,
        "policy": "Product/distribution identity must match; independently versioned engine, planner, IR and registry contracts must be enumerated rather than forced to share one number.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = build_report()
    path = ROOT / "reports" / "VERSION_METADATA_INVENTORY_v1.0.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("VERSION_METADATA:" + ";".join(f"{key}={value}" for key, value in report["components"].items()))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
