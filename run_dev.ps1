$ErrorActionPreference = 'Stop'
if (-not (Test-Path '.venv')) {
    py -3 -m venv .venv
}
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn fahmyar_core.api:app --host 127.0.0.1 --port 8000
