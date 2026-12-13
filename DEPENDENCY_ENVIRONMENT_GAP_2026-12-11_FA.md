# گزارش شکاف محیط وابستگی‌ها — 2026-12-11

## خلاصه

کد و تست‌ها در محیط ممیزی فعلی اجرا شدند، اما نسخه‌های نصب‌شدهٔ FastAPI و Pydantic از کف نسخه‌های اعلام‌شده در `pyproject.toml` پایین‌ترند. بنابراین نتیجهٔ pytest برای اثبات سازگاری با کف وابستگی‌های محصول کافی نیست.

## مقایسهٔ نسخه‌ها

| وابستگی | کف اعلام‌شده | نسخهٔ نصب‌شده در محیط ممیزی | وضعیت |
|---|---:|---:|---|
| FastAPI | >=0.163.2 | 0.128.2 | BELOW FLOOR |
| Pydantic | >=2.14.2 | 2.13.5 | BELOW FLOOR |
| SymPy | ==1.14.0 | 1.14.0 | MATCH |
| mpmath | ==1.3.0 | 1.3.0 | MATCH |
| jsonschema | >=4.22,<5 | 4.26.0 | WITHIN RANGE |
| Uvicorn | >=0.30,<1 | 0.48.0 | WITHIN RANGE |

نسخه‌های حداقل اعلام‌شده روی PyPI وجود دارند: FastAPI 0.163.2 در 17 نوامبر 2026 و Pydantic 2.14.2 در 29 اکتبر 2026 منتشر شده‌اند. این صرفاً وجود نسخه را تأیید می‌کند، نه اجرای موفق پروژه روی آن‌ها. در صفحهٔ PyPI برای فایل‌های FastAPI 0.163.2، provenance منتشرشده نمایش داده نشده است؛ برای Pydantic 2.14.2، PyPI provenance را نمایش می‌دهد. این تفاوت باید در انتخاب نسخهٔ قفل‌شده و policy زنجیرهٔ تأمین بررسی شود.

## اجرای pip check

`python -m pip check` در محیط مشترک ممیزی یک تعارض نشان داد:

- moviepy 2.2.1 به Pillow کمتر از 12 نیاز دارد؛ محیط فعلی Pillow 12.3.0 دارد.
- moviepy جزو وابستگی‌های مستقیم پروژه نیست؛ این تعارض به‌تنهایی نقص dependency closure فهم‌یار را ثابت نمی‌کند، اما محیط مشترک به‌صورت کلی clean نیست.

## وضعیت امنیت زنجیرهٔ تأمین

- `pip-audit` نصب/در دسترس نبود؛ vulnerability database scan در این نوبت `NOT_RUN` است.
- صفحهٔ PyPI برای FastAPI 0.163.2 و 0.167.0 می‌گوید فایل‌های release بدون provenance منتشر شده‌اند؛ این به‌تنهایی اثبات compromise نیست، اما یک شکاف attestation است. برای Pydantic 2.14.2، PyPI provenance را نشان می‌دهد.
- SBOM مشاهده‌شده در `reports/SBOM_RUNTIME_OBSERVED_v1.0.json` فقط closure محیط فعلی را نشان می‌دهد و lockfile نیست.
- lockfile جامع با hash، امضای بسته و provenance build هنوز موجود نیست.
- انتخاب مجوز پروژه همچنان `NOT_SET` است.

## اقدام لازم قبل از release candidate

1. ساخت محیط تمیز با Python 3.12 و نصب دقیق کف نسخه‌های `pyproject.toml` از منبع معتبر، با hash verification.
2. اجرای کامل pytest، compileall، UI parity و verifier coverage در همان محیط.
3. اجرای vulnerability scan به‌روز و ذخیرهٔ خروجی خام.
4. تولید lockfile و SBOM قابل‌بازتولید؛ تفکیک dependency closure تست از runtime.
5. عدم کاهش کف نسخه‌ها فقط برای تطبیق با محیط ممیزی فعلی؛ تغییر کف نیازمند تصمیم فنی و regression review است.

## منابع نسخه‌ها

- FastAPI 0.163.2: https://pypi.org/project/fastapi/0.163.2/
- FastAPI 0.167.0: https://pypi.org/project/fastapi/0.167.0/
- Pydantic 2.14.2: https://pypi.org/project/pydantic/2.14.2/
- Pydantic 2.14.4: https://pypi.org/project/pydantic/2.14.4/
