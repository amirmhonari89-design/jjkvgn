# Project Delta — Fahmyar 0.8.1-alpha

## Parent baseline

- Parent candidate: `FAHMYAR_CORE_MVP_v0.8.0-alpha`.
- Product math operation implementations remain unchanged; 126 bounded operations stay in scope.
- Master catalog v2.0 remains immutable; new release/handoff work is recorded in `FAHMYAR_CATALOG_DELTA_v2.3.csv`.

## Source and tooling delta

1. `tools/extract_operation_contracts.py` now adds the repository root to `sys.path`, so a clean uninstalled checkout can run the contract registry check.
2. `tools/api_smoke_0_8.py` now uses the same root bootstrap.
3. API preflight smoke expectation is calculated from the actual FastAPI/Pydantic versions against the declared minimums. The test now succeeds when patched dependencies are installed and detects the current old build versions as FAIL.
4. `RELEASE_NOTES_v0.8.1-alpha_FA.md`, release evidence, pre-laptop readiness, Gate matrix and continuity anchor v2.4 added.
5. Windows handoff includes PowerShell preflight, hash-verified extraction/venv/install, regression verification, loopback-only preview and optional dependency audit scripts.
6. No math solver implementation or operation registry entry changed. All five compared solver source modules are byte-identical to v0.8.0; see `reports/PHASE_D_CARRY_FORWARD_v0.8.1-alpha.json`.

## Verified on final code ZIP

- ZIP CRC PASS; package manifest 301/301 verified.
- Extracted ZIP pytest: 462 passed / 0 failed.
- Node syntax and Python compileall PASS.
- operation contracts 126/126; Planner 262/262; API smoke 14/14.
- B/C oracle 2,080; E 1,690; synthetic learning 5,000; zero mismatch within scope.
- TASK-010 181 records / 2,634 comparisons / zero mismatch; R6 structural 70/70.
- Wheel built offline from local source and installed with `--no-deps` into a separate target; 8/8 route/arithmetic smoke checks. This reuses current FastAPI/Pydantic and is not clean-room dependency proof.

## Open limitations

- Current builder environment FastAPI 0.128.2 and Pydantic 2.13.5 are below project minimums. Patched install from official PyPI failed due DNS/network limitations. Preflight FAIL is expected here.
- PowerShell scripts were not executed in this Linux builder because Windows PowerShell/PowerShell runtime is not installed; they require first execution on the laptop.
- `pip-audit`/OSV scan, dependency hash-lock, clean-room patched runtime, signing and deployment remain NOT_RUN/BLOCKED.
- Phase D 10k fresh v0.8.1 rerun is NOT_RUN_RESOURCE_LIMIT; previous result only carried forward because solver sources are byte-identical.
- G0 `PARTIAL/UNKNOWN`, G1 `PARTIAL`, G2 `NOT_RUN`, G3 `BLOCKED`, G4 `NOT_RUN`.
- License/IP, official festival specialist rubric, human adjudication, blind custody, educational study, independent reviews and student defense remain open.

No public release, paid account, deployment, private-data handoff or external model run was made.
