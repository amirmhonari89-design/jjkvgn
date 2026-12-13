#!/usr/bin/env python3
"""Build the SHA-256/size manifest for the release tree, excluding itself/caches."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "PACKAGE_SHA256_MANIFEST.txt"
EXCLUDED_DIRS = {
    ".git", ".pytest_cache", "__pycache__", ".venv", ".venv-verify", "build", "fahmyar_core.egg-info", "backups",
}


def main() -> int:
    rows = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path == MANIFEST or path.name == ".fahmyar_multimodal_core_1.0.json":
            continue
        relative = path.relative_to(ROOT)
        if any(part in EXCLUDED_DIRS for part in relative.parts):
            continue
        if path.suffix in {".pyc", ".pyo"}:
            continue
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        rows.append((digest, len(raw), relative.as_posix()))

    project_text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    version_match = re.search(r'^version\s*=\s*"([^"]+)"', project_text, re.MULTILINE)
    version = version_match.group(1).replace("a0", "-alpha") if version_match else "UNKNOWN"
    lines = [
        "FAHMYAR CORE MVP — PACKAGE CONTENT SHA-256 MANIFEST",
        f"Version: {version}",
        "Generated: 2026-12-11",
        "Hash: SHA-256 over exact file bytes; UTF-8 paths, forward slashes.",
        "This manifest does not hash itself.",
        "",
    ]
    lines.extend(f"{digest}  {size:>10}  {path}" for digest, size, path in rows)
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Manifest entries: {len(rows)}")
    print(f"Manifest: {MANIFEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
