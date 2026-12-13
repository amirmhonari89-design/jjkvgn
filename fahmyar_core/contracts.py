"""Versioned operation field contracts with source-integrity checks.

Contracts describe required/optional JSON field names only. They are not a
substitute for operation-specific value/type/range validation performed by
math kernels. This module fails closed if the generated contract registry no
longer matches the source files from which it was extracted.
"""
from __future__ import annotations

from functools import lru_cache
import hashlib
import json
from pathlib import Path
from typing import Any

PACKAGE_ROOT = Path(__file__).resolve().parent
REGISTRY_PATH = PACKAGE_ROOT / "assets" / "schemas" / "operation_contracts_v1.json"


class ContractRegistryError(RuntimeError):
    """Contract metadata is missing, stale, or structurally inconsistent."""


def _sha256(path: Path) -> str:
    """Hash source content after canonicalizing platform-specific line endings."""
    content = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(content).hexdigest()


@lru_cache(maxsize=1)
def load_operation_contract_registry() -> dict[str, Any]:
    if not REGISTRY_PATH.is_file():
        raise ContractRegistryError("operation_contract_registry_missing")
    try:
        registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ContractRegistryError("operation_contract_registry_unreadable") from exc

    if (
        not isinstance(registry, dict)
        or registry.get("schema") != "fahmyar.operation_input_contracts"
        or registry.get("version") != "1.0.0"
        or not isinstance(registry.get("operations"), dict)
        or registry.get("operation_count") != len(registry["operations"])
    ):
        raise ContractRegistryError("operation_contract_registry_invalid")

    source_hashes = registry.get("source_sha256")
    if not isinstance(source_hashes, dict) or not source_hashes:
        raise ContractRegistryError("operation_contract_source_hashes_missing")
    for relative_path, expected in source_hashes.items():
        path = PACKAGE_ROOT / relative_path.removeprefix("fahmyar_core/")
        if not path.is_file() or not isinstance(expected, str) or _sha256(path) != expected:
            raise ContractRegistryError("operation_contract_registry_stale")

    for operation, contract in registry["operations"].items():
        if not isinstance(operation, str) or not isinstance(contract, dict):
            raise ContractRegistryError("operation_contract_entry_invalid")
        required = contract.get("required")
        optional = contract.get("optional")
        if (
            not isinstance(required, list)
            or not isinstance(optional, list)
            or any(not isinstance(item, str) for item in required + optional)
            or len(required) != len(set(required))
            or len(optional) != len(set(optional))
            or set(required) & set(optional)
        ):
            raise ContractRegistryError("operation_contract_fields_invalid")
    return registry


def get_operation_contract(operation: str) -> dict[str, Any] | None:
    return load_operation_contract_registry()["operations"].get(operation)
