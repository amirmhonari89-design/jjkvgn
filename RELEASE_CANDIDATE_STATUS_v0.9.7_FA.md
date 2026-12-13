# وضعیت Release Candidate — Fahmyar 0.9.7-alpha

**تاریخ:** 2026-12-11  
**وضعیت:** SOFTWARE RC / NOT PRODUCTION-READY

## شواهد این build
- pytest کامل: ۸۰۵ passed و ۱۰ subtests passed.
- `compileall`: موفق.
- قراردادهای عملیات: ۱۲۶/۱۲۶ match.
- verifier coverage: ۱۲۶ عملیات solver، ۱۲۶ مسیر verifier، صفر uncovered.
- catalog benchmark: ۱۲۶ fixture حل‌شده؛ ۱۲۶ pass، صفر unknown، صفر fail (یک fixture برای هر عملیات).
- fuzz قبلی: ۲۲٬۶۰۰ case بدون crash/ورودی بازتاب‌شده در محدودهٔ همان آزمون.
- oracleهای قبلی: ۲۱٬۴۸۰ check و mismatch صفر در محدودهٔ همان ممیزی‌های synthetic/fixed-seed.
- benchmark منابع Batch19: شش workload مصنوعی با solver و verifier موفق؛ max RSS مشاهده‌شده ۱۳۶٬۳۴۷٬۶۴۸ bytes؛ دو worker overlap واقعی. OS primitive probe در فرایندهای جدا RLIMIT_AS و RLIMIT_CPU را با بودجه‌های کوچک آزمایشی پاس کرد.
- گزارش‌ها: `reports/g1_resource_benchmark_batch19.json` و `reports/g1_os_resource_limits_batch19.json`.
- UI asset parity: ۴/۴.
- process isolation برای math API و گفتگو؛ CPU ۸s، memory/address-space ۷۶۸ MiB per worker، wall ۱۲s، دو slot در هر process.

## تصمیم G1
پنج شاخهٔ فنی G1 پیاده‌سازی و روی میزبان POSIX ممیزی به‌صورت داخلی آزموده شده‌اند. Gate رسمی همچنان PARTIAL است تا آزمون native Windows، load-test میزبان مقصد، valid worst-caseهای گسترده و بررسی مستقل اجرا شوند. Benchmark شش‌ورودی منابع به‌معنی اثبات تمام حالت‌ها نیست.

## سایر Gateها
- G0: PARTIAL — license/IP، clean dependency floor, vulnerability scan, complete lock/provenance و privacy review بیرونی باز هستند.
- G2: NOT_RUN — blind holdout با custodian مستقل و مطالعهٔ آموزشی اجرا نشده‌اند.
- G3: BLOCKED — هیچ deployment عمومی انجام نشده؛ Render Free گزینهٔ preview است و منابع آن برای دو worker با سقف ۷۶۸ MiB مناسب نیست.
- G4: NOT_RUN — بازبینی دو reviewer مستقل و clearance حقوقی انجام نشده‌اند.

## محدودیت platform/resource
Worker memory budget برای هر worker است. دو worker می‌توانند تا ۱٫۵ GiB حافظه علاوه بر فرایند API و OS مصرف/رزرو کنند؛ میزبان ۵۱۲ MiB مناسب نیست. اندازه‌گیری RSS در محیط ممیزی حدود ۱۳۰ MiB بوده و بدترین حالت را اثبات نمی‌کند. پیاده‌سازی Windows Job Object هنوز روی Windows اجرا نشده است.

## تصمیم انتشار
این نسخه برای ادامهٔ توسعه و بازبینی فنی محدود مناسب است؛ برای انتشار عمومی، استفادهٔ تجاری یا ادعای production-ready مجاز نیست. اجرای روی لپ‌تاپ کاربر در این مرحله لازم نیست و نباید جایگزین validation میزبان/سیستم‌عامل شود.
