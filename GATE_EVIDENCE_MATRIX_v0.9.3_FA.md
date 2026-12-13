# Gate Evidence Matrix — 0.9.3-alpha (2026-12-11)

| Gate | وضعیت | شواهد موجود | موارد باز |
|---|---|---|---|
| G0 — دامنه، هزینه، IP و privacy | PARTIAL | Batch 12 reasoning retention fix؛ Cloud hosting feasibility؛ مستندات third-party | مجوز پروژه/IP، privacy review بیرونی و شرایط رسمی محور |
| G1 — correctness و robustness | PARTIAL | 126/126 verifier routes؛ 770 pytest + 10 subtests؛ سه oracle مستقل با 21,480 check و mismatch صفر؛ fuzz محدود 22,600 case بدون crash/reflection؛ catalog sample benchmark برای 126/126 (120 pass، 6 unknown، 0 fail)؛ UI parity 4/4؛ Batch 14 خروجی ریاضی از ابزار verified | valid worst-case resource audit، process isolation، اجرای واقعی روی کف FastAPI/Pydantic، vulnerability scan، lockfile/hash و provenance attestation برای FastAPI |
| G2 — blind/generalization/educational | NOT_RUN | ابزارهای split/oracle و برنامهٔ ارزیابی موجود | custodian مستقل، leakage audit و مطالعهٔ آموزشی با رضایت |
| G3 — Cloud-only deployment | BLOCKED | ارزیابی میزبانی Cloudflare/Render/Hugging Face | host واقعی، auth/access control، rate limit، region/retention، TLS/secrets، benchmark و rollback |
| G4 — دفاع و ممیزی مستقل | NOT_RUN | مستندات و runbook موجود | دو reviewer مستقل، license/IP clearance، demo تکرارپذیر و دفاع عملی |

**قاعده:** اجرای محلی یا synthetic به‌تنهایی هیچ Gate را به PASS ارتقا نمی‌دهد.

گزارش‌های مرجع:
- `FAHMYAR_BATCH12_PRIVACY_AUDIT_FA.md`
- `G1_INDEPENDENT_AUDIT_BATCH13_FA.md`
- `FAHMYAR_BATCH14_COGNITIVE_MATH_OUTPUT_GUARD_FA.md`
- `FAHMYAR_BATCH15_CATALOG_BENCHMARK_FA.md`
- `CLOUD_HOSTING_FEASIBILITY_2026-12-11_FA.md`
- `DEPENDENCY_ENVIRONMENT_GAP_2026-12-11_FA.md`
- `reports/DEPENDENCY_AUDIT_v1.0.json`
