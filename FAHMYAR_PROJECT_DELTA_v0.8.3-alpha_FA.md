# Project Delta — FAHMYAR 0.8.3-alpha

## Parent
- Parent source: `FAHMYAR_CORE_MVP_v0.8.2-alpha(1).zip`
- Product version: `0.8.3-alpha`

## Implemented in this release
1. Bounded JSON file import: 24 KiB max; plain object root; depth/node/array/object-key/string limits; prototype-sensitive keys rejected; non-finite JSON numbers rejected.
2. Numeric CSV import: one column only, max 500 values, Persian/Arabic digit normalization, finite magnitude bound; maps only to `statistics.describe`.
3. Local preview, explicit transfer to the structured form, and a separate explicit Solve action. No automatic request/file upload.
4. Chat request cancellation and latest-turn token; stale proposals disabled; output from an older request cannot overwrite a newer turn; failed text restored; DOM chat transcript bounded at 40 messages.
5. Manifest verifier checks each listed file's SHA-256 and byte length, rejects unsafe and duplicate paths.
6. Isolated Windows PowerShell validation script; it creates `.venv-verify` and installs only into that venv.

## Verification evidence
- Python tests: 495 passed, 0 failed in the current interpreter.
- Node input import tests: 8 passed, 0 failed.
- `node --check` for application and import module: PASS.
- `compileall`: PASS.
- web asset parity: 4/4 byte-identical.

## Not completed / blockers
- Current environment FastAPI 0.128.2 and Pydantic 2.13.5 are below the configured security floors 0.163.2 and 2.14.2.
- No DNS/network to PyPI from build container; no upgraded dependency stack or clean-room install was run.
- `pip-audit`, full hash-locked transitive dependency lock, wheel smoke against fixed dependencies, actual Windows PowerShell execution, browser E2E, assistive technology/mobile visual review: NOT_RUN.
- Project license/IP remains NOT_SET; no provider or Cloud deployment enabled.
- G0 PARTIAL/UNKNOWN; G1 PARTIAL; G2 NOT_RUN; G3 BLOCKED; G4 NOT_RUN. `D:USR-003` and `OPEN-INCONSISTENCY-01` remain BLOCKED.
