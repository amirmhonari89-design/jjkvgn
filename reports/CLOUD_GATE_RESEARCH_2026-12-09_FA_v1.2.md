# پژوهش Gate ابری و هزینهٔ صفر — بازبینی 2026-12-09

## حکم فعلی

`G3_CLOUD_PRIVACY_AND_OPERATIONS = BLOCKED`  
هیچ سرویس‌دهنده‌ای در حال حاضر به‌عنوان میزبان محصول نهایی تأیید نمی‌شود. هیچ حساب، credential، payment method، deployment یا ارسال داده انجام نشده است.

## گزینه‌ها

### Cloudflare Workers + Python ASGI / FastAPI

- سند رسمی Cloudflare می‌گوید FastAPI در Python Workers از طریق ASGI پشتیبانی می‌شود.
- Workers Free شامل 100,000 request/day، 10 ms CPU/request و 128 MB RAM است.
- Workerهای جدید observability را به‌صورت پیش‌فرض فعال دارند؛ لاگ‌ها می‌توانند شامل invocation، error و custom logs باشند. سقف retention در مستند Logs هفت روز است و در صورت نبود Customer Metadata Boundary ممکن است در مراکز جهانی ذخیره شوند.
- قیمت Observability از 1 دسامبر 2026 به مدل حساب‌محور تغییر کرده: Free شامل 0.5 GB/day ingestion و 7-day retention است.
- Regional Services برای Worker روی custom domain به entitlement سازمانی/Enterprise نیاز دارد؛ این با هزینهٔ اجباری صفر سازگار نیست.
- `wrangler` و `workers-py` در محیط فعلی نصب نیستند؛ `pywrangler dev` اجرا نشده است.
- بنچمارک محلی `analyze()` median≈0.21 ms/p95≈0.39 ms و FastAPI TestClient median≈3.21 ms/p95≈5.63 ms در 300 درخواست داشت؛ max مشاهده‌شده 17.04 ms. این اعداد محلی‌اند و CPU time در Worker را اندازه‌گیری نمی‌کنند. به‌خصوص با سقف 10ms Free، آزمون واقعی Worker شرط لازم است.
- نتیجه: فقط نامزد prototype با دادهٔ مصنوعی؛ برای دادهٔ واقعی دانش‌آموز تأیید نشده.

### Vercel Hobby + Python Functions

- Python runtime در مستند جاری Vercel در حالت Beta و روی همهٔ planها معرفی شده و FastAPI را پشتیبانی می‌کند.
- Hobby رایگان است اما برای personal/non-commercial use تعریف شده و Vercel می‌تواند محتوا را حذف/غیرفعال کند.
- Terms فعلی می‌گوید در Hobby/trial Pro، محتوا ممکن است برای آموزش مدل‌های AI و به‌اشتراک‌گذاری با اشخاص ثالث جهت توسعه/آموزش مدل استفاده شود؛ این برای ورودی دانش‌آموزی قابل‌قبول نیست.
- Function region پیش‌فرض `iad1` (Washington, D.C.) است؛ docs امکان تعیین `regions` را توضیح می‌دهند، اما account/plan/region behavior در حساب واقعی بررسی نشده است.
- نتیجه: برای هر نوع دادهٔ واقعی دانش‌آموز `REJECTED`; برای prototype صرفاً synthetic تنها پس از بررسی ToS/account/region مجدداً قابل بررسی است. در این نسخه انتخاب نشده.

### Koyeb

- Free instance محدود و scale-to-zero است؛ اما راهنمای رسمی pricing می‌گوید برای جلوگیری از سوءاستفاده کارت بانکی لازم است و مبلغ pre-authorization را توضیح می‌دهد.
- نتیجه: `REJECTED` تحت قید بدون کارت/پرداخت اجباری.

### Deno Deploy

- مستندات می‌گویند سرویس در آوریل 2027 sunset می‌شود؛ در دورهٔ اولیهٔ public beta نیز uptime guarantee ندارد.
- runtime محصول فعلی Python/FastAPI است و Deno به بازنویسی یا آداپتور دیگر نیاز دارد.
- نتیجه: برای وابستگی اصلی پروژه انتخاب نمی‌شود.

## منابع رسمی بررسی‌شده

1. Cloudflare FastAPI on Python Workers: https://developers.cloudflare.com/workers/languages/python/packages/fastapi/ (last updated 2026-06-22)
2. Cloudflare Workers limits: https://developers.cloudflare.com/workers/platform/limits/ (last updated 2026-11-25)
3. Cloudflare Workers Logs: https://developers.cloudflare.com/workers/observability/logs/workers-logs/ (last updated 2026-12-08)
4. Cloudflare Observability pricing: https://developers.cloudflare.com/observability/pricing/ (pricing effective 2026-12-01)
5. Cloudflare Regional Services: https://developers.cloudflare.com/data-localization/regional-services/ (last updated 2026-07-23)
6. Cloudflare Workers localization: https://developers.cloudflare.com/data-localization/how-to/workers/ (last updated 2026-07-23)
7. Vercel Python runtime: https://vercel.com/docs/functions/runtimes/python (last updated 2026-01-30)
8. Vercel regions: https://vercel.com/docs/functions/configuring-functions/region (last updated 2026-01-05)
9. Vercel Terms: https://vercel.com/legal/terms (last updated 2026-10-19)
10. Koyeb Pricing FAQ: https://www.koyeb.com/docs/faqs/pricing
11. Deno Deploy pricing/limits: https://docs.deno.com/deploy/pricing_and_limits/ (last updated 2026-11-12)

## توقف و بازشدن Gate

برای بازکردن G3 لازم است: account/plan واقعی با eligibility مجاز؛ اثبات بدون کارت و بدون هزینهٔ الزامی؛ اجرای `pywrangler dev` و deploy فقط با approval موردی؛ درخواست/پاسخ از client مستقل؛ log و retention و region بررسی‌شده؛ abuse limits و rollback؛ و فقط دادهٔ مصنوعی تا تأیید کامل privacy. هیچ ارتقای پولی یا fallback به پرداخت مجاز نیست.
