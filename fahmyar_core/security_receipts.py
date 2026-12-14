"""HMAC-bound, expiring, one-use consent receipts for future external calls.

This module does not register providers or send network requests. A receipt is
only valid when its atomic nonce store is shared by every process that may
consume it; the bundled SQLite store is single-host only.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from typing import Mapping, Protocol
import os

_ALLOWED_FIELDS = {"typed_math_ir", "normalized_math_expression", "operation_id"}
_MAX_TTL_SECONDS = 300


class AtomicNonceStore(Protocol):
    def consume_receipt_once(self, nonce: str, expires_at: int, now: int | None = None) -> bool: ...


@dataclass(frozen=True)
class HMACSigningKeyRing:
    """Versioned HMAC keys: one active signer plus bounded verify-only rotation keys.

    Keep a retired key in the ring for at least the maximum receipt TTL, then
    remove it. Secrets should be injected through a deployment secret store;
    this helper never writes them to disk or logs them.
    """
    active_key_id: str
    keys: Mapping[str, bytes]

    def __post_init__(self):
        if not isinstance(self.active_key_id, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,32}", self.active_key_id):
            raise ValueError("receipt_active_key_id_invalid")
        if not isinstance(self.keys, Mapping) or not 1 <= len(self.keys) <= 4:
            raise ValueError("receipt_key_ring_size_invalid")
        for key_id, secret in self.keys.items():
            if (
                not isinstance(key_id, str)
                or not re.fullmatch(r"[A-Za-z0-9._-]{1,32}", key_id)
                or not isinstance(secret, bytes)
                or len(secret) < 32
            ):
                raise ValueError("receipt_key_ring_entry_invalid")
        if self.active_key_id not in self.keys:
            raise ValueError("receipt_active_key_missing")

    @property
    def active_secret(self) -> bytes:
        return self.keys[self.active_key_id]

    def verification_secret(self, key_id: str) -> bytes | None:
        return self.keys.get(key_id)


def load_receipt_key_ring_from_env(environ: Mapping[str, str] | None = None) -> HMACSigningKeyRing | None:
    """Load base64url-encoded secrets from process env populated by a secret manager."""
    env = os.environ if environ is None else environ
    active_id = env.get("FAHMYAR_RECEIPT_ACTIVE_KEY_ID", "").strip()
    raw_keys = env.get("FAHMYAR_RECEIPT_KEYS_JSON", "").strip()
    if not active_id and not raw_keys:
        return None
    if not active_id or not raw_keys or len(raw_keys) > 16384:
        raise ValueError("receipt_key_ring_configuration_invalid")
    try:
        encoded = json.loads(raw_keys)
        if not isinstance(encoded, dict) or not 1 <= len(encoded) <= 4:
            raise ValueError("receipt_key_ring_configuration_invalid")
        decoded: dict[str, bytes] = {}
        for key_id, value in encoded.items():
            if not isinstance(value, str) or len(value) > 256:
                raise ValueError("receipt_key_ring_configuration_invalid")
            decoded[key_id] = base64.b64decode(
                value.encode("ascii"), altchars=b"-_", validate=True
            )
        return HMACSigningKeyRing(active_key_id=active_id, keys=decoded)
    except (ValueError, TypeError, UnicodeEncodeError, json.JSONDecodeError) as exc:
        raise ValueError("receipt_key_ring_configuration_invalid") from exc


@dataclass(frozen=True)
class ConsentContext:
    principal_id: str
    session_id: str
    content_sha256: str
    destination: str
    provider_id: str
    model: str
    purpose: str
    data_fields: tuple[str, ...]


@dataclass(frozen=True)
class ReceiptDecision:
    authorized: bool
    reason: str
    principal_id: str | None = None


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _validate_context(context: ConsentContext) -> None:
    if not context.principal_id or len(context.principal_id) > 160:
        raise ValueError("invalid_principal")
    if not context.session_id or len(context.session_id) > 160:
        raise ValueError("invalid_session")
    if not re.fullmatch(r"[a-f0-9]{64}", context.content_sha256):
        raise ValueError("invalid_content_digest")
    if not isinstance(context.destination, str) or not context.destination.startswith("https://"):
        raise ValueError("destination_must_be_https")
    if not context.provider_id or len(context.provider_id) > 120:
        raise ValueError("invalid_provider_id")
    if not context.model or len(context.model) > 120:
        raise ValueError("invalid_model")
    if not context.purpose or len(context.purpose) > 160:
        raise ValueError("invalid_purpose")
    if not context.data_fields or any(field not in _ALLOWED_FIELDS for field in context.data_fields):
        raise ValueError("unapproved_data_field")


def issue_consent_receipt(
    context: ConsentContext, secret: bytes, now: int | None = None, ttl_seconds: int = 180
) -> str:
    """Issue a signed receipt after the UI has recorded explicit user approval."""
    _validate_context(context)
    key_ring = secret if isinstance(secret, HMACSigningKeyRing) else None
    signing_secret = key_ring.active_secret if key_ring is not None else secret
    if not isinstance(signing_secret, bytes) or len(signing_secret) < 32:
        raise ValueError("receipt_signing_secret_must_be_32_bytes")
    if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= _MAX_TTL_SECONDS:
        raise ValueError("receipt_ttl_out_of_range")
    issued = int(time.time()) if now is None else int(now)
    claims = {
        "version": 2 if key_ring is not None else 1,
        **({"kid": key_ring.active_key_id} if key_ring is not None else {}),
        **asdict(context),
        "data_fields": sorted(set(context.data_fields)),
        "issued_at": issued,
        "expires_at": issued + ttl_seconds,
        "nonce": secrets.token_urlsafe(24),
    }
    payload = json.dumps(claims, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    signature = hmac.new(signing_secret, payload, hashlib.sha256).digest()
    return _b64(payload) + "." + _b64(signature)


def verify_and_consume_consent_receipt(
    token: str,
    expected: ConsentContext,
    secret: bytes,
    store: AtomicNonceStore,
    now: int | None = None,
) -> ReceiptDecision:
    """Verify signature, expiry, full request binding, then atomically consume nonce."""
    try:
        _validate_context(expected)
    except ValueError:
        return ReceiptDecision(False, "expected_context_invalid")
    secret_valid = (
        isinstance(secret, HMACSigningKeyRing)
        or (isinstance(secret, bytes) and len(secret) >= 32)
    )
    if not secret_valid or not isinstance(token, str) or len(token) > 8192:
        return ReceiptDecision(False, "receipt_or_secret_invalid")
    try:
        encoded_payload, encoded_signature = token.split(".", 1)
        payload, signature = _unb64(encoded_payload), _unb64(encoded_signature)
        claims = json.loads(payload.decode("utf-8"))
        version = claims.get("version")
        if isinstance(secret, HMACSigningKeyRing):
            if version != 2:
                return ReceiptDecision(False, "receipt_key_version_unsupported")
            key_id = claims.get("kid")
            if not isinstance(key_id, str):
                return ReceiptDecision(False, "receipt_key_id_invalid")
            verification_key = secret.verification_secret(key_id)
            if verification_key is None:
                return ReceiptDecision(False, "receipt_key_id_unknown")
        else:
            if version != 1:
                return ReceiptDecision(False, "receipt_key_version_unsupported")
            verification_key = secret
        expected_signature = hmac.new(verification_key, payload, hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected_signature):
            return ReceiptDecision(False, "receipt_signature_invalid")
    except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError):
        return ReceiptDecision(False, "receipt_format_invalid")

    issued = claims.get("issued_at")
    expires = claims.get("expires_at")
    current = int(time.time()) if now is None else int(now)
    if type(issued) is not int or type(expires) is not int:
        return ReceiptDecision(False, "receipt_time_invalid")
    if issued > current or expires <= current or expires - issued > _MAX_TTL_SECONDS:
        return ReceiptDecision(False, "receipt_expired_or_time_invalid")
    expected_claims = asdict(expected)
    expected_claims["data_fields"] = sorted(set(expected.data_fields))
    for key, value in expected_claims.items():
        claim_value = claims.get(key)
        if key == "data_fields":
            claim_value = sorted(claim_value) if isinstance(claim_value, list) else claim_value
        if claim_value != value:
            return ReceiptDecision(False, "receipt_request_binding_mismatch")
    nonce = claims.get("nonce")
    if not isinstance(nonce, str) or len(nonce) < 20:
        return ReceiptDecision(False, "receipt_nonce_invalid")
    try:
        consumed = store.consume_receipt_once(nonce, expires, current)
    except Exception:
        return ReceiptDecision(False, "atomic_nonce_store_unavailable")
    if not consumed:
        return ReceiptDecision(False, "receipt_replayed_or_expired")
    return ReceiptDecision(True, "authorized", expected.principal_id)
