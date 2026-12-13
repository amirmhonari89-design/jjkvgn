#!/usr/bin/env python3
"""Verify root web assets and packaged API assets are byte-identical."""
from __future__ import annotations
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAIRS = (
    (ROOT / "web" / "app.js", ROOT / "fahmyar_core" / "assets" / "web" / "app.js"),
    (ROOT / "web" / "index.html", ROOT / "fahmyar_core" / "assets" / "web" / "index.html"),
    (ROOT / "web" / "style.css", ROOT / "fahmyar_core" / "assets" / "web" / "style.css"),
    (ROOT / "web" / "input_import.js", ROOT / "fahmyar_core" / "assets" / "web" / "input_import.js"),
)

def main() -> int:
    failures = []
    for source, packaged in PAIRS:
        if not source.is_file() or not packaged.is_file():
            failures.append({"source": str(source), "packaged": str(packaged), "status": "MISSING"})
            continue
        left, right = source.read_bytes(), packaged.read_bytes()
        match = left == right
        print(f"{'PASS' if match else 'FAIL'} {source.name} source_sha256={hashlib.sha256(left).hexdigest()} package_sha256={hashlib.sha256(right).hexdigest()}")
        if not match:
            failures.append({"source": str(source), "packaged": str(packaged), "status": "MISMATCH"})
    print(f"ASSET_PARITY={'PASS' if not failures else 'FAIL'} checks={len(PAIRS)} failures={len(failures)}")
    return 0 if not failures else 1

if __name__ == "__main__":
    raise SystemExit(main())
