from __future__ import annotations

import json
from pathlib import Path

from .agent import CognitiveAgent
from .config import ProviderConfig
from .provider import OpenAICompatibleProvider
from .tools import make_math_tool


# Project safety gate: remote inference must remain unavailable until the
# authenticated-session consent receipt and zero-mandatory-cost release gates
# are integrated and separately approved. Environment variables cannot
# override this source-controlled policy.
EXTERNAL_PROVIDER_RELEASE_ENABLED = False


def _load_operation_contracts() -> dict[str, dict[str, object]]:
    path = Path(__file__).resolve().parents[1] / "assets" / "schemas" / "operation_contracts_v1.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        operations = raw.get("operations", {}) if isinstance(raw, dict) else {}
        return operations if isinstance(operations, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def build_default_agent() -> CognitiveAgent:
    """Build a provider-optional agent over the complete closed math registry."""
    config = ProviderConfig.from_env()
    if EXTERNAL_PROVIDER_RELEASE_ENABLED:
        ready, reason = config.readiness()
        provider = OpenAICompatibleProvider(config) if ready else None
    else:
        provider = None
        reason = "external_provider_disabled_by_project_policy"

    from ..math_workbench import solve_math_request, supported_math_operations
    from ..verification import verify_math_result

    # Expose the complete, finite workbench catalog (currently 126 operations),
    # rather than a hard-coded eight-operation subset. Verification remains
    # independent and can legitimately return unknown for some operations.
    allowed = {item["operation"] for item in supported_math_operations()}
    math_tool = make_math_tool(solve_math_request, verify_math_result, allowed, _load_operation_contracts())
    return CognitiveAgent(provider=provider, tools=[math_tool], provider_status=reason)
