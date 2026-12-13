#!/usr/bin/env python3
"""Verify the release SHA-256/size manifest without modifying project files."""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ENTRY_RE = re.compile(r"^([0-9a-fA-F]{64})\s+(\d+)\s{2}(.+?)\s*$")

@dataclass(frozen=True)
class ManifestResult:
    checked: int
    errors: tuple[str, ...]
    version: str | None

    @property
    def ok(self) -> bool:
        return not self.errors


def verify_manifest(root: Path, manifest: Path | None = None) -> ManifestResult:
    root = root.resolve()
    manifest = (manifest or (root / "PACKAGE_SHA256_MANIFEST.txt")).resolve()
    errors: list[str] = []
    checked = 0
    version: str | None = None

    try:
        manifest.relative_to(root)
    except ValueError:
        return ManifestResult(0, ("manifest_path_outside_release_root",), None)
    if not manifest.is_file():
        return ManifestResult(0, ("manifest_file_missing",), None)

    seen: set[str] = set()
    try:
        lines = manifest.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        return ManifestResult(0, (f"manifest_unreadable:{type(exc).__name__}",), None)

    for line_no, line in enumerate(lines, start=1):
        if line.startswith("Version:"):
            version = line.partition(":")[2].strip() or None
            continue
        match = ENTRY_RE.match(line)
        if not match:
            # Header, explanatory text, and blank lines are expected.
            if line and line_no > 6:
                errors.append(f"line_{line_no}:malformed_manifest_entry")
            continue

        expected_hash, expected_size_text, rel_text = match.groups()
        if "\\" in rel_text:
            errors.append(f"line_{line_no}:non_posix_path")
            continue
        rel = PurePosixPath(rel_text)
        if rel.is_absolute() or any(part in {"", ".", ".."} for part in rel.parts):
            errors.append(f"line_{line_no}:unsafe_relative_path")
            continue
        key = rel.as_posix()
        if key in seen:
            errors.append(f"line_{line_no}:duplicate_path:{key}")
            continue
        seen.add(key)
        path = root.joinpath(*rel.parts)
        try:
            resolved = path.resolve(strict=True)
            resolved.relative_to(root)
        except (OSError, ValueError):
            errors.append(f"line_{line_no}:missing_or_escaping_file:{key}")
            continue
        if not resolved.is_file() or path.is_symlink():
            errors.append(f"line_{line_no}:not_regular_file:{key}")
            continue
        try:
            raw = resolved.read_bytes()
        except OSError as exc:
            errors.append(f"line_{line_no}:read_error:{key}:{type(exc).__name__}")
            continue
        expected_size = int(expected_size_text)
        if len(raw) != expected_size:
            errors.append(f"line_{line_no}:size_mismatch:{key}:{len(raw)}!={expected_size}")
            continue
        actual_hash = hashlib.sha256(raw).hexdigest()
        if actual_hash.lower() != expected_hash.lower():
            errors.append(f"line_{line_no}:sha256_mismatch:{key}")
            continue
        checked += 1

    if checked == 0:
        errors.append("manifest_contains_no_valid_entries")
    return ManifestResult(checked, tuple(errors), version)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--manifest", type=Path, default=None)
    args = parser.parse_args(argv)
    result = verify_manifest(args.root, args.manifest)
    print(f"MANIFEST_VERSION={result.version or 'UNKNOWN'}")
    print(f"MANIFEST_ENTRIES_VERIFIED={result.checked}")
    print(f"MANIFEST_ERRORS={len(result.errors)}")
    for error in result.errors:
        print(f"ERROR={error}")
    print(f"MANIFEST_STATUS={'PASS' if result.ok else 'FAIL'}")
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
