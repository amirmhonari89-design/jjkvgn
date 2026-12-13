# وضعیت Release Candidate — Fahmyar 0.9.8-alpha

**تاریخ:** 2026-12-11  
**وضعیت:** SOFTWARE RC / NOT PRODUCTION-READY

## شواهد فنی

- pytest: 829 passed و 10 subtests passed.
- verifier coverage: 126/126 عملیات؛ صفر مسیر بدون verifier.
- catalog fixture benchmark: 126/126 عملیات دارای fixture حل‌شده و 126/126 verifier pass؛ صفر unknown/fail در نمونه‌های آزموده‌شده.
- ماتریس ۱۸ معادلهٔ درجه‌دو، همه PASS.
- benchmark محدود: ۱۱ workload؛ ۱۱ solver success و ۱۱ verifier pass.
- بیشینه RSS اندازه‌گیری‌شده در workloadهای benchmark: 136,421,376 bytes.
- دو worker هم‌زمان overlap واقعی داشتند؛ ظرفیت اضافه رد می‌شود.
- POSIX resource probe: RLIMIT_AS و RLIMIT_CPU در childهای آزمایشی موفق.
- Process isolation: CPU=8s، حافظه=768 MiB/worker، wall=12s، دو worker/process.
- API math و conversation از worker ایزوله استفاده می‌کنند.
- compileall، contract registry، verifier coverage و UI asset parity موفق.

## G1

پیاده‌سازی داخلی پنج شاخهٔ G1 انجام شده است. Gate همچنان PARTIAL است تا آزمون native Windows Job Object، host-level load، ظرفیت چند process/replica و بررسی مستقل worst-case اجرا شوند. گزارش جزئیات در `G1_HARDENING_BATCH20_v0.9.8_FA.md` است.

## سایر Gateها

- G0: PARTIAL — license/IP، dependency floor، vulnerability scan، lockfile/provenance و privacy review بیرونی باز هستند.
- G2: NOT_RUN — blind holdout و مطالعهٔ آموزشی اجرا نشده‌اند.
- G3: BLOCKED — deployment عمومی انجام نشده است.
- G4: NOT_RUN — دو بازبین مستقل و clearance حقوقی انجام نشده‌اند.

## محدودیت مهم منابع

سقف ۷۶۸ MiB برای هر worker است. دو worker می‌توانند تا ۱٫۵ GiB به‌علاوهٔ process API و OS مصرف/رزرو کنند. میزبان ۵۱۲ MiB مناسب نیست. اعداد RSS فقط مشاهدهٔ محیط ممیزی‌اند و worst-case محسوب نمی‌شوند.

## تصمیم انتشار

این نسخه برای ادامهٔ توسعه و بازبینی فنی محدود مناسب است؛ برای انتشار عمومی، استفادهٔ تجاری یا ادعای production-ready مجاز نیست. اجرای لپ‌تاپ کاربر در این مرحله لازم نیست.
