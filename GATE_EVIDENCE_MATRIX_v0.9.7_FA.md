# Gate Evidence Matrix — 0.9.7-alpha (2026-12-11)

| Gate | وضعیت | شواهد جاری | موارد باز |
|---|---|---|---|
| G0 — دامنه، هزینه، IP و privacy | PARTIAL | Batch 12/17 reasoning retention و consent؛ Batch 16 preview Basic Auth؛ Batch 18 gateway separation؛ SBOM مشاهده‌شده | مجوز پروژه/IP، privacy review بیرونی، dependency floor clean install، vulnerability scan، lockfile/hash/provenance |
| G1 — صحت و پایداری | PARTIAL — پیاده‌سازی داخلی قوی‌تر شده | ۱۲۶/۱۲۶ verifier route؛ pytest ۸۰۵ + ۱۰ subtests؛ catalog sample benchmark: ۱۲۶ pass؛ ۲۱٬۴۸۰ check oracle قبلی بدون mismatch در دامنهٔ همان ممیزی‌ها؛ fuzz محدود ۲۲٬۶۰۰ case؛ ۶ workload isolated resource benchmark؛ دو worker concurrent overlap؛ probe محدود RLIMIT_AS/RLIMIT_CPU در child process؛ UI parity ۴/۴ | Native Windows Job Object runtime، host-level valid worst-case/load test، global capacity across multiple app processes، blind independent worst-case review؛ یک fixture برای هر operation proof جامع نیست |
| G2 — تعمیم/اعتبار آموزشی | NOT_RUN | ابزارهای split/oracle و برنامهٔ ارزیابی موجود | custodian مستقل، leakage audit و مطالعهٔ آموزشی با رضایت/مجوز |
| G3 — Cloud-only deployment | BLOCKED | معماری isolation و runbook preview؛ امکان preview محدود بررسی شده | میزبان واقعی با حافظهٔ کافی، rate-limit/WAF، TLS/secrets، دسترسی شبکه، benchmark واقعی و rollback |
| G4 — ممیزی مستقل و دفاع | NOT_RUN | بستهٔ review code-only آماده | دو reviewer مستقل، license/IP clearance، adjudication و demo تکرارپذیر |

**قاعده:** تست محلی یا synthetic به‌تنهایی هیچ Gate را به PASS ارتقا نمی‌دهد.

## منابع
- `G1_HARDENING_BATCH19_FA.md`
- `reports/g1_resource_benchmark_batch19.json`
- `G1_INDEPENDENT_AUDIT_BATCH13_FA.md`
- `FAHMYAR_BATCH14_COGNITIVE_MATH_OUTPUT_GUARD_FA.md`
- `FAHMYAR_BATCH15_CATALOG_BENCHMARK_FA.md`
- `FAHMYAR_BATCH18_PROVIDER_GATEWAY_SEPARATION_FA.md`
- `FAHMYAR_DEPENDENCY_ENVIRONMENT_GAP_FA.md`
- `CLOUD_HOSTING_FEASIBILITY_2026-12-11_FA.md`
