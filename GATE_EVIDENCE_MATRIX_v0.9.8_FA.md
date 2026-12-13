# Gate Evidence Matrix — Fahmyar 0.9.8-alpha

**تاریخ:** ۱۱ دسامبر ۲۰۲۶

| Gate | وضعیت | شواهد | موارد باز |
|---|---|---|---|
| G0 — دامنه، هزینه، IP، privacy و supply chain | PARTIAL | سخت‌سازی privacy/provider در Batch 12/17/18؛ Preview Basic Auth؛ SBOM محیط مشاهده‌شده | license/IP، clean install در dependency floor، vulnerability scan، lockfile/hash/provenance کامل، privacy review بیرونی |
| G1 — صحت و پایداری | PARTIAL — پیاده‌سازی داخلی تکمیل‌تر | ۱۲۶/۱۲۶ verifier route؛ ۱۲۶/۱۲۶ fixture کاتالوگ verifier PASS؛ ۸۲۹ تست + ۱۰ subtests؛ ۱۱ workload benchmark با ۱۱ PASS؛ ۲ worker هم‌پوشان؛ POSIX CPU/RAM primitives؛ regressionهای مرزی Batch 20 | native Windows Job Object، host load، ظرفیت global چند process/replica، worst-case معتبر مستقل، بازبینی مستقل |
| G2 — تعمیم/اعتبار آموزشی | NOT_RUN | ابزارهای split/oracle موجود | blind holdout با custodian مستقل، leakage audit، مطالعهٔ آموزشی با رضایت/مجوز و داوری انسانی |
| G3 — استقرار Cloud-only | BLOCKED | معماری ایزوله و امکان preview محدود بررسی شده | میزبان با RAM کافی، rate-limit/WAF، TLS/secrets، شبکهٔ واقعی، load benchmark و rollback |
| G4 — بازبینی مستقل و دفاع | NOT_RUN | بستهٔ code-only review آماده | دو reviewer مستقل، adjudication، license/IP clearance و demo تکرارپذیر |

**قاعده:** آزمون synthetic یا محلی به‌تنهایی Gate را به PASS ارتقا نمی‌دهد. وضعیت هر Gate تنها با شواهد متناسب با همان Gate تغییر می‌کند.
