#!/usr/bin/env bash
set -euo pipefail
if [[ ! -d .venv ]]; then python3 -m venv .venv; fi
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn fahmyar_core.api:app --host 127.0.0.1 --port 8000
