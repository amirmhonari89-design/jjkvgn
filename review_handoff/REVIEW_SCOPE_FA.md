# محدودهٔ ممیزی مستقل فهم‌یار — Code-only v0.9.7-alpha

## پرسش ممیزی

آیا معماری، موتور 126 عملیاتی، verifierها، Cognitive Agent، API، رابط وب و مرزهای امنیت/حریم خصوصی از نظر طراحی و پیاده‌سازی ایراد منطقی، fail-open، تناقض نتیجه، افشای داده یا ناسازگاری قرارداد دارند؟

## محدودهٔ شامل‌شده

- `fahmyar_core/`: engine، math workbench، advanced math، verifier policy، planner، typed IR، API، conversation و Cognitive Agent.
- `tests/`: تست‌های synthetic و regression؛ پنج فایل آزمون وابسته به دادهٔ خصوصی TASK-010 حذف شده‌اند.
- `tools/`: audit/benchmark scripts؛ برخی ابزارها نیازمند ورودی‌های خارج از بسته‌اند و نباید بدون فایل ورودی اجرا شوند.
- UI assets، schemaهای رسمی، گزارش SBOM/dependency و gate matrix.

## شواهد فعلی که باید مستقل راستی‌آزمایی شوند

- 126 solver operation و 126 verifier route.
- Batch 12: عدم نگهداری/بازارسال `reasoning_content` داخلی.
- Batch 14: پاسخ نهایی math در صورت verified از خروجی ساختاریافتهٔ ابزار ساخته می‌شود؛ هر وضعیت غیر verified fail-closed است.
- Batch 15: verifier ریشهٔ دوم گنگ با نماد solver هماهنگ شده است.
- Batch 16: Basic Auth اختیاری و fail-closed برای preview؛ احراز هویت قبل از خواندن body.
- Batch 17: متن رضایت بیرونی با رفتار واقعی reasoning و محدودیت retention سمت provider هماهنگ است.
- Batch 18: status gateway محلی از Cognitive provider جداست.
- Batch 19: verifier شش fixture قبلی unknown را در دامنهٔ مشخص به pass می‌رساند؛ parser قیدهای دامنه را حفظ می‌کند؛ API/chat از worker ایزوله با سقف CPU/RAM/time و دو slot استفاده می‌کنند؛ benchmark synthetic منابع و آزمون concurrency اضافه شده‌اند.
- شواهد build کامل 0.9.7-alpha: 805 pytest + 10 subtests؛ بستهٔ sanitized نسخهٔ جاری ساخته شده است: 721 passed و 10 subtests؛ پنج فایل وابسته به دادهٔ خصوصی از آن حذف شده‌اند.

## مواردی که این بسته پوشش نمی‌دهد

- هیچ TASK-010 Dataset/Vector، رکورد user-submitted یا برچسب دانش‌آموزی در این بسته نیست.
- blind/generalization، educational effectiveness و human-label agreement قابل تأیید از این بسته نیست.
- cloud deployment، هزینه/region واقعی، retention سمت provider، TLS و رفتار میزبان اجرا نشده‌اند.
- dependency floor اجرا نشده و vulnerability scan `NOT_RUN` است.
- آزمون native Windows Job Object، host-level load test و بدترین حالت ورودی‌های معتبر اجرا نشده‌اند؛ Linux benchmark را نباید به Windows یا cloud تعمیم داد.
- مجوز پروژه `NOT_SET` است؛ این بسته مجوز انتشار یا استفادهٔ تجاری ایجاد نمی‌کند.

## پرسش‌های الزامی برای بازبین

1. آیا solver و verifier برای هر عملیات واقعاً مستقل‌اند یا ممکن است همان فرض/باگ را مشترک داشته باشند؟
2. آیا `unknown` و `fail` در همهٔ مسیرهای API/Agent به‌درستی از پاسخ قطعی جلوگیری می‌کنند؟
3. آیا مدل زبانی می‌تواند خروجی verified را در JSON یا stream با عدد متفاوت جایگزین کند؟
4. آیا هیچ مسیر reasoning، attachment، secret یا ورودی خام به history/log/error ناخواسته راه پیدا می‌کند؟
5. آیا parserها، symbolic kernels، API body limits و ابزارها در ورودی مرزی/حجیم شکست امن دارند؟
6. آیا Basic Auth در همهٔ مسیرها به‌درستی اعمال می‌شود و پیش از خواندن body اجرا می‌شود؟
7. حداقل پنج counterexample مستقل synthetic بسازید؛ هر مورد را به یک تست regression قابل تکرار تبدیل یا پیشنهاد کنید.
8. آیا package، manifests، UI parity و runbook با کد جاری سازگارند؟

## روش

کد را مستقل بخوانید، تست‌های قابل‌اجرا را با نسخهٔ محیط ثبت کنید، از شبکه/حساب/credential خارج بسته استفاده نکنید، حداقل پنج counterexample synthetic بسازید، و هر یافته را با severity، file:line، reproduction، impact، confidence و patch recommendation ثبت کنید.
