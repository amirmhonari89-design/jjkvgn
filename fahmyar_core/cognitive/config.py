from __future__ import annotations

from dataclasses import dataclass
import os
from urllib.parse import urlparse


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _optional_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    return default if raw is None else _truthy(raw)


@dataclass(frozen=True)
class ProviderConfig:
    enabled: bool = False
    consent: bool = False
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    timeout_seconds: float = 30.0
    max_output_tokens: int = 1200
    thinking_enabled: bool = True
    reasoning_effort: str = "high"
    vision_enabled: bool = False
    zero_cost_verified: bool = False
    region_verified: bool = False
    data_policy_verified: bool = False
    terms_verified: bool = False

    @classmethod
    def from_env(cls) -> "ProviderConfig":
        try:
            timeout = float(os.getenv("FAHMYAR_LLM_TIMEOUT", "45"))
            output_tokens = int(os.getenv("FAHMYAR_LLM_MAX_OUTPUT_TOKENS", "1800"))
        except ValueError:
            timeout, output_tokens = 45.0, 1800
        model = os.getenv("FAHMYAR_LLM_MODEL", "").strip()
        deepseek_flash = "deepseek" in model.lower() and "flash" in model.lower()
        effort = os.getenv("FAHMYAR_LLM_REASONING_EFFORT", "high").strip().lower()
        if effort not in {"low", "high", "max"}:
            effort = "high"
        return cls(
            enabled=_truthy(os.getenv("FAHMYAR_LLM_ENABLED")),
            consent=_truthy(os.getenv("FAHMYAR_LLM_CONSENT")),
            base_url=os.getenv("FAHMYAR_LLM_BASE_URL", "").strip().rstrip("/"),
            api_key=os.getenv("FAHMYAR_LLM_API_KEY", "").strip(),
            model=model,
            timeout_seconds=max(5.0, min(timeout, 90.0)),
            max_output_tokens=max(128, min(output_tokens, 4096)),
            thinking_enabled=_optional_bool("FAHMYAR_LLM_THINKING_ENABLED", deepseek_flash),
            reasoning_effort=effort,
            vision_enabled=_optional_bool("FAHMYAR_LLM_VISION_ENABLED", False),
            zero_cost_verified=_truthy(os.getenv("FAHMYAR_LLM_ZERO_COST_VERIFIED")),
            region_verified=_truthy(os.getenv("FAHMYAR_LLM_REGION_VERIFIED")),
            data_policy_verified=_truthy(os.getenv("FAHMYAR_LLM_DATA_POLICY_VERIFIED")),
            terms_verified=_truthy(os.getenv("FAHMYAR_LLM_TERMS_VERIFIED")),
        )

    @property
    def destination_host(self) -> str:
        try:
            return (urlparse(self.base_url).hostname or "").lower()
        except ValueError:
            return ""

    @property
    def display_name(self) -> str:
        host = self.destination_host
        return host or "ارائه‌دهندهٔ تنظیم‌شده"

    def readiness(self) -> tuple[bool, str]:
        if not self.enabled:
            return False, "provider_disabled"
        if not self.consent:
            return False, "explicit_consent_required"
        if not self.zero_cost_verified:
            return False, "zero_mandatory_cost_not_verified"
        if not self.region_verified:
            return False, "processing_region_not_verified"
        if not self.data_policy_verified:
            return False, "data_handling_policy_not_verified"
        if not self.terms_verified:
            return False, "provider_terms_not_verified"
        if not (self.base_url and self.api_key and self.model):
            return False, "provider_configuration_incomplete"
        if len(self.base_url) > 512 or len(self.api_key) > 4096 or len(self.model) > 160:
            return False, "provider_configuration_too_long"
        if any(c in self.api_key for c in "\r\n"):
            return False, "invalid_api_key_format"
        try:
            parsed = urlparse(self.base_url)
            if parsed.scheme != "https" or not parsed.hostname:
                return False, "remote_provider_requires_https"
            if parsed.username or parsed.password:
                return False, "credentials_must_not_be_embedded_in_url"
            if parsed.query or parsed.fragment or parsed.params:
                return False, "provider_url_must_not_contain_query_or_fragment"
            _ = parsed.port
        except ValueError:
            return False, "provider_url_invalid"
        if any(c in self.model for c in "\r\n") or not self.model.strip():
            return False, "invalid_model_identifier"
        if any(ch.isspace() for ch in self.model):
            return False, "invalid_model_identifier"
        return True, "ready"
