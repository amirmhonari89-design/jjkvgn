from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any, Callable

MAX_TOOL_ARGUMENT_CHARS = 12000
MAX_TOOL_RESULT_CHARS = 24000


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    execute: Callable[[dict[str, Any]], dict[str, Any]]

    def provider_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description[:18000],
                "parameters": self.parameters,
            },
        }


def make_math_tool(
    solve_fn: Callable[[dict[str, Any]], dict[str, Any]],
    verify_fn: Callable[[str, dict[str, Any], dict[str, Any]], Any],
    allowed_operations: set[str],
    operation_contracts: dict[str, dict[str, Any]] | None = None,
) -> Tool:
    """Adapt the closed FAHMYAR math registry; never executes arbitrary code."""
    contracts = operation_contracts or {}
    contract_lines = []
    for operation in sorted(allowed_operations):
        fields = contracts.get(operation, {})
        required = fields.get("required", [])
        optional = fields.get("optional", [])
        contract_lines.append(
            f"{operation}: required={','.join(required) or '-'}; optional={','.join(optional) or '-'}"
        )
    contract_help = "\n".join(contract_lines)

    def execute(arguments: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(arguments, dict) or set(arguments) != {"operation", "data"}:
            return {"status": "rejected", "reason": "invalid_tool_arguments"}
        operation, data = arguments["operation"], arguments["data"]
        if not isinstance(operation, str) or operation not in allowed_operations or not isinstance(data, dict):
            return {"status": "rejected", "reason": "operation_not_allowed"}
        try:
            serialized = json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str)
            if len(serialized) > MAX_TOOL_ARGUMENT_CHARS or len(data) > 24:
                return {"status": "rejected", "reason": "tool_arguments_too_large"}
            if any(not isinstance(key, str) or len(key) > 80 for key in data):
                return {"status": "rejected", "reason": "invalid_tool_field"}

            output = solve_fn({"operation": operation, "data": data})
            if not isinstance(output, dict):
                return {"status": "tool_error", "reason": "invalid_solver_response"}
            verdict = verify_fn(operation, data, output)
            if hasattr(verdict, "to_dict"):
                verdict = verdict.to_dict()
            elif hasattr(verdict, "__dict__"):
                verdict = dict(verdict.__dict__)
            if not isinstance(verdict, dict):
                verdict = {"status": getattr(verdict, "status", "unknown")}

            from ..math_result_policy import build_tool_result

            result = build_tool_result(operation, output, verdict)

            encoded = json.dumps(
                result,
                ensure_ascii=False,
                separators=(",", ":"),
                default=str,
            )

            if len(encoded) > MAX_TOOL_RESULT_CHARS:
                return {"status": "tool_error", "reason": "tool_result_too_large"}

            return result
        except Exception:
            return {"status": "tool_error", "reason": "math_tool_failed_safely"}

    description = (
        "Use this tool for every calculation or mathematical operation. Choose an operation from the closed registry. "
        "Never invent a result. The required/optional input fields are listed below; field types and mathematical "
        "semantics are enforced by the engine, so ask the user one clarifying question if a required value is missing. "
        "The result status is authoritative: verified=independent verifier passed; unverified=no independent verifier; "
        "not_verified=solver failed or verifier rejected the result.\n\n" + contract_help
    )
    return Tool(
        name="math_solve",
        description=description,
        parameters={
            "type": "object",
            "properties": {
                "operation": {"type": "string", "enum": sorted(allowed_operations)},
                "data": {"type": "object", "description": "Structured input fields for the chosen operation."},
            },
            "required": ["operation", "data"],
            "additionalProperties": False,
        },
        execute=execute,
    )


def parse_tool_arguments(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        value = raw
    elif isinstance(raw, str) and len(raw) <= MAX_TOOL_ARGUMENT_CHARS:
        value = json.loads(raw)
    else:
        raise ValueError("invalid_tool_arguments")
    if not isinstance(value, dict):
        raise ValueError("tool_arguments_must_be_object")
    # Enforce a size cap even when a provider adapter supplies an already-parsed dict.
    if len(json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)) > MAX_TOOL_ARGUMENT_CHARS:
        raise ValueError("tool_arguments_too_large")
    return value
