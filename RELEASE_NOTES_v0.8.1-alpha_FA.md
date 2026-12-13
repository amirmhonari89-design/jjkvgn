# یادداشت انتشار فهم‌یار 0.8.1-alpha

**تاریخ:** ۹ دسامبر ۲۰۲۶  
**وضعیت:** `PARTIAL_INTERNAL_ALPHA` — آماده‌سازی برای اجرای اولیهٔ کنترل‌شده روی لپ‌تاپ؛ نه انتشار عمومی یا استقرار.

## تغییرات نسبت به 0.8.0-alpha

- اصلاح bootstrap مسیر در `tools/extract_operation_contracts.py` برای اجرای مستقل از پوشهٔ سورس، بدون نصب editable.
- اصلاح bootstrap مسیر در `tools/api_smoke_0_8.py` برای اجرای مستقیم از checkout.
- آزمون preflight API اکنون از کف نسخه‌های واقعی نصب‌شده نتیجه می‌گیرد و در محیط اصلاح‌شده نیز باید PASS/ PARTIAL را درست تشخیص دهد.
- آزمون API preflight اکنون وضعیت وابستگی را با نسخه‌های واقعی نصب‌شده مقایسه می‌کند؛ دیگر به‌صورت ثابت منتظر `FAIL` نیست.
- قراردادهای operation و حل‌گرهای ریاضی تغییر نکرده‌اند.
- هیچ عملیات ریاضی تازه‌ای افزوده نشده است؛ دامنه همچنان ۱۲۶ عملیات محدود و ۵ مهارت تمرینی مصنوعی است.

## شواهد تازهٔ 0.8.1-alpha

- pytest از checkout پاک و بدون نصب package: 462 passed، 0 failed.
- `node --check web/app.js`: PASS.
- `compileall`: PASS.
- operation field-name contract registry: 126/126.
- Planner contract audit: 262/262.
- API smoke: 14/14 در محیط توسعهٔ فعلی.
- Phase B/C independent oracle: 2,080 بررسی، صفر اختلاف.
- Phase E independent oracle: 1,690 بررسی، صفر اختلاف.
- Learning oracle: 5,000 ورودی مصنوعی و 10,000 fingerprint، صفر اختلاف.
- TASK-010: 181 رکورد، 2,634 مقایسه، صفر اختلاف؛ V12 هر دو 181/181؛ R6 برابر 70/70.
- فاز D: آزمون 10,000 موردی این نسخه به‌علت سقف زمانی این محیط `NOT_RUN_RESOURCE_LIMIT` است. گزارش 0.8.0 فقط با برچسب `CARRIED_FORWARD` و به‌دلیل یکسان‌بودن SHA-256 فایل حل‌گر فاز D نگهداری می‌شود؛ اجرای تازه ادعا نمی‌شود.

## محدودیت‌های باز

- محیط سازنده FastAPI 0.128.2 و Pydantic 2.13.5 دارد؛ هر دو زیر کف نسخهٔ امنیتی metadata هستند.
- نصب FastAPI/Pydantic اصلاح‌شده از PyPI در محیط سازنده به علت عدم دسترسی DNS انجام نشد. نصب روی لپ‌تاپ باید قبل از تأیید اجرای اولیه موفق شود.
- vulnerability database scan، clean-room install، dependency hash-lock و امضای artifact هنوز `NOT_RUN` هستند.
- اعتبارسنجی نوع، محدوده و معنای مقدارهای Math IR هنوز کامل نیست؛ Planner فقط نام فیلدهای موردنیاز/اختیاری را بررسی می‌کند.
- G0=`PARTIAL/UNKNOWN`; G1=`PARTIAL`; G2=`NOT_RUN`; G3=`BLOCKED`; G4=`NOT_RUN`.
- `D:USR-003` و `OPEN-INCONSISTENCY-01` بدون تغییر و منتظر داوری انسانی‌اند.
- مجوز پروژه `NOT_SET` است؛ هیچ Cloud deployment انجام نشده است.

## تصمیم انتشار

`PARTIAL_INTERNAL_ALPHA` فقط برای نصب توسعه و اجرای محلی loopback. این نسخه برای استقرار عمومی، runtime محصول، رقابت یا پذیرش جشنواره تأیید نشده است.
