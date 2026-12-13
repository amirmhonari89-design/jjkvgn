#!/usr/bin/env python3
"""Audit a development/holdout split without revealing case contents.

This utility verifies structural separation by template family and canonical
input fingerprint. A passing report is *not* proof that an assessor kept the
holdout blind; that requires external custody and an independently frozen run.
Only synthetic rows are accepted by default.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

REQUIRED = {"case_id", "template_family_id", "source_class", "input", "expected"}


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def load_cases(path: Path) -> tuple[list[dict[str, Any]], str]:
    if path.stat().st_size > 50 * 1024 * 1024:
        raise ValueError(f"{path.name}: file exceeds the 50 MiB audit limit")
    raw = path.read_bytes()
    obj = json.loads(raw.decode("utf-8"))
    cases = obj.get("cases") if isinstance(obj, dict) else obj
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"{path.name}: expected a non-empty case list")
    if len(cases) > 100_000:
        raise ValueError(f"{path.name}: too many cases")
    normalized: list[dict[str, Any]] = []
    for i, row in enumerate(cases):
        if not isinstance(row, dict) or set(row) != REQUIRED:
            raise ValueError(f"{path.name}: case {i} does not satisfy the strict schema")
        if row["source_class"] != "synthetic":
            raise ValueError(f"{path.name}: only synthetic rows are permitted by this audit tool")
        for key in ("case_id", "template_family_id"):
            if not isinstance(row[key], str) or not row[key] or len(row[key]) > 120:
                raise ValueError(f"{path.name}: invalid {key} in case {i}")
        # Inputs and expected labels are fingerprints only; raw content is not
        # copied to the report and must not contain executable instructions.
        input_bytes = canonical(row["input"])
        expected_bytes = canonical(row["expected"])
        if len(input_bytes) > 32768 or len(expected_bytes) > 32768:
            raise ValueError(f"{path.name}: case {i} input/expected exceeds 32 KiB")
        input_hash = sha256_bytes(input_bytes)
        expected_hash = sha256_bytes(expected_bytes)
        normalized.append({
            "case_id": row["case_id"],
            "template_family_id": row["template_family_id"],
            "input_sha256": input_hash,
            "expected_sha256": expected_hash,
        })
    return normalized, sha256_bytes(raw)


def audit_split(development: list[dict[str, Any]], holdout: list[dict[str, Any]], dev_file_hash: str, holdout_file_hash: str) -> dict[str, Any]:
    dev_ids = {row["case_id"] for row in development}
    hold_ids = {row["case_id"] for row in holdout}
    dev_families = {row["template_family_id"] for row in development}
    hold_families = {row["template_family_id"] for row in holdout}
    dev_inputs = {row["input_sha256"] for row in development}
    hold_inputs = {row["input_sha256"] for row in holdout}
    overlaps = {
        "case_ids": sorted(dev_ids & hold_ids),
        "template_families": sorted(dev_families & hold_families),
        "canonical_inputs": sorted(dev_inputs & hold_inputs),
    }
    duplicate_dev_ids = len(dev_ids) != len(development)
    duplicate_hold_ids = len(hold_ids) != len(holdout)
    duplicate_dev_inputs = len(dev_inputs) != len(development)
    duplicate_hold_inputs = len(hold_inputs) != len(holdout)
    structurally_disjoint = (
        not any(overlaps.values()) and not duplicate_dev_ids and not duplicate_hold_ids
        and not duplicate_dev_inputs and not duplicate_hold_inputs
    )
    return {
        "audit_id": "FAHMYAR-BLIND-SPLIT-STRUCTURE-v1",
        "status": "PASS_STRUCTURE_ONLY" if structurally_disjoint else "FAIL",
        "source_scope": "declared_synthetic_only; declaration_not_independently_verified",
        "development_count": len(development),
        "holdout_count": len(holdout),
        "development_file_sha256": dev_file_hash,
        "holdout_file_sha256": holdout_file_hash,
        "development_case_set_sha256": sha256_bytes(canonical(sorted(dev_ids))),
        "holdout_case_set_sha256": sha256_bytes(canonical(sorted(hold_ids))),
        "overlaps": overlaps,
        "duplicate_records": {
            "case_ids": {"development": duplicate_dev_ids, "holdout": duplicate_hold_ids},
            "canonical_inputs": {"development": duplicate_dev_inputs, "holdout": duplicate_hold_inputs},
        },
        "blindness_status": "NOT_VERIFIABLE_FROM_FILES",
        "independent_custody_status": "NOT_RUN",
        "limitations": [
            "این ابزار فقط جدایی ساختاری شناسه، خانوادهٔ قالب و ورودی canonical را بررسی می‌کند؛ synthetic بودن نیز خوداظهاری فایل است.",
            "کورماندن واقعی نیازمند نگهداری holdout توسط ارزیاب مستقل و ثبت freeze قبل از اجرا است.",
            "این گزارش به‌تنهایی G2 را PASS نمی‌کند و هیچ دادهٔ کاربر را ارزیابی نمی‌کند.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", required=True, type=Path)
    parser.add_argument("--holdout", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        development, dev_hash = load_cases(args.development)
        holdout, hold_hash = load_cases(args.holdout)
        report = audit_split(development, holdout, dev_hash, hold_hash)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"AUDIT_ERROR: {type(exc).__name__}: {exc}")
        return 2
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("status", "development_count", "holdout_count", "overlaps", "blindness_status", "independent_custody_status")}, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS_STRUCTURE_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
