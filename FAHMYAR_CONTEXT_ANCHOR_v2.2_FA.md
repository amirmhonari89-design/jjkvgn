# Fahmyar Continuity Anchor — v2.2

**Date:** 2026-12-09  
**Current candidate:** `FAHMYAR_CORE_MVP_v0.8.0-alpha`  
**Status:** `PARTIAL_INTERNAL_ALPHA`  
**Selected effort:** E3  
**Setting status:** NOT_OBSERVABLE  
**Execution mode:** CODE_EXECUTED; no deployment.

## Immutable constraints

- Mandatory spend zero; product runtime Cloud-only.
- Privacy/data minimization; no external model/data transfer without explicit per-operation approval.
- Original master catalog v2.0 remains immutable; maintain deltas only.
- `D:USR-003` and `OPEN-INCONSISTENCY-01` are unresolved and must not be changed without human adjudication.
- MER v3.0 is a textual rubric, not true RL/reward optimization.
- Do not claim final, deployed or competition-approved before evidence-based G0–G4 PASS.

## Current scope

126 math operations: B64, C28, D19, E14, F1; five synthetic learning skills. Solver engine source is unchanged from v0.7; engine version remains 0.5.0-alpha.

## v0.8 changes

- Planner 0.2.0 / Math IR preview 1.1.
- Versioned required/optional field-name contracts for 126 operations. 125 captured from `_keys` guards before data access; one Phase-F inline precondition transcribed from source.
- Missing required and unknown fields rejected. `FIELD_SET_PASS` means field-name matching only; value type/range/semantic validation is NOT_RUN.
- SHA-256 source drift check on contract registry; relation/list previews; no solver/verifier execution.
- Preflight now enforces FastAPI >=0.163.2 and Pydantic >=2.14.2 minimums.

## Evidence from this run

- Pytest: 462/462 passed in current interpreter after health now exposes product_version.
- Local API smoke: 14/14; wheel installed into isolated target directory (`--no-deps`) and 6/6 smoke checks passed using existing shared dependencies.
- Contract registry: 126/126; generator `--check` pass.
- Planner audit: 262/262.
- Independent oracles: B/C 2,080; D 10,000; E 1,690; zero mismatches in stated scope.
- Learning oracle: 5,000 cases / 10,000 fingerprints, zero mismatches.
- TASK-010: 181 records, 2,634 comparisons, zero mismatches; V12 181/181; R6 70/70. Evidence coverage remains PARTIAL 110/111; annotation_changes=0.

## Release blockers

- Environment currently contains FastAPI 0.128.2 and Pydantic 2.13.5, below project floors. Preflight reports FAIL.
- DNS/PyPI unavailable; patched dependencies were not installed or tested.
- Vulnerability DB scan, lockfile hashes, clean-room install and signing NOT_RUN.
- Official festival source not authenticated; G0 PARTIAL/UNKNOWN.
- G1 PARTIAL; G2 NOT_RUN; G3 BLOCKED; G4 NOT_RUN.
- Project license NOT_SET. Cloud host/region/log retention/cost/abuse/security review BLOCKED.
- Human adjudication for `D:USR-003` / `OPEN-INCONSISTENCY-01` required.
- Blind custodian, educational study and student defense NOT_RUN.

## Immediate next authorized local tasks

1. Build v0.8 package and exact internal manifest; extracted-ZIP verification remains the final packaging step.
2. Re-run planner audit and independent oracles after any source change.
3. Generate a verifiable dependency lock only when package index is available; don't fabricate hashes.
4. Patched dependency runtime, vulnerability database scan, clean-room dependency resolution and signed provenance remain NOT_RUN.
5. Never deploy or send private data externally without explicit approvals tied to provider/region/args.

**Important:** this anchor is a project continuity file, not a change to account Memory.
