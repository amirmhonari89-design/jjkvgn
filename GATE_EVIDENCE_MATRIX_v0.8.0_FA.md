# Gate Evidence Matrix — Fahmyar 0.8.0-alpha

| Gate | Status | Current evidence | Remaining closure evidence |
|---|---|---|---|
| G0 — scope and official rules | `PARTIAL/UNKNOWN` | Current-year notices are visible through secondary/reposted sources; no primary official specialist programming/AI rubric authenticated. Zero-mandatory-cost deployment path not verified. | Obtain official specialist rule PDF/direct official portal; record version/date/issuer; map every rule to artifact; prove cost and eligibility constraints. |
| G1 — correctness | `PARTIAL` | 462 tests; 126 field-name contracts; 262 planner checks; B/C 2,080, D 10,000, E 1,690, learning 5,000 selected independent checks; TASK-010 frozen corpus 181/181 V12. | Complete field value types/ranges/semantics; operation-by-operation independent oracles, adversarial fuzz/resource bounds, external code review; disclose untested branches. |
| G2 — generalization and educational impact | `NOT_RUN` | Blind-split fixture shows only structural disjointness (`PASS_STRUCTURE_ONLY`). | Independent custodian, true blind holdout, preregistered protocol/baselines, consent, classroom study, analysis of learning outcomes. |
| G3 — Cloud/privacy/operations | `BLOCKED` | App is locally testable; persistence disabled; security headers/body cap; preflight accurately identifies dependency-floor failure. | Patched dependencies and vulnerability DB scan; Cloud host/region/retention/logging; TLS/HSTS, auth, rate limit, process isolation, abuse controls, rollback, data deletion; prove zero mandatory cost. |
| G4 — independent competition readiness | `NOT_RUN` | Reproducible source/ZIP/Wheel evidence, student defense guide exists. | Project license/IP decision, two independent hash-locked audits, artifact provenance/signature, verified festival rubric, student-led live demo and defense. |

## Exact current evidence results

- pytest source: 462 passed / 0 failed.
- extracted ZIP: 462 passed / 0 failed.
- API smoke: 14/14.
- Wheel target smoke: 6/6 with `--no-deps`, shared environment; clean-room dependency install not tested.
- operation contract registry: 126/126.
- planner audit: 262/262.
- B/C: 2,080 checks, zero mismatch; D: 10,000, zero; E: 1,690, zero; learning: 5,000 cases / 10,000 fingerprints, zero within audited scope.
- TASK-010: 181 records / 2,634 comparisons / 0 mismatch; V12 solution 181/181; first-error 181/181; R6 70/70.
- Evidence coverage 110/111 remains `PARTIAL`; annotation changes 0.

## Explicit unresolved items

`D:USR-003` and `OPEN-INCONSISTENCY-01` are not adjudicated. No label changes are authorized. Dependency database scan and patched runtime tests remain `NOT_RUN`. No Cloud deploy, public release, paid account or external model handoff was performed.
