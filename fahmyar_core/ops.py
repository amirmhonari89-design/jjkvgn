"""Honest operational preflight: local facts separated from external gate evidence."""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as package_version
import re
from typing import Any


DEPENDENCY_SECURITY_FLOORS = {
    "fastapi": "0.163.2",
    "pydantic": "2.14.2",
}


def _version_tuple(value: str) -> tuple[int, ...] | None:
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", value)
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def _dependency_floor_report() -> dict[str, Any]:
    observed: dict[str, str | None] = {}
    statuses: dict[str, str] = {}
    for distribution, minimum in DEPENDENCY_SECURITY_FLOORS.items():
        try:
            current = package_version(distribution)
        except PackageNotFoundError:
            current = None
        observed[distribution] = current
        current_tuple = _version_tuple(current) if current else None
        minimum_tuple = _version_tuple(minimum)
        statuses[distribution] = (
            "PASS" if current_tuple is not None and minimum_tuple is not None and current_tuple >= minimum_tuple
            else "FAIL"
        )
    all_pass = all(status == "PASS" for status in statuses.values())
    return {
        "status": "PASS" if all_pass else "FAIL",
        "minimum_versions": DEPENDENCY_SECURITY_FLOORS.copy(),
        "observed_versions": observed,
        "per_package_status": statuses,
        "vulnerability_database_audit": "NOT_RUN",
        "note": "نسخه‌های حداقلی اصلاح‌شده برای advisories بررسی‌شده هستند؛ این کنترل جایگزین اسکن کامل پایگاه آسیب‌پذیری نیست.",
    }


def operational_preflight(
    *,
    operation_count: int,
    max_request_bytes: int,
    docs_enabled: bool,
    openapi_enabled: bool,
    persistence_configured: bool,
) -> dict[str, Any]:
    dependency_report = _dependency_floor_report()
    local_checks = {
        "closed_math_registry": "PASS" if operation_count > 0 else "FAIL",
        "request_body_limit": "PASS" if 0 < max_request_bytes <= 65536 else "FAIL",
        "interactive_api_docs_and_schema_disabled": "PASS" if not docs_enabled and not openapi_enabled else "FAIL",
        "application_persistence_disabled": "PASS" if not persistence_configured else "FAIL",
        "security_dependency_minimums": dependency_report["status"],
        "deployment_location_attested": "UNKNOWN",
    }
    external_checks = {
        "cloud_provider_and_region": "NOT_RUN",
        "tls_and_hsts_at_edge": "NOT_RUN",
        "host_rate_limits_and_abuse_controls": "NOT_RUN",
        "host_log_retention_and_data_deletion": "NOT_RUN",
        "zero_mandatory_cost_under_real_usage": "UNKNOWN",
        "official_festival_track_rules": "UNKNOWN",
        "independent_blind_evaluation": "NOT_RUN",
        "independent_human_review_and_student_defense": "NOT_RUN",
    }
    hard_local_failure = any(value == "FAIL" for value in local_checks.values())
    return {
        "preflight_id": "FAHMYAR-OPS-PREFLIGHT-v2",
        "overall_status": "FAIL" if hard_local_failure else "PARTIAL",
        "execution_mode": "server_process; deployment location not attested",
        "local_checks": local_checks,
        "dependency_security": dependency_report,
        "external_checks": external_checks,
        "known_limits": [
            "این endpoint فقط پیش‌نیازهای قابل‌مشاهدهٔ داخل برنامه را بررسی می‌کند.",
            "کنترل version floor جایگزین pip-audit/OSV scan و بازبینی انسانی dependencyها نیست.",
            "وضعیت میزبان، region، هزینه، TLS، logging و کنترل سوءاستفاده از داخل برنامه قابل اثبات نیست.",
            "هیچ فایل یا محتوای ارسالی کاربر در این preflight ذخیره یا بازگردانده نمی‌شود.",
        ],
    }
