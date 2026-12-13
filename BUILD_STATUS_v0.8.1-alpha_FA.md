# وضعیت ساخت فهم‌یار — 0.8.1-alpha

**وضعیت انتشار:** `PARTIAL_INTERNAL_ALPHA`  
**تصمیم:** برای آماده‌سازی controlled local run روی لپ‌تاپ بسته‌بندی شده؛ اجرای Windows هنوز NOT_RUN. این نسخه deploy-ready نیست.

- 126 math operations; five synthetic learning skills.
- 462/462 tests on final extracted source ZIP.
- 126/126 field-name contracts; Planner 262/262; API smoke 14/14.
- Selected independent oracles: B/C 2,080; E 1,690; learning 5,000; zero mismatch within audited scope.
- TASK-010 181 records / 2,634 comparisons / 0 mismatch; R6 70/70.
- Phase D 10k current-version rerun NOT_RUN_RESOURCE_LIMIT; parent evidence carry-forward only.
- Dependency floor preflight in build FAIL (FastAPI 0.128.2; Pydantic 2.13.5); patched install and vulnerability database scan NOT_RUN.
- Windows PowerShell runbook prepared but runtime execution NOT_RUN.
- G0 PARTIAL/UNKNOWN; G1 PARTIAL; G2 NOT_RUN; G3 BLOCKED; G4 NOT_RUN.

Next action: run the laptop preflight and verified setup scripts; do not start the server if hash, dependency floors, pip check or regression suite fail.
