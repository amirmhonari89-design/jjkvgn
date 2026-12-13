# گزارش آزمون بستهٔ ممیزی مستقل — Fahmyar 0.9.7-alpha

- نسخه: `0.9.7-alpha`
- فرمان: `python -m pytest -q`
- نتیجهٔ اجرای واقعی بستهٔ sanitized: **721 passed، 10 subtests passed در 30.18 ثانیه**.
- نتیجهٔ اجرای کامل کپی پروژه: **805 passed، 10 subtests passed**.
- پنج فایل آزمون حذف‌شده به علت وابستگی مستقیم به دادهٔ خصوصی TASK-010: `test_task010_registries.py`، `test_coverage_r6_structure.py`، `test_independent_first_error_oracle.py`، `test_independent_v12_oracle.py` و `test_source_reconstruction.py`.
- این تست‌های حذف‌شده `NOT_RUN (private data excluded)` هستند؛ PASS فرض نمی‌شوند.
- محدودیت محیط: FastAPI/Pydantic نصب‌شده پایین‌تر از کف اعلام‌شده‌اند؛ dependency floor و vulnerability scan تأیید نشده‌اند.
- آزمون native Windows Job Object و host-level load test اجرا نشده‌اند.
