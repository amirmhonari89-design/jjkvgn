"""Extract operation field-name contracts without executing math kernels.

The extractor temporarily replaces each module's `_keys` guard with a probe
that captures required/optional field names and immediately raises. A guarded
mapping raises on every data access, so no operand values can reach a solver.
The one Phase-F plotting operation uses an inline contract and is recorded
explicitly rather than probed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fahmyar_core import advanced_math, math_workbench, phase_d, phase_e  # noqa: E402

OUTPUT = ROOT / "fahmyar_core" / "assets" / "schemas" / "operation_contracts_v1.json"
SOURCE_FILES = (
    "fahmyar_core/math_workbench.py",
    "fahmyar_core/advanced_math.py",
    "fahmyar_core/phase_d.py",
    "fahmyar_core/phase_e.py",
    "fahmyar_core/phase_f.py",
)


class _GuardedData(dict):
    """dict-shaped sentinel that blocks all access to user values/keys."""

    def __getitem__(self, key: Any) -> Any:
        raise RuntimeError("probe_blocked_data_access")

    def get(self, key: Any, default: Any = None) -> Any:
        raise RuntimeError("probe_blocked_data_access")

    def __contains__(self, key: object) -> bool:
        raise RuntimeError("probe_blocked_data_access")

    def keys(self):
        raise RuntimeError("probe_blocked_data_access")

    def __iter__(self):
        raise RuntimeError("probe_blocked_data_access")

    def items(self):
        raise RuntimeError("probe_blocked_data_access")

    def values(self):
        raise RuntimeError("probe_blocked_data_access")


def _sha256(path: Path) -> str:
    """Use the same line-ending-independent source hash as the runtime loader."""
    content = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(content).hexdigest()


def build_contract_registry() -> dict[str, Any]:
    """Build a deterministic 126-operation field-name contract registry."""
    captured: dict[str, dict[str, Any]] = {}
    originals = {
        math_workbench: math_workbench._keys,
        advanced_math: advanced_math._keys,
        phase_d: phase_d._keys,
        phase_e: phase_e._keys,
    }

    def probe(module_name: str, exception_factory):
        def _capture(_data, required, optional=frozenset()):
            frame = __import__("inspect").currentframe()
            caller = frame.f_back if frame else None
            captured[module_name] = {
                "required": sorted(str(key) for key in required),
                "optional": sorted(str(key) for key in optional),
                "guard_source": Path(caller.f_code.co_filename).name if caller else "unknown",
                "guard_line": caller.f_lineno if caller else None,
            }
            raise exception_factory()
        return _capture

    math_workbench._keys = probe(
        "math_workbench", lambda: math_workbench.MathInputError("schema_probe", "schema probe")
    )
    advanced_math._keys = probe(
        "advanced_math", lambda: advanced_math.AdvancedMathError("schema_probe", "schema probe")
    )
    phase_d._keys = probe(
        "phase_d", lambda: advanced_math.AdvancedMathError("schema_probe", "schema probe")
    )
    phase_e._keys = probe(
        "phase_e", lambda: advanced_math.AdvancedMathError("schema_probe", "schema probe")
    )

    operations = math_workbench.supported_math_operations()
    contracts: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    try:
        for meta in operations:
            operation = meta["operation"]
            captured.clear()
            try:
                math_workbench.solve_math_request({"operation": operation, "data": _GuardedData()})
            except RuntimeError as exc:
                if str(exc) != "probe_blocked_data_access":
                    raise
            if len(captured) == 1:
                contract = next(iter(captured.values()))
                contracts[operation] = {
                    **meta,
                    **contract,
                    "extraction_method": "intercepted_pre_execution_field_guard",
                    "value_validation": "not_inferred",
                }
            elif operation == "visualization.sample_function_2d":
                contracts[operation] = {
                    **meta,
                    "required": ["expression", "lower", "upper", "variable"],
                    "optional": ["samples"],
                    "guard_source": "phase_f.py",
                    "guard_line": 26,
                    "extraction_method": "manual_transcription_from_inline_precondition",
                    "value_validation": "not_inferred",
                }
            else:
                missing.append(operation)
    finally:
        for module, original in originals.items():
            module._keys = original

    if missing:
        raise RuntimeError(f"could_not_extract_contracts:{','.join(missing)}")
    if len(contracts) != len(operations):
        raise RuntimeError(f"contract_count_mismatch:{len(contracts)}!={len(operations)}")

    for operation, contract in contracts.items():
        required = set(contract["required"])
        optional = set(contract["optional"])
        if required & optional:
            raise RuntimeError(f"overlapping_required_optional:{operation}")
        if len(required) != len(contract["required"]) or len(optional) != len(contract["optional"]):
            raise RuntimeError(f"duplicate_contract_keys:{operation}")

    source_hashes = {
        name: _sha256(ROOT / name)
        for name in SOURCE_FILES
    }
    return {
        "schema": "fahmyar.operation_input_contracts",
        "version": "1.0.0",
        "operation_count": len(contracts),
        "extraction_scope": "required_optional_field_names_only",
        "non_claims": [
            "does_not_validate_json_value_types",
            "does_not_validate_value_ranges_or_semantics",
            "does_not_execute_solvers",
            "does_not_prove_mathematical_correctness",
        ],
        "source_sha256": source_hashes,
        "operations": {key: contracts[key] for key in sorted(contracts)},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--check", action="store_true", help="fail if generated content differs from output")
    args = parser.parse_args()
    registry = build_contract_registry()
    rendered = json.dumps(registry, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if args.check:
        stored = None
        if args.output.exists():
            try:
                stored = json.loads(args.output.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                stored = None
        if stored != registry:
            print("CONTRACT_REGISTRY_DRIFT")
            if not isinstance(stored, dict):
                print("DRIFT_DETAIL:stored_registry_unreadable")
            else:
                stored_hashes = stored.get("source_sha256", {})
                for source_name in SOURCE_FILES:
                    expected_hash = registry["source_sha256"].get(source_name)
                    actual_hash = stored_hashes.get(source_name) if isinstance(stored_hashes, dict) else None
                    if actual_hash != expected_hash:
                        print(f"DRIFT_SOURCE_SHA256:{source_name}:stored={actual_hash}:expected={expected_hash}")
                stored_operations = stored.get("operations", {})
                if not isinstance(stored_operations, dict):
                    print("DRIFT_DETAIL:stored_operations_invalid")
                else:
                    for operation in sorted(set(stored_operations) | set(registry["operations"])):
                        before = stored_operations.get(operation)
                        after = registry["operations"].get(operation)
                        if before != after:
                            before = before if isinstance(before, dict) else {}
                            after = after if isinstance(after, dict) else {}
                            changed_keys = sorted(
                                key for key in set(before) | set(after)
                                if before.get(key) != after.get(key)
                            )
                            print(f"DRIFT_OPERATION:{operation}:keys={','.join(changed_keys)}")
            return 1
        print(f"CONTRACT_REGISTRY_MATCH:{registry['operation_count']}")
        return 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(f"WROTE:{args.output}:{registry['operation_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
