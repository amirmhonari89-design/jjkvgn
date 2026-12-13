# دروازهٔ امنیت و منابع — MRE (2026-12-13)

## موارد پیاده‌شده در شاخهٔ mre-d-governance-resource

- رسید رضایت HMAC-SHA256 با اتصال به principal، session، digest محتوا، provider، model، مقصد HTTPS، هدف و allowlist فیلدها.
- TTL حداکثر 300 ثانیه؛ پیش‌فرض 180 ثانیه.
- مصرف nonce به‌صورت اتمیک با BEGIN IMMEDIATE و کلید یکتا.
- آزمون دستکاری توکن، انقضا، mismatch محتوا/مقصد و replay.
- admission lease اتمیک برای workerها در SQLite مشترک روی یک میزبان.
- اتصال authorization gateway به policy checks و رسید معتبر؛ هیچ درخواست شبکه‌ای از این ماژول ارسال نمی‌شود.

## مرزهای باز و غیرقابل‌ادعای PASS

1. SQLite فقط processهای دارای فایل‌سیستم مشترک روی یک میزبان را هماهنگ می‌کند. این distributed lock برای چند میزبان/replica نیست.
2. استقرار چند replica به backend اتمیک مشترک و قابل‌اعتماد نیاز دارد؛ تا وقتی آن backend انتخاب، تنظیم و با failure injection آزمون نشده، cross_replica_global_limit_enforced=false باقی می‌ماند.
3. caller باید context را از هویت احراز‌شده و session سمت سرور بسازد؛ کلاینت نباید principal/session یا digest مورد انتظار را تعیین کند.
4. providerها ثبت نشده‌اند و invoke_provider عمداً غیرفعال است. authorization success در تست فقط مسیر gate را می‌سنجد و ارسال شبکه‌ای را فعال نمی‌کند.
5. این رسید تنها شرط ارسال خارجی نیست: هزینهٔ اجباری صفر، region، retention/deletion، terms/training، مقصد و مجوز ارائه‌دهنده باید با شواهد جداگانه تأیید شوند.
6. Basic Auth و auth preview فعلی جایگزین سامانهٔ هویت production، MFA، rate limiting توزیع‌شده، WAF یا audit logging نیست.

## پیکربندی admission تک‌میزبان

- FAHMYAR_GLOBAL_STATE_DB مسیر فایل SQLite روی storage مشترک همان میزبان است.
- FAHMYAR_GLOBAL_WORKER_LIMIT سقف workerهای فعال در آن فایل است (1 تا 128).
- در نبود این متغیرها، برنامه به semaphore درون-process برمی‌گردد و در خروجی per_process_semaphore_only را گزارش می‌کند.
- مسیر SQLite باید writable و پایدار در طول عمر یک میزبان باشد؛ filesystem شبکه‌ای/چند replica بدون آزمون سازگاری و locking مجاز فرض نمی‌شود.

## تصمیم

- Provider egress: DISABLED
- Shared-host admission: IMPLEMENTED, awaiting CI
- Cross-replica admission: BLOCKED
- Production identity and hosted secret management: NOT_VALIDATED
