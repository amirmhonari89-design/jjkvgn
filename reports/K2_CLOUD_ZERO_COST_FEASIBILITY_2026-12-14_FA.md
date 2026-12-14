# K2 — امکان‌سنجی Cloud-only با هزینهٔ اجباری صفر

**وضعیت:** معماری قابل‌انتقال آمادهٔ بررسی است؛ استقرار تولیدی هنوز مسدود و انجام‌نشده است.

## گزینه‌هایی که بررسی شدند

### Oracle Cloud Always Free — تنها نامزد compute جدی در این بررسی
مستندات رسمی Oracle برای Ampere A1 تا ۱۵۰۰ ساعت OCPU و ۹۰۰۰ ساعت GB در ماه (معادل ۲ OCPU و ۱۲ GB RAM) و ۲۰۰ GB Block Volume در محدودهٔ Always Free اعلام می‌کند. منابع باید در Home Region ایجاد شوند و خطای out-of-host-capacity ممکن است رخ دهد. ثبت‌نام Oracle کارت اعتباری یا بدهیِ واجدشرایط برای احراز حساب می‌خواهد. بنابراین امکان بالقوهٔ اجرای FastAPI و workerهای SymPy وجود دارد، اما دسترسی منطقه‌ای، ظرفیت و پذیرش شرایط حساب پیش از انتخاب باید مستقلاً تأیید شود.

### Render Free — برای سرویس دائمی و اجرایی این پروژه مناسب نیست
سرویس وب Free پس از ۱۵ دقیقه بی‌ترافیکی متوقف می‌شود؛ راه‌اندازی دوباره حدود یک دقیقه زمان می‌برد و تغییرات فایل‌سیستم محلی پس از spin-down از بین می‌رود. مستندات Render نیز Free compute را برای production توصیه نمی‌کند.

### Supabase Free — فقط یک گزینهٔ کمکی برای دیتابیس، نه compute قابل‌اتکای بدون وقفه
پلن رایگان سقف ۵۰۰ MB دیتابیس برای هر پروژه دارد و پروژهٔ کم‌فعالیت می‌تواند پس از حدود هفت روز pause شود. بنابراین نباید آن را بدون آزمون و سیاست بازیابی به‌عنوان پایگاه‌دادهٔ حیاتی چند replica فرض کرد.

## تصمیم معماری فعلی
- هیچ provider، حساب ابری، secret یا سرویس خارجی فعال نشده است.
- PostgreSQL backend در کد اختیاری است؛ فقط با `FAHMYAR_GLOBAL_STATE_DSN` فعال می‌شود و در حالت خطا به semaphore محلی downgrade نمی‌کند.
- برای production باید PostgreSQL واقعی، چند replica، قطع اتصال، failover، worker admission و بازیابی آزموده شود.
- Always Free به معنی تضمین ظرفیت در هر منطقه یا SLA تولیدی نیست. از Pay As You Go، منابع خارج از سهمیه و سرویس‌های پولی استفاده نخواهد شد.
- به دلیل عدم دسترسی به حساب و عدم تأیید نهایی شرایط منطقه/حساب، هیچ deployی انجام نشده است.

## منابع رسمی
- Oracle Always Free resources: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- Oracle Free Tier & account payment verification: https://www.oracle.com/cloud/free/
- Render free spin-down: https://render.com/articles/do-render-apps-sleep-or-have-cold-starts
- Supabase Free project pausing: https://supabase.com/docs/guides/platform/free-project-pausing
- Supabase Free quotas: https://supabase.com/docs/guides/platform/billing-on-supabase
