# وضعیت ساخت فهم‌یار 0.8.3-alpha

**تاریخ:** 2026-12-10  
**وضعیت پروژه:** `PARTIAL_INTERNAL_ALPHA`  
**مبنای سورس:** `FAHMYAR_CORE_MVP_v0.8.2-alpha(1).zip`  
**نسخهٔ فعلی:** `0.8.3-alpha`

## آنچه این نوبت واقعاً پیاده‌سازی شد
1. import محلی JSON با سقف ۲۴ KiB، ریشهٔ شیء، کنترل عمق/تعداد گره/اندازهٔ آرایه/کلید/رشته، رد کلیدهای حساس و مقادیر غیرمتناهی.
2. import CSV عددی تک‌ستونی با سقف ۵۰۰ مقدار، grammar عددی محدود، پشتیبانی رقم‌های فارسی/عربی و نگاشت به `statistics.describe`.
3. preview محلی، انتقال دستی به فرم و اجرای مجزا پس از کلیک صریح Solve؛ فایل به‌طور خودکار upload نمی‌شود.
4. جلوگیری از پاسخ دیررس و race در چت با `AbortController` و turn sequence؛ انقضای proposal قبلی، بازیابی متن در خطای درخواست و سقف ۴۰ پیام DOM.
5. بهبود focus-visible و layout پنل import برای صفحه‌های باریک.
6. ابزار مستقل بررسی manifest، تست‌های Python و Node و اسکریپت PowerShell برای محیط تمیز Windows.

## نتایج آزمون این build
| آزمون | نتیجه |
|---|---:|
| pytest | **495/495 PASS** |
| Node input-import tests | **8/8 PASS** |
| JavaScript syntax | PASS |
| Python compileall | PASS |
| Web asset parity | **4/4 PASS** |
| Package manifest | **354/354 PASS**; 0 errors |
| API smoke | **19/19 PASS** |
| Operation contract registry | **126/126 PASS** |
| Planner contract audit | **262/262 PASS** |
| Phase D independent oracle | **10,000 cases; 0 mismatch** |
| Phase E independent oracle | **1,690 checks; 0 mismatch** |
| Learning oracle | **5,000 checks; 0 mismatch** |
| R6 structural audit | **181 records; 0 mismatch** |
| Blind split fixture | `PASS_STRUCTURE_ONLY` |
| Wheel build + wheel smoke | PASS |

نتایج Oracleها `PASS_WITHIN_AUDITED_SCOPE` هستند، نه اثبات صحت عمومی یا تعمیم. Blind fixture هیچ‌گاه جای custody و اجرای کور مستقل را نمی‌گیرد.

## وابستگی‌ها و موانع
- محیط builder دارای FastAPI `0.128.2` و Pydantic `2.13.5` بود؛ این دو پایین‌تر از کف‌های پروژه (`0.163.2` و `2.14.2`) هستند.
- نصب نسخه‌های اصلاح‌شده با pip به‌دلیل DNS unavailable در محیط اجرا نشد. هیچ floor عمداً پایین آورده نشد.
- `scripts/verify_clean_windows.ps1` آماده است، اما اجرای واقعی Windows `NOT_RUN`.
- `pip-audit` روی stack اصلاح‌شده و dependency lock کامل hash-locked `NOT_RUN`.
- `pip check` در interpreter مشترک یک ناسازگاری مستقل از پروژه نشان داد: moviepy 2.2.1 به Pillow کمتر از 12 نیاز دارد، درحالی‌که محیط مشترک Pillow 12.3.0 دارد؛ این دو dependency فهم‌یار نیستند. `pip check` در venv تمیز پروژه `NOT_RUN` است.
- مرورگر E2E به‌علت سیاست مرورگر (`ERR_BLOCKED_BY_ADMINISTRATOR` حتی برای localhost/file/data) `BLOCKED`. بنابراین UI interaction صرفاً از کد، تست parser و static API/browser assets بررسی شده؛ نه از E2E واقعی.

## وضعیت Gate و human blockers
- G0: `PARTIAL/UNKNOWN`
- G1: `PARTIAL`
- G2: `NOT_RUN`
- G3: `BLOCKED`
- G4: `NOT_RUN`
- `D:USR-003`: `BLOCKED`؛ هیچ adjudication انسانی انجام نشده است.
- `OPEN-INCONSISTENCY-01`: `BLOCKED`.
- مجوز/IP پروژه: `NOT_SET`.

**نتیجه:** هستهٔ کد در محدودهٔ تست‌شده بدون شکست آزمون بود؛ نصب امن روی stack اصلاح‌شده، مرورگر E2E، Cloud، license/IP، blind custody و مطالعهٔ آموزشی هنوز اثبات نشده‌اند. این build نهایی، deploy-ready یا festival-ready نیست.
