# شروع سریع فهم‌یار 0.8.1-alpha

## راه‌اندازی توسعهٔ محلی

Python 3.11+:

```bash
python -m venv .venv
# محیط مجازی را فعال کن
python -m pip install -r requirements.txt
python -m uvicorn fahmyar_core.api:app --host 127.0.0.1 --port 8000
```

آدرس محلی: `http://127.0.0.1:8000`. این فقط توسعه و آزمون است، نه runtime نهایی؛ قید پروژه Cloud-only است.

## راه‌اندازی در Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn fahmyar_core.api:app --host 127.0.0.1 --port 8000
```

برای آزمون در پنجرهٔ جداگانهٔ PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
node --check web/app.js
```

## بخش‌ها

- **کارگاه ریاضی:** انتخاب operation از catalog، فرم پویا یا JSON، حل سمت سرور و خروجی ساختاریافته.
- **Planner Preview:** پیش‌نمایش redacted مسیر حل در endpoint مستقل `/api/math/plan`؛ فقط برنامه‌ریزی، بدون اجرای solver یا verifier.
- **پیشنهاد زبان فارسی:** چهار الگو محدود؛ پیشنهاد را بازبینی کن و سپس جداگانه Solve را فشار بده.
- **مربی تمرین مرحله‌ای:** پنج مهارت مصنوعی، تمرین جدید، جواب دقیق، hint بعدی و راه‌حل پس از پاسخ درست.
- تمرین‌ها در پایگاه داده یا browser storage ذخیره نمی‌شوند. seed برای reproducibility است و آزمون امن نیست.

## APIهای مهم

`GET /api/health`, `/api/math/operations`, `/api/math/capabilities`, `/api/ops/preflight`, `/api/learning/skills`; POSTهای `/api/math/plan`, `/api/math/solve`, `/api/math/interpret-fa`, `/api/learning/practice`, `/api/learning/hint`, `/api/learning/check`, `/api/analyze`.

## آزمون‌ها

```bash
pytest -q
node --check web/app.js
python -m compileall -q fahmyar_core tools verify_corpus.py
python tools/extract_operation_contracts.py --check
python tools/api_smoke_0_8.py
python tools/audit_planner.py --out reports/PLANNER_CONTRACT_AUDIT_v0.8.1-alpha.json
python tools/audit_learning_oracle.py --out reports/PHASE_F_LEARNING_ORACLE_v0.8.1-alpha.json
python tools/audit_blind_split.py --development tests/fixtures/blind_split/development.json --holdout tests/fixtures/blind_split/holdout.json --out reports/BLIND_SPLIT_TOOL_FIXTURE_v0.8.1-alpha.json
```

## کنترل وابستگی امنیتی

در این نسخه FastAPI `>=0.163.2` و Pydantic `>=2.14.2` در metadata لازم‌اند. `/api/ops/preflight` نسخه‌ها را بررسی می‌کند. تا وقتی DNS/دریافت بسته‌ها در محیط نصب اصلاح‌شده و regression suite اجرا نشده، نصب فعلی را deploy-ready تلقی نکن.

## پیش از استفادهٔ عمومی

License/IP، vulnerability DB scan، hash-locked dependencies، میزبان Cloud-only بدون هزینهٔ اجباری، region/retention، TLS/auth/rate-limit/abuse/rollback، شیوه‌نامهٔ رسمی جشنواره و ارزیابی مستقل هنوز کامل نیستند. وضعیت build `PARTIAL_INTERNAL_ALPHA` است.


## یادداشت نسخهٔ ۰٫۸٫۱

این آلفا دو اصلاح بازتولیدپذیری ابزارهای تست را شامل می‌شود. پیش از اجرای رابط، اسکریپت `laptop_scripts/01-Prepare-Fahmyar.ps1` در بستهٔ تحویل لپ‌تاپ باید کف نسخهٔ FastAPI و Pydantic را نصب و بررسی کند. اجرای محلی فقط برای توسعه است؛ runtime محصول Cloud-only باقی می‌ماند.
