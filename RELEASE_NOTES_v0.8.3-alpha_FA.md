# یادداشت انتشار فهم‌یار 0.8.3-alpha

**وضعیت:** `PARTIAL_INTERNAL_ALPHA` · فقط توسعه/آزمون؛ نه Cloud-ready و نه جشنواره‌تأییدشده.

## تغییرات قابل‌مشاهده
- import محلی JSON و CSV عددی تک‌ستونی با سقف‌های منابع و پیش‌نمایش قبل از انتقال به فرم.
- پشتیبانی از ارقام فارسی و عربی در CSV عددی.
- درخواست‌های گفت‌وگو با لغو امن، sequence token، proposal expiration و سقف تاریخچهٔ UI.
- focus-visible و کنترل‌های موبایل برای پنل import.

## شواهد این build
- pytest: 495/495 PASS روی محیط موجود.
- Node input-import tests: 8/8 PASS.
- JavaScript syntax: PASS.
- Python compileall: PASS.
- Web asset byte parity: 4/4 PASS.
- Full release manifest checker: پس از ساخت manifest اجرا و نتیجه ثبت می‌شود.

## محدودیت‌ها
- import CSV فقط یک ستون عددی است؛ PDF، تصویر، OCR و دست‌خط اضافه نشده‌اند.
- FastAPI/Pydantic در interpreter سازنده زیر کف امنیتی هستند؛ stack اصلاح‌شده به‌دلیل محدودیت DNS نصب و تست نشده است.
- PowerShell روی Windows واقعی، browser E2E، screen reader، mobile visual QA، pip-audit، dependency lock امضاشده، Cloud و ارزیابی کور مستقل NOT_RUN هستند.
- هیچ provider خارجی فعال نشده است؛ data transfer خاموش است.
- Gateها بدون تغییر: G0 PARTIAL/UNKNOWN، G1 PARTIAL، G2 NOT_RUN، G3 BLOCKED، G4 NOT_RUN. `D:USR-003` و `OPEN-INCONSISTENCY-01` همچنان BLOCKED باقی می‌مانند.
