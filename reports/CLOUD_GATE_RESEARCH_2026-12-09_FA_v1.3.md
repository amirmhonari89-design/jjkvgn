# ممیزی امکان‌سنجی Cloud-only / صفرهزینه — 2026-12-09، نسخهٔ 1.3

## نتیجه

`G3_CLOUD_PRIVACY_AND_OPERATIONS = BLOCKED`؛ هیچ provider انتخاب یا deployment انجام نشده است.

## اندازه‌گیری تازهٔ محلی

`tools/benchmark_engine.py` روی process توسعه اجرا شد: 1000 اجرای مستقیم برای معادلهٔ معمولی و 1000 اجرای مستقیم برای مثال کسری، به‌علاوهٔ 150 POST از طریق FastAPI TestClient. در گزارش JSON، typical direct median≈0.208ms/p95≈0.353ms؛ fraction direct median≈0.168ms/p95≈0.258ms؛ TestClient median≈2.99ms/p95≈3.64ms، max≈10.60ms و 150/150 پاسخ HTTP 200 ثبت شد.

این اعداد CPU فرایند محلی و TestClient هستند و با Workers CPU accounting قابل قیاس مستقیم نیستند. در نتیجه سقف 10ms Workers Free هنوز اثبات نشده؛ حداکثر مشاهده‌شدهٔ محلی در TestClient هم از 10ms اندکی عبور کرده، پس ریسک tail latency/CPU پابرجاست.

## گزینه‌ها

### Cloudflare Workers + Python ASGI/FastAPI

سازگاری فنی Python Workers/FastAPI از طریق ASGI در مستندات رسمی آمده است. Workers Free حدود 100,000 درخواست روزانه، 10ms CPU هر درخواست و 128MB حافظه دارد. Observability برای Workerهای جدید به‌طور پیش‌فرض فعال است؛ سیاست لاگ، retention، metadata boundary و تنظیم خاموشی باید روی deployment واقعی آزموده شوند. Regional Services برای ضمانت محلی‌سازی پردازش به قابلیت سازمانی/Enterprise وابسته است و با قید هزینهٔ اجباری صفر سازگار فرض نمی‌شود.

در محیط حاضر `wrangler`, `workers-py` و `workers-runtime-sdk` نصب نیستند؛ `pywrangler dev` و deployment اجرا نشده‌اند. بنابراین فقط نامزد prototype با دادهٔ مصنوعی است، نه میزبان تأییدشده برای دادهٔ دانش‌آموز.

### Vercel Hobby

Python runtime/FastAPI از نظر فنی پشتیبانی می‌شود، اما محدودیت Hobby برای کاربرد شخصی/غیرتجاری و شرایط Terms در مورد استفاده از محتوا برای توسعه/آموزش AI و اشتراک محتوا، آن را برای دادهٔ واقعی دانش‌آموز نامناسب می‌کند. برای synthetic-only نیز eligibility، region و Terms همان حساب باید پیش از استفاده بررسی شوند.

### Koyeb و Deno

Koyeb در مسیر فعال‌سازی Free نیاز کارت/پیش‌مجوز را مطرح می‌کند و با قید بدون کارت رد می‌شود. Deno Deploy به دلیل sunset اعلام‌شده و نبود تضمین uptime در دورهٔ اولیه، برای وابستگی اصلی رد شده است.

## شرط بازگشایی G3

1. اثبات $0 total mandatory cost و بدون کارت/اعتبار/ارتقای خودکار.
2. اجرای واقعی Python Worker با همان wheel/کد، client مستقل و نمونه‌های synthetic.
3. ثبت CPU time خود Worker، cold start، memory، timeout، quota exhaustion و failure state.
4. بررسی `observability.enabled=false` یا logging policy دقیق، retention، access control، metadata boundary و region.
5. rollback و راه backup demo.
6. هیچ دادهٔ واقعی دانش‌آموز تا تأیید privacy و مقررات وارد نشود.

## منابع رسمی

- Cloudflare FastAPI on Python Workers: https://developers.cloudflare.com/workers/languages/python/packages/fastapi/
- Cloudflare Workers limits: https://developers.cloudflare.com/workers/platform/limits/
- Cloudflare Workers Logs: https://developers.cloudflare.com/workers/observability/logs/workers-logs/
- Cloudflare Observability pricing: https://developers.cloudflare.com/observability/pricing/
- Cloudflare Regional Services: https://developers.cloudflare.com/data-localization/regional-services/
- Vercel Python runtime: https://vercel.com/docs/functions/runtimes/python
- Vercel Terms: https://vercel.com/legal/terms
- Koyeb pricing FAQ: https://www.koyeb.com/docs/faqs/pricing
- Deno Deploy pricing/limits: https://docs.deno.com/deploy/pricing_and_limits/

**تصمیم:** `PROVIDER_SELECTED=NONE`; `DEPLOYMENT=NOT_RUN`; `REAL_STUDENT_DATA_ALLOWED=NO`.
