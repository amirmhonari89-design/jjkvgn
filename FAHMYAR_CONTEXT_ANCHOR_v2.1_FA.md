# Fahmyar Continuity Anchor v2.1 — 2026-12-09

## مأموریت و قواعد ثابت

فهم‌یار: میزکار ریاضی فارسی، چنددامنه‌ای، دقیق، امن، قابل‌راستی‌آزمایی و آموزشی. ممنوع: ادعای AGI، پوشش تمام ریاضیات، universal correctness یا جشنواره/استقرار نهایی بدون مدرک.

- هزینهٔ اجباری: صفر.
- Runtime محصول: Cloud-only؛ local فقط توسعه/آزمون.
- حریم خصوصی/minimization؛ هیچ خروج داده به مدل/سرویس بیرونی بدون approval همان عملیات.
- `D:USR-003` و `OPEN-INCONSISTENCY-01` بدون adjudication انسانی تغییر نکنند.
- MER v3.0 یک textual rubric است، نه RL/reward model.
- عملیات جانبی حساس (deploy/account/payment/share/send/license/retention/region/data deletion) نیازمند approval صریح با پارامترهای دقیق است.

## Baseline و artifactها

- Parent `0.6.0-alpha` archive SHA-256: `cb946e348b6a0c19956f79afd5a73758a8b4ea5e762fcb76ff900a733b247ddf`.
- Parent wheel SHA-256: `5846a2f3f1340b39040b7b98835786557f6b163434066b2d15d5c04e3450189c`.
- New `0.7.0-alpha` source adds a Math IR Preview / Solver Planner, `/api/math/plan`, and UI preview panel.
- Final v0.7 wheel SHA-256: `3398eb8e087fa1d4154d1f7e5b20ffdc517ccdf34dc94d804a6d27e22d54855e` (124229 bytes).
- 126 mathematical operations unchanged: B64, C28, D19, E14, F1. Five synthetic tutor skills.

## v0.7 planner limits

`planner.py` v0.1.0, IR preview schema version 1.0. Deterministic rule mapping, no solver execution, no persistence, raw operand values not echoed. `input_contract_status=NOT_RUN`; execution status `NOT_RUN`; verifier status `NOT_RUN`. The planner is not a complete typed IR nor optimized solver planner.

## Current tests/evidence (source tree; final ZIP check supersedes)

- pytest: 459 passed, zero failures (rerun and record from final extracted archive).
- Node syntax check and Python compileall PASS.
- Planner audit: 126 operations, 135 structural checks, 0 failures (`PASS`, structural only).
- B/C oracle: 2,080 checks, 0 mismatches; freshly re-executed in v0.7 (`PASS`, selected scope).
- Phase D oracle: 10,000 checks, 0 mismatches; freshly re-executed in v0.7 (`PASS`, selected scope).
- Phase E full rerun: `NOT_RUN` due to execution time limit; prior 1,690-case report carry-forward only because solver files are byte-identical.
- Learning audit: 5,000 synthetic cases, 10,000 fingerprints, 0 mismatches; skill subsystem unchanged vs 0.6.
- blind fixture: 2+2, structural separation only; blindness NOT_VERIFIABLE_FROM_FILES, custody NOT_RUN.
- wheel installed via --no-deps in separate target: 7 smoke checks passed; dependencies were supplied by shared interpreter, not clean-room.

## Current catalog delta

Original v2.0 master catalog is immutable. Delta file records: BRAIN-002 PARTIAL; BRAIN-006 PARTIAL; N-013 PARTIAL; ENG-004-01 PARTIAL; ENG-004-02 NOT_RUN; ENG-004-03 PARTIAL; ENG-004-04 PARTIAL; ENG-004-05 PARTIAL; ENG-004-06 PARTIAL; ENG-010-01 PARTIAL; ENG-010-02 NOT_RUN; ENG-010-03 PARTIAL; ENG-010-04 PARTIAL; ENG-010-05 PARTIAL; ENG-010-06 PARTIAL.

## Gate status

- G0 `PARTIAL/UNKNOWN`
- G1 `PARTIAL`
- G2 `NOT_RUN`
- G3 `BLOCKED`
- G4 `NOT_RUN`
- Project license `NOT_SET`; vulnerability DB scan `NOT_RUN`; full hash lock and signature verification `NOT_RUN`.
- No Cloud deployment, no public release, no independent external review, no blind independent holdout custody, no educational impact study, no live student defense.

## Next actions

P0: complete operation-specific input schema for IR, independent planner policy oracle, all-operation verifier audit, fuzz/property/resource tests, hash-locked dependency lock, vulnerability scanning, license/IP decision by authorized human, official festival guideline verification, cloud host runtime/privacy/cost audit. P1: more solvers only after correctness budget; input adapters/OCR only with privacy review; visual and accessibility end-to-end; classroom study and student defense.

**This file is a continuity artifact. It is not automatic Saved Memory and does not change any human adjudication.**
