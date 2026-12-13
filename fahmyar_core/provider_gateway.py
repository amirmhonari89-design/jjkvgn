"""Fail-closed external model governance boundary.

No network provider is registered in this release. Consent receipts are
validated separately from policy evidence; this module never transmits data.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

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
    """Report this gateway's registration state; no provider is enabled by default."""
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


def _valid_https_destination(destination: str) -> bool:
    if not isinstance(destination, str) or len(destination) > 2048:
        return False
    if any(ord(char) < 0x20 for char in destination):
        return False
    try:
        parsed = urlsplit(destination)
        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
            and not parsed.fragment
        )
    except ValueError:
        return False


def authorize_provider_call(consent: ProviderConsent) -> ProviderDecision:
    reasons: list[str] = []
    if not consent.user_approved: reasons.append("explicit_user_approval_missing")
    if not consent.zero_mandatory_cost_verified: reasons.append("zero_mandatory_cost_unverified")
    if not consent.region_verified: reasons.append("processing_region_unverified")
    if not consent.retention_and_deletion_verified: reasons.append("retention_deletion_unverified")
    if not consent.terms_and_training_policy_verified: reasons.append("provider_terms_unverified")
    if not consent.provider_id or consent.provider_id not in _REGISTERED_PROVIDERS:
        reasons.append("provider_not_registered")
    if not _valid_https_destination(consent.destination):
        reasons.append("destination_not_verified_https")
    if not isinstance(consent.purpose, str) or not consent.purpose.strip() or len(consent.purpose) > 160:
        reasons.append("purpose_missing_or_invalid")
    if (
        not consent.data_fields
        or len(consent.data_fields) != len(set(consent.data_fields))
        or any(field not in _ALLOWED_FIELDS for field in consent.data_fields)
    ):
        reasons.append("payload_contains_unapproved_fields")
    return ProviderDecision(
        "BLOCKED" if reasons else "AUTHORIZED",
        consent.provider_id,
        tuple(sorted(set(consent.data_fields) & _ALLOWED_FIELDS)),
        tuple(sorted(set(reasons))),
    )


def authorize_provider_call_with_receipt(
    consent: ProviderConsent,
    receipt_token: str,
    expected_context,
    signing_secret: bytes,
    nonce_store,
    now: int | None = None,
) -> ProviderDecision:
    """Require both current policy authorization and a matching one-use receipt.

    expected_context must be constructed server-side from the authenticated
    principal, active session, request digest and selected provider request.
    A valid receipt alone does not register a provider or perform a call.
    """
    from .security_receipts import verify_and_consume_consent_receipt

    context_matches = (
        getattr(expected_context, "provider_id", None) == consent.provider_id
        and getattr(expected_context, "destination", None) == consent.destination
        and getattr(expected_context, "purpose", None) == consent.purpose
        and tuple(sorted(set(getattr(expected_context, "data_fields", ()))))
            == tuple(sorted(set(consent.data_fields)))
    )
    if not context_matches:
        return ProviderDecision(
            "BLOCKED", consent.provider_id, (),
            ("consent_context_does_not_match_provider_request",),
        )

    policy = authorize_provider_call(consent)
    if policy.status != "AUTHORIZED":
        return policy

    receipt = verify_and_consume_consent_receipt(
        receipt_token, expected_context, signing_secret, nonce_store, now
    )
    if not receipt.authorized:
        return ProviderDecision(
            "BLOCKED", consent.provider_id, (),
            ("consent_receipt_" + receipt.reason,),
        )
    return policy


def invoke_provider(*args, **kwargs):
    """Intentionally unavailable until a provider is separately reviewed and registered."""
    raise RuntimeError("external_model_provider_disabled")
