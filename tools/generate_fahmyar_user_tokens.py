#!/usr/bin/env python3
"""Generate high-entropy per-user Basic Auth tokens for FAHMYAR (offline)."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import secrets


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("principals", nargs="+", help="opaque IDs such as student_01; do not use names or personal data")
    args = parser.parse_args()
    if len(args.principals) > 256 or len(set(args.principals)) != len(args.principals):
        parser.error("provide 1-256 unique principal IDs")
    if any(not re.fullmatch(r"[A-Za-z0-9_.-]{3,64}", item) for item in args.principals):
        parser.error("principal IDs must be 3-64 ASCII letters, digits, dot, underscore or hyphen")
    hashes = {}
    credentials = []
    for principal in args.principals:
        token = secrets.token_urlsafe(32)
        hashes[principal] = hashlib.sha256(token.encode("utf-8")).hexdigest()
        credentials.append((principal, token))
    print("FAHMYAR_USER_TOKENS_JSON=" + json.dumps(hashes, separators=(",", ":")))
    print()
    print("Give each user only their own username/token pair. Do not share the token map with end users.")
    for principal, token in credentials:
        print()
        print(f"USERNAME={principal}")
        print(f"PASSWORD={token}")
    print()
    print("Store FAHMYAR_USER_TOKENS_JSON only in the server's secret environment configuration.")
    print("The generated plaintext tokens are not saved to disk by this tool.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
