# گزارش آمادگی پیش از اجرای اولیه روی لپ‌تاپ

**کاندید:** فهم‌یار `0.8.1-alpha`  
**تصمیم:** `PARTIAL — READY_FOR_CONTROLLED_LOCAL_PREPARATION_ONLY`

## آماده است

- سورس نسخه‌دار و wheel قابل ساخت.
- PowerShell runbook در بستهٔ لپ‌تاپی: preflight، استخراج و SHA، venv، نصب از PyPI عمومی، pytest/API/Planner/oracle و preview loopback.
- اجرای کامل 462 تست از checkout پاک بدون نصب editable.
- ابزارهای ممیزی مستقیم از checkout قابل اجرا هستند.
- حفظ مرجع مادر و کاتالوگ اصلی؛ تغییرها در delta جدا.

## پیش‌نیاز توقف قبل از اجرای رابط

1. SHA-256 کد باید تطبیق کند.
2. Python باید 3.11+ نسخهٔ 64بیتی باشد.
3. نصب وابستگی از PyPI عمومی باید کامل شود.
4. FastAPI باید >=0.163.2 و Pydantic >=2.14.2 باشد.
5. `pip check` باید موفق باشد.
6. regression suite باید بدون شکست باشد.

اگر هر شرطی fail شد، رابط را اجرا نکن.

## وضعیت امنیت supply-chain

در محیط سازنده، FastAPI=0.128.2 و Pydantic=2.13.5 بودند؛ کمتر از کف نسخه. نصب به نسخه‌های اصلاح‌شده به علت DNS/network انجام نشد. پس محیط سازنده برای release/deploy امن تأیید نشده است. کد فقط در بستهٔ آلفا و با preflight fail-closed تحویل می‌شود.

## وضعیت ارزیابی

G0=`PARTIAL/UNKNOWN`; G1=`PARTIAL`; G2=`NOT_RUN`; G3=`BLOCKED`; G4=`NOT_RUN`.

## حد استفاده

اجرای روی لپ‌تاپ صرفاً توسعه، تست و دمو loopback است. طبق الزام Cloud-only، این اجرا جایگزین میزبان محصول نیست. هیچ پورت عمومی، port-forward، حساب پولی یا سرویس پولی نباید فعال شود.
