# یادداشت انتشار — Fahmyar 0.9.8-alpha

## تمرکز انتشار

سخت‌سازی صحت و پایداری موتور ریاضی (G1)، با اصلاح چند false-negative در verifier و گسترش آزمون‌های worker ایزوله.

## تغییرات مهم

- اضافه شدن discriminant صفر به خروجی معادلهٔ درجه‌دو با ریشهٔ تکراری.
- تشخیص محدودیت دامنه بر پایهٔ parser امن به‌جای جست‌وجوی خام علامت تقسیم.
- مقایسهٔ ساختاری عامل‌های exclusion برای حفظ دامنهٔ اصلی در `symbolic.cancel` و `symbolic.simplify`.
- ۲۴ تست جدید شامل آزمون‌های tampering، ضرایب کسری، ۱۸ معادلهٔ درجه‌دو و timeout.
- گسترش resource benchmark به ۱۱ workload.
- افزودن ابزار probe native Windows Job Object برای اجرا در میزبان Windows.
- refresh کاتالوگ ۱۲۶ عملیات: ۱۲۶ fixture حل‌شده و ۱۲۶ verifier pass (فقط در نمونه‌های موجود).

## وضعیت

۸۲۹ تست و ۱۰ subtests موفق در محیط ممیزی Linux/POSIX. G1 هنوز به دلیل نیاز به native Windows، host load، multi-process capacity و بررسی مستقل worst-case در وضعیت PARTIAL است. این نسخه production-ready نیست.
