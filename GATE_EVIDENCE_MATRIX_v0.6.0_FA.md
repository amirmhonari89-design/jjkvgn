# ماتریس شواهد Gate — فهم‌یار 0.6.0-alpha

| Gate | Claim | Evidence available | Missing evidence | Status |
|---|---|---|---|---|
| G0 | scope and official competition rules | secondary announcement of 13th festival/programming+AI axis and timeline | official specialized guideline PDF, exact rules, format/team/tool conditions, formal confirmation | `PARTIAL/UNKNOWN` |
| G0 | zero mandatory cost | local code has no paid API/LLM call | chosen host, quotas, card/payment requirement, operation under realistic use | `UNKNOWN` |
| G1 | finite math catalog | 126 operation metadata and schema; tests/oracles B–E | independent oracle coverage across every op and all pathological branches | `PARTIAL` |
| G1 | Phase F tutor correctness | 5,000 text-derived checks, 10,000 fingerprints, no mismatches | external independent reviewer, expanded edge/adversarial coverage, non-synthetic tasks | `PARTIAL` |
| G2 | family-disjoint holdout tooling | tool + 2/2 synthetic fixture demo | actual frozen private holdout, independent custody, blind execution, leakage audit | `NOT_RUN` |
| G2 | educational impact | no persistent student data | consented pre/post or controlled learning study, human teacher review | `NOT_RUN` |
| G3 | Cloud-only runtime | no local fallback design intent; local preflight exposes unknowns | provider deployment, region, retention, logs, TLS, auth, rate/abuse, quotas, isolation, rollback and zero-cost proof | `BLOCKED` |
| G4 | reproducible audit | local tests, manifests, reports | two independent hash-locked reviewers, signed attestations, license/IP review | `NOT_RUN` |
| G4 | student ownership | defense guide and mastery checklist prepared | live defense and demonstration of student-led modifications | `NOT_RUN` |
| A | legacy evidence/labels | 181 records, 2,634 field comparisons, V12 181/181, R6 70/70 | human adjudication of known one item | `PARTIAL`; D:USR-003 remains open |

## Status semantics

- `PASS`: criterion demonstrated by the required evidence.
- `FAIL`: evidence contradicts the criterion.
- `PARTIAL`: some but not all requirements are satisfied.
- `NOT_RUN`: not executed.
- `BLOCKED`: cannot proceed until a dependency/approval/host is provided.
- `UNKNOWN`: insufficient evidence to decide.
- `REJECTED`: candidate or action fails a hard constraint and is not accepted.

`PASS_WITHIN_AUDITED_SCOPE` is a report sublabel, not a Gate state.
