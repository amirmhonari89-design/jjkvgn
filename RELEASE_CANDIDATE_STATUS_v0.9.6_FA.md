# وضعیت Release Candidate — Fahmyar 0.9.6-alpha

**تاریخ:** 2026-12-11  
**وضعیت:** SOFTWARE RC / NOT PRODUCTION-READY

## شواهد فنی فعلی

- نسخهٔ محصول: `0.9.6-alpha`.
- مجموعهٔ کامل تست: 779 passed و 10 subtests passed.
- registry: 126 عملیات solver؛ 126 مسیر verifier؛ صفر عملیات بدون مسیر.
- catalog benchmark: یک fixture معتبر برای هر 126 عملیات؛ 120 verifier pass، 6 unknown، صفر fail. موارد unknown پاسخ قطعی منتشر نمی‌کنند.
- سه oracle مستقل: 21,480 check گزارش‌شده، mismatch صفر در دامنهٔ همان ممیزی‌ها.
- fuzz محدود: 22,600 case، بدون crash و بدون بازتاب احتمالی ورودی در دامنهٔ آزمون.
- UI asset parity: 4/4.
- manifest: 442 فایل، صفر خطای hash.
- Basic Auth preview: fail-closed، پیش از خواندن body؛ health probe عمومی.
- Cognitive Agent: reasoning داخلی ذخیره/بازارسال نمی‌شود؛ پاسخ ریاضی verified از خروجی ساختاریافتهٔ ابزار ساخته می‌شود.
- بستهٔ مستقل ممیزی code-only آماده است؛ پنج فایل آزمون وابسته به دادهٔ خصوصی از آن حذف شده‌اند.

## مواردی که مانع اعلام تکمیل نهایی‌اند

### G0 — حقوق، حریم خصوصی و زنجیرهٔ تأمین: PARTIAL

- مجوز پروژه/IP هنوز `NOT_SET` است.
- FastAPI/Pydantic نصب‌شده در محیط ممیزی پایین‌تر از کف تعریف‌شده در پروژه‌اند؛ اجرای کف نسخه‌ها انجام نشده.
- `pip-audit` در دسترس نبود؛ vulnerability scan اجرا نشده.
- lockfile جامع، hashهای transitive و provenance کامل هنوز موجود نیست.
- retention سمت provider بیرونی تابع سیاست همان provider است و از داخل برنامه قابل‌کنترل نیست.

### G1 — صحت و robustness: PARTIAL

- نمونهٔ معتبر معمولی برای هر 126 عملیات benchmark شده، اما worst-case معتبر، concurrency و CPU/RAM exhaustion پوشش کامل ندارند.
- process isolation برای محاسبات پرهزینه هنوز پیاده‌سازی/تأیید نشده.
- شش عملیات در نمونهٔ benchmark وضعیت `unknown` دارند؛ این رفتار fail-closed است، اما verifier مستقل آن‌ها تکمیل نشده.

### G2 — تعمیم و اعتبار آموزشی: NOT_RUN

- blind holdout واقعی با custodian مستقل اجرا نشده.
- مطالعهٔ آموزشی، رضایت، مجوز مدرسه/سرپرست و داوری انسانی انجام نشده.
- داده‌های کاربر نباید بدون رضایت/مجوز وارد مطالعه شوند.

### G3 — استقرار Cloud-only: BLOCKED

- Render Free فقط preview candidate است؛ benchmark واقعی میزبان انجام نشده.
- rate limiting/WAF و host-level abuse controls تکمیل نشده.
- TLS/secrets در میزبان واقعی، health/rollback و دسترس‌پذیری از شبکهٔ کاربر آزمایش نشده.
- هیچ deployment عمومی انجام نشده است.

### G4 — بازبینی مستقل و دفاع: NOT_RUN

- بستهٔ review آماده است، اما دو بازبین مستقل هنوز آن را بررسی نکرده‌اند.
- adjudication، license/IP clearance و demo تکرارپذیر بیرونی انجام نشده‌اند.

## تصمیم انتشار

- این نسخه برای **بازبینی فنی محدود و ادامهٔ توسعه** مناسب است.
- برای انتشار عمومی، ادعای production-ready، استفادهٔ تجاری یا ارائه به‌عنوان پروژهٔ اعتبارسنجی‌شدهٔ آموزشی، هنوز مجوز ندارد.
- اجرای روی لپ‌تاپ کاربر در این مرحله لازم نیست و نباید به‌عنوان تأیید Gateهای بیرونی تلقی شود.
