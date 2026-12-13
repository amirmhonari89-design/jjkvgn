# گزارش Batch 12 — اصلاح حریم خصوصی reasoning داخلی

**نسخه:** 0.9.1-alpha  
**تاریخ:** 2026-12-11  
**مبنای کار:** بستهٔ Batch 11 و کد موجود در `fahmyar_core/cognitive/`

## یافته

در مسیر Cognitive Agent، فیلد `reasoning_content` دریافتی از provider در پیام assistant مربوط به tool-call قرار می‌گرفت و می‌توانست در history نشست volatile ذخیره و در نوبت بعدی به provider ارسال شود. این رفتار با قرارداد همان ماژول که reasoning داخلی نباید در حافظهٔ نشست نگهداری شود، ناسازگار بود.

## اصلاحات اعمال‌شده

1. `_save_turn` فقط پیام کاربر و پاسخ قابل‌نمایش assistant را ذخیره می‌کند.
2. در مسیر tool-call، `reasoning_content` از پیام continuation حذف شده و به دور بعدی provider فرستاده نمی‌شود.
3. provider streaming دیگر reasoning deltaها را در پیام نهایی تجمیع نمی‌کند؛ deltaهای متن قابل‌نمایش و tool-callها طبق قرارداد باقی می‌مانند.
4. session store در دفاع در عمق، فیلدهای اضافی از جمله `reasoning_content` را ذخیره نمی‌کند.
5. نسخهٔ محصول به `0.9.1-alpha` افزایش یافت.

## آزمون‌های جدید

- reasoning marker در stream provider نباید در event نهایی ظاهر شود.
- reasoning marker در tool-call نباید در continuation provider وجود داشته باشد.
- reasoning marker نباید در history نشست یا پاسخ نهایی ذخیره شود.
- session store باید فیلد داخلی اضافی را حذف کند.
- streaming agent نیز نباید reasoning داخلی را در پاسخ یا history نگه دارد.

## شواهد اجرای محلی در محیط ممیزی

| بررسی | نتیجه |
|---|---:|
| Python / pytest | 765 passed، 10 subtests passed |
| compileall | موفق |
| رجیستری solver و verifier | 126/126، صفر مورد جاافتاده |
| parity فایل‌های رابط | 4/4 موفق |
| SHA-256 manifest | 423 فایل، صفر خطا |

## محدوده و محدودیت ادعا

این اصلاح فقط رفتار داخلی فهم‌یار را پوشش می‌دهد: برنامه reasoning داخلی را ذخیره یا در نوبت بعدی ارسال نمی‌کند. این گزارش دربارهٔ retention یا logging سمت provider بیرونی ادعایی ندارد. همچنین نصب و آزمون روی کف نسخه‌های FastAPI/Pydantic، vulnerability scan با feed به‌روز، اجرای واقعی Windows، استقرار Cloud-only و ارزیابی مستقل شخص ثالث همچنان انجام‌نشده‌اند.
