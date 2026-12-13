# کنترل دسترسی برای preview ابری — 0.9.4-alpha

## متغیرهای محیطی

- `FAHMYAR_REQUIRE_ACCESS_AUTH=1`
- `FAHMYAR_ACCESS_USERNAME=<نام کاربری دلخواه>`
- `FAHMYAR_ACCESS_PASSWORD=<رمز تصادفی قوی و یکتا>`

هر سه مقدار باید در secret/environment settings میزبان تنظیم شوند؛ هیچ credential را داخل سورس، فایل YAML عمومی، Git یا مرورگر قرار ندهید.

## رفتار

- در حالت توسعهٔ محلی، اگر هیچ متغیر auth تنظیم نشده باشد، برنامه مانند قبل باز است.
- با `FAHMYAR_REQUIRE_ACCESS_AUTH=1`، نبود نام کاربری یا رمز عبور باعث 503 و fail-closed می‌شود.
- اگر فقط یکی از credentialها تنظیم شده باشد، سرویس باز نمی‌شود.
- تمام مسیرها به‌جز `GET /api/health` به Basic Auth نیاز دارند.
- احراز هویت قبل از خواندن body اجرا می‌شود؛ درخواست unauthenticated حتی body چندرسانه‌ای را buffer نمی‌کند.
- پاسخ‌های 401/503 دارای `Cache-Control: no-store` و security headers هستند.

## محدودیت‌ها و پیش‌شرط‌ها

- Basic Auth فقط پشت HTTPS استفاده شود؛ هرگز credential را روی HTTP عمومی ارسال نکنید.
- `/api/health` عمداً برای health check عمومی است و فقط وضعیت کلی سرویس و شمارنده/نسخه را می‌دهد.
- این پیاده‌سازی جایگزین rate limiting توزیع‌شده، WAF، MFA، user management یا audit log نیست.
- برای Render Free تک‌نمونه‌ای، این فقط یک لایهٔ preview access control است؛ قبل از production باید rate limiting و امنیت میزبان تکمیل شود.
