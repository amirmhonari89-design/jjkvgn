# Gate Evidence Matrix — 0.9.4-alpha (2026-12-11)

| Gate | وضعیت | شواهد موجود | موارد باز |
|---|---|---|---|
| G0 — دامنه، هزینه، IP و privacy | PARTIAL | Batch 12 reasoning retention fix؛ Batch 16 preview Basic Auth؛ Cloud hosting feasibility؛ SBOM observed | مجوز پروژه/IP، privacy review بیرونی، dependency floor، vulnerability scan و lockfile/provenance |
| G1 — correctness و robustness | PARTIAL | 126/126 verifier routes؛ 777 pytest + 10 subtests؛ سه oracle مستقل با 21,480 check و mismatch صفر؛ fuzz محدود 22,600 case؛ catalog sample benchmark 126/126 (120 pass، 6 unknown، 0 fail)؛ UI parity 4/4؛ Batch 14 verified output guard؛ Batch 15 sqrt fix | valid worst-case resource audit، process isolation، اجرای کف FastAPI/Pydantic و vulnerability scan |
| G2 — blind/generalization/educational | NOT_RUN | ابزارهای split/oracle و برنامهٔ ارزیابی موجود | custodian مستقل، leakage audit و مطالعهٔ آموزشی با رضایت |
| G3 — Cloud-only deployment | BLOCKED | Render Free preview feasibility؛ Basic Auth gate و runbook | rate limiting/WAF، host واقعی، TLS/secrets validation، dependency install، benchmark و rollback |
| G4 — دفاع و ممیزی مستقل | NOT_RUN | بستهٔ review hash-locked آماده؛ runbook و دفاع فنی موجود | دو reviewer مستقل، license/IP clearance و adjudication |

**قاعده:** اجرای محلی یا synthetic به‌تنهایی هیچ Gate را به PASS ارتقا نمی‌دهد.

گزارش‌های مرجع:
- `FAHMYAR_BATCH12_PRIVACY_AUDIT_FA.md`
- `G1_INDEPENDENT_AUDIT_BATCH13_FA.md`
- `FAHMYAR_BATCH14_COGNITIVE_MATH_OUTPUT_GUARD_FA.md`
- `FAHMYAR_BATCH15_CATALOG_BENCHMARK_FA.md`
- `DEPENDENCY_ENVIRONMENT_GAP_2026-12-11_FA.md`
- `CLOUD_HOSTING_FEASIBILITY_2026-12-11_FA.md`
- `DEPLOYMENT_ACCESS_CONTROL_FA.md`
