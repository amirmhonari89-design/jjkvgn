"""Fail-closed external model governance boundary.

No network provider is registered in this release. This module validates the
minimum explicit-consent evidence required before a future adapter can be
registered; it does not transmit data or infer provider terms.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class ProviderConsent:
    provider_id: str
    destination: str
    purpose: str
    data_fields: tuple[str, ...]
    user_approved: bool
    zero_mandatory_cost_verified: bool
    region_verified: bool
    retention_and_deletion_verified: bool
    terms_and_training_policy_verified: bool

@dataclass(frozen=True)
class ProviderDecision:
    status: str
    provider_id: str | None
    permitted_fields: tuple[str, ...]
    reasons: tuple[str, ...]

_ALLOWED_FIELDS = {"typed_math_ir", "normalized_math_expression", "operation_id"}
_REGISTERED_PROVIDERS: dict[str, Any] = {}

def provider_status() -> dict[str, Any]:
    """Report the math provider gateway registry, not the separate Cognitive provider.

    Cognitive Agent has its own optional provider configuration and per-turn
    consent boundary exposed at /api/cognitive/status. This gateway remains
    closed until an adapter is explicitly registered here.
    """
    registered = len(_REGISTERED_PROVIDERS)
    return {
        "status": "configured" if registered else "disabled",
        "scope": "bounded_grammar_chat_gateway",
        "active_provider": None,
        "provider_destination": None,
        "model": None,
        "registered_provider_count": registered,
        "network_calls_enabled": bool(registered),
        "per_turn_consent_required": True,
        "cognitive_provider_status_endpoint": "/api/cognitive/status",
        "policy_checks": {
            "zero_mandatory_cost_verified": False,
            "processing_region_verified": False,
            "data_policy_verified": False,
            "provider_terms_verified": False,
        },
        "reason": "no_provider_registered" if not registered else "registered_adapter_requires_per_turn_authorization",
    }


def authorize_provider_call(consent: ProviderConsent) -> ProviderDecision:
    reasons: list[str] = []
    if not consent.user_approved: reasons.append("explicit_user_approval_missing")
    if not consent.zero_mandatory_cost_verified: reasons.append("zero_mandatory_cost_unverified")
    if not consent.region_verified: reasons.append("processing_region_unverified")
    if not consent.retention_and_deletion_verified: reasons.append("retention_deletion_unverified")
    if not consent.terms_and_training_policy_verified: reasons.append("provider_terms_unverified")
    if not consent.provider_id or consent.provider_id not in _REGISTERED_PROVIDERS:
        reasons.append("provider_not_registered")
    if not isinstance(consent.destination, str) or not consent.destination.startswith("https://"):
        reasons.append("destination_not_verified_https")
    if not consent.purpose.strip() or len(consent.purpose) > 160:
        reasons.append("purpose_missing_or_invalid")
    if not consent.data_fields or any(field not in _ALLOWED_FIELDS for field in consent.data_fields):
        reasons.append("payload_contains_unapproved_fields")
    return ProviderDecision("BLOCKED" if reasons else "AUTHORIZED", consent.provider_id,
                            tuple(sorted(set(consent.data_fields) & _ALLOWED_FIELDS)), tuple(reasons))

def invoke_provider(*args, **kwargs):
    """Intentionally unavailable until a provider is separately reviewed and registered."""
    raise RuntimeError("external_model_provider_disabled")
