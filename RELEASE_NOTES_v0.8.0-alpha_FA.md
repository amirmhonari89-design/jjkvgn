# Release Notes — Fahmyar Core 0.8.0-alpha

## Added
- Operation-specific required/optional field-name contract for all 126 operations.
- Fail-closed planner preview on missing required and unknown fields.
- Source SHA-256 integrity verification for generated contracts.
- Relation/list expression summaries in bounded Math IR Preview.
- Runtime preflight for patched FastAPI and Pydantic minimum versions.
- Contract-aware planner audit with 262 checks.
- Product version exposed separately in `/api/health`.
- Repeatable local API smoke script and evidence report (14/14).

## Changed
- Product version: 0.8.0-alpha.
- Planner: 0.2.0; Math IR Preview: 1.1.
- Dependency minimums: FastAPI >=0.163.2; Pydantic >=2.14.2.

## Not changed
- 126 mathematical operations and five synthetic learning skills.
- Mathematical solver implementation; engine version remains 0.5.0-alpha.
- Frozen TASK-010 labels; no annotation changed.

## Verification
- 462 tests passed after the final health endpoint change.
- API smoke: 14/14; wheel target installation smoke: 6/6 with dependencies intentionally not upgraded in this offline environment.
- 262 planner-contract audit checks passed.
- B/C 2,080; D 10,000; E 1,690 independent-oracle checks; zero reported mismatches within audited scope.
- Learning oracle: 5,000 synthetic cases, 10,000 fingerprints, zero mismatch.
- TASK-010: 181 records, 2,634 field comparisons, zero mismatch; R6 70/70; evidence coverage remains PARTIAL 110/111.

## Release blockers
- Current interpreter still has FastAPI 0.128.2 and Pydantic 2.13.5; preflight correctly reports FAIL.
- Network/package-index unavailable; patched dependencies were not installed or tested.
- Vulnerability database scan, locked hashes, clean-room installation and signing remain NOT_RUN.
- Cloud, official festival rules, project license, blind evaluation and human adjudication remain open.

**Release decision: PARTIAL_INTERNAL_ALPHA only.**