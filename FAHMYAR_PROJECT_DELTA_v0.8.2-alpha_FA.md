# Project Delta — Fahmyar 0.8.2-alpha

## Parent
- Parent source: `FAHMYAR_CORE_MVP_v0.8.1-alpha.zip`
- Parent source SHA-256: `19d4e203fc64d58da5da0e5d3ca1ab3d142ba779e9dfa0369330cd1851401b65`
- Product package: `0.8.2-alpha`

## Added source
1. `typed_ir.py`: typed model plus JSON Schema and semantic/reference validation.
2. `conversation.py`: Persian deterministic templates, proposal fingerprint, confirmation flow, proposal-to-data binding and orchestration.
3. `verification.py`: separate symbolic residual/solution-set verifiers for seven supported chat operations.
4. `provider_gateway.py`: fail-closed consent policy; no provider registry or network transport.
5. API endpoints: `/api/chat/capabilities`, `/api/chat/propose`, `/api/chat/execute`, `/api/ai/provider-status`.
6. UI chat panel, safe DOM rendering, ephemeral proposal, confirm flow; root `web/` mirrored to package assets.
7. New unit and API integration tests.

## Compatibility
- Existing 126-operation registry and source-hash inputs remain unchanged.
- Existing solver operations, legacy analysis endpoint and five learning skills preserved.
- Existing operation field contracts remain untouched.

## Verification boundary
- A verifier PASS confirms only the listed operation/result relation within the bounded parser and SymPy semantics. It is not a general proof system or an independent external oracle.
- Chat natural-language templates cover equations, simplify, derivative and indefinite integral only.
- Other operations remain accessible through structured workbench; chat does not release unverified answers.

## Gate/status preservation
- G0 `PARTIAL/UNKNOWN`; G1 `PARTIAL`; G2 `NOT_RUN`; G3 `BLOCKED`; G4 `NOT_RUN`.
- Project license `NOT_SET`.
- Cloud/provider deployment `NOT_RUN/BLOCKED`.
- `D:USR-003` and `OPEN-INCONSISTENCY-01` remain `BLOCKED`; no adjudication was performed.
