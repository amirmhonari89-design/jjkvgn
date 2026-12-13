# Gate Evidence Matrix — 0.9.1-alpha (2026-12-11)

| Gate | وضعیت | شواهد جدید | موارد باز |
|---|---|---|---|
| G0 — دامنه، هزینه، IP و privacy | PARTIAL | Cloud hosting feasibility report؛ Batch 12 reasoning retention fix | مجوز پروژه/IP، privacy review بیرونی و شرایط رسمی محور |
| G1 — correctness و robustness | PARTIAL | 126/126 verifier routes؛ 765 pytest + 10 subtests؛ سه oracle مستقل با 21,480 check و mismatch صفر؛ fuzz محدود 22,600 case بدون crash/reflection؛ compileall و UI parity 4/4 | ورودی‌های معتبرِ پرهزینه، CPU/RAM resource isolation، fuzz دامنه‌محور، dependency floor و vulnerability scan |
| G2 — blind/generalization/educational | NOT_RUN | ابزارهای split/oracle و برنامهٔ ارزیابی موجود | custodian مستقل، leakage audit و مطالعهٔ آموزشی با رضایت |
| G3 — Cloud-only deployment | BLOCKED | ارزیابی میزبانی Cloudflare/Render/Hugging Face | host واقعی، auth/access control، rate limit، region/retention، TLS/secrets، benchmark و rollback |
| G4 — دفاع و ممیزی مستقل | NOT_RUN | مستندات و runbook موجود | دو reviewer مستقل، license/IP clearance، demo تکرارپذیر و دفاع عملی |

**قاعده:** اجرای محلی یا synthetic به‌تنهایی هیچ Gate را به PASS ارتقا نمی‌دهد.

گزارش‌های مرجع:
- `G1_INDEPENDENT_AUDIT_BATCH13_FA.md`
- `reports/G1_BOUNDED_FUZZ_BATCH13.json`
- `CLOUD_HOSTING_FEASIBILITY_2026-12-11_FA.md`
- `FAHMYAR_BATCH12_PRIVACY_AUDIT_FA.md`
