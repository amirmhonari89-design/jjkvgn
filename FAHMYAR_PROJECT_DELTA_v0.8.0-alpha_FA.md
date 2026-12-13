# Project Delta — 0.8.0-alpha

## Parent baseline

- Parent code archive: `FAHMYAR_CORE_MVP_v0.7.0-alpha.zip`
- Parent archive SHA-256: `773cfc07a960ad91a32164b852392a32974adf7904b18cf3a2d4075afc690cd0`
- Parent wheel SHA-256: `3398eb8e087fa1d4154d1f7e5b20ffdc517ccdf34dc94d804a6d27e22d54855e` (see exact release manifest; if copied elsewhere, verify the source-side checksum)
- Master catalog v2.0 is immutable; this delta records only changes evidenced in v0.8.

## Source delta

1. Added `contracts.py`, generated `assets/schemas/operation_contracts_v1.json`, and `tools/extract_operation_contracts.py`.
2. Updated `planner.py`: field-set contract enforcement; missing/unknown fields fail closed; relation/list expression preview.
3. Updated `ops.py` and `GET /api/ops/preflight` with explicit FastAPI/Pydantic security version floors.
4. Updated package dependency metadata: FastAPI >=0.163.2; Pydantic >=2.14.2.
5. Updated tests, documentation and catalog delta; no changes to 126 solver operation implementations.
6. Kept existing browser asset and packaged asset parity.

## Verification

- Pytest: 462 pass / 0 fail.
- Contract extraction: 126 contracts; generated registry matches source hashes.
- Planner contract audit: 262/262.
- B/C: 2,080; D: 10,000; E: 1,690 independent checks, zero reported mismatches in audited scope.
- Learning oracle: 5,000 checks / 10,000 fingerprints, zero mismatch.
- TASK-010: 181 rows / 2,634 fields, zero mismatch; R6 70/70; evidence ledger 110/111 PARTIAL; annotation_changes=0.

## Explicit blockers

- Current local interpreter is below the updated FastAPI/Pydantic minimum; preflight FAIL. Package index network unavailable; patched runtime test NOT_RUN.
- Vulnerability DB scan and dependency lock/signing NOT_RUN.
- Cloud deployment and festival official rule verification not performed.
- License remains NOT_SET.
- `D:USR-003` and `OPEN-INCONSISTENCY-01` remain pending human adjudication.

No external data handoff, paid account, public release or deployment occurred.

## تکمیل نهایی build در همین نوبت

- `/api/health` فیلد `product_version` را جدا از نسخهٔ solver اعلام می‌کند؛ regression test دارد.
- Source ZIP پس از استخراج مستقل: 462/462 تست؛ contract registry 126/126؛ planner audit 262/262؛ API smoke 14/14.
- Wheel در target جداگانه با `--no-deps` نصب شد؛ 6/6 smoke check موفق در runtime موجود. این clean-room dependency install نیست.
- Blind fixture demo: `PASS_STRUCTURE_ONLY`; blindness=`NOT_VERIFIABLE_FROM_FILES`; independent custody=`NOT_RUN`.
- Release blockers، dependency preflight FAIL و Gateهای G0–G4 بدون تغییر صوری حفظ شده‌اند.
