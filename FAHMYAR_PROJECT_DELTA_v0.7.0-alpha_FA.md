# گزارش تغییر پروژه — 0.7.0-alpha

## baseline

- parent release: `FAHMYAR_CORE_MVP_v0.6.0-alpha`؛ SHA-256: `cb946e348b6a0c19956f79afd5a73758a8b4ea5e762fcb76ff900a733b247ddf`.
- parent wheel: SHA-256 `5846a2f3f1340b39040b7b98835786557f6b163434066b2d15d5c04e3450189c`.
- source of backlog: `FAHMYAR_PROJECT_REFERENCE_v2.0.zip`؛ نسخهٔ اصلی catalog همان v2.0 نگه‌داشته شده و بازنویسی نشده است.

## تغییرات

1. ماژول `fahmyar_core/planner.py` افزوده شد.
2. `POST /api/math/plan` افزوده شد.
3. health/capabilities نسخه‌های planner و IR preview را اعلام می‌کنند.
4. UI پیش‌نمایش redacted مسیر حل، دکمهٔ مستقل از solve و panel پاسخ اضافه شد.
5. web asset parity با کپی به `fahmyar_core/assets/web/` نگه داشته شد.
6. تست‌های planner افزوده شدند؛ suite کل به 459 test pass رسید.
7. planner structural audit با 135 بررسی ایجاد شد.
8. docs: architecture، API contract، changelog، README، Gate Matrix، scope، student mastery و engineering prompt به‌روز شدند.
9. ۱۲۶ operation محاسباتی unchanged هستند؛ no new mathematical domain operation.

## محدودیت

این نسخه کامل‌ترین مغز نیست و Typed Math IR/Planner را فقط در حد preview محدود پیاده می‌کند. schema عملیاتی، semantic type checking، assumption inference، optimal solver selection، independent verifier، clean-room dependency resolution، vulnerability scan، signed release، Cloud deployment و third-party audit باقی‌اند.

## نتیجه

نسخهٔ `0.7.0-alpha` فقط `PARTIAL_INTERNAL_ALPHA` است. ارتقای کاتالوگ اصلی به PASS انجام نشده؛ یک delta مستقل در فایل `FAHMYAR_CATALOG_DELTA_v2.1.csv` وضعیت شناسه‌های مرتبط را ثبت می‌کند.
