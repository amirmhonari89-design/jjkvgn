from __future__ import annotations

import hashlib
from pathlib import Path

from tools.verify_package_manifest import verify_manifest


def _write_manifest(root: Path, rows: list[tuple[str, str]]) -> None:
    lines = [
        "FAHMYAR CORE MVP — PACKAGE CONTENT SHA-256 MANIFEST",
        "Version: test",
        "Generated: 2026-12-10",
        "Hash: SHA-256 over exact file bytes; UTF-8 paths, forward slashes.",
        "This manifest does not hash itself.",
        "",
    ]
    for rel, raw in rows:
        blob = raw.encode("utf-8")
        lines.append(f"{hashlib.sha256(blob).hexdigest()}  {len(blob):>10}  {rel}")
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(blob)
    (root / "PACKAGE_SHA256_MANIFEST.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_manifest_verifies_sha256_and_byte_size(tmp_path):
    _write_manifest(tmp_path, [("docs/readme.txt", "سلام"), ("fahmyar_core/api.py", "print(1)\n")])
    result = verify_manifest(tmp_path)
    assert result.ok
    assert result.checked == 2
    assert result.version == "test"


def test_manifest_detects_mutated_file(tmp_path):
    _write_manifest(tmp_path, [("data.json", "{}")])
    (tmp_path / "data.json").write_text("[]", encoding="utf-8")
    result = verify_manifest(tmp_path)
    assert not result.ok
    assert any("size_mismatch" in issue or "sha256_mismatch" in issue for issue in result.errors)


def test_manifest_rejects_traversal_and_duplicate_paths(tmp_path):
    content = "ok"
    digest = hashlib.sha256(content.encode()).hexdigest()
    lines = [
        "FAHMYAR CORE MVP — PACKAGE CONTENT SHA-256 MANIFEST",
        "Version: test", "Generated: 2026-12-10", "Hash: SHA-256", "This manifest does not hash itself.", "",
        f"{digest}  {len(content):>10}  ../escape.txt",
        f"{digest}  {len(content):>10}  safe.txt",
        f"{digest}  {len(content):>10}  safe.txt",
    ]
    (tmp_path / "safe.txt").write_text(content, encoding="utf-8")
    (tmp_path / "PACKAGE_SHA256_MANIFEST.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = verify_manifest(tmp_path)
    assert not result.ok
    assert any("unsafe_relative_path" in issue for issue in result.errors)
    assert any("duplicate_path" in issue for issue in result.errors)
