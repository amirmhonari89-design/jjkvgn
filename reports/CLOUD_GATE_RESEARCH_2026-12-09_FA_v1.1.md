# گزارش به‌روزشدهٔ امکان‌سنجی Cloud-only فهم‌یار — 2026-12-09 (v1.1)

**شناسه:** KMX-CLOUD-20261209-001-R1
**روش:** بازبینی اسناد رسمی Cloudflare در ۹ دسامبر ۲۰۲۶؛ بدون ساخت حساب، اتصال token، انتشار عمومی یا ارسال داده.

## نتیجه

Cloudflare Workers از نظر فنی اجرای FastAPI روی Python Workers را پشتیبانی می‌کند، و پلن Workers Free با قیمت پایهٔ `$0/mo` معرفی شده است. اما برای G3 در وضعیت فعلی پذیرفته نمی‌شود. سقف Free برابر ۱۰۰هزار درخواست در روز، ۱۰ ms CPU برای هر درخواست و ۱۲۸ MB حافظه است؛ زمان CPU واقعی فهم‌یار در Workers هنوز `NOT_RUN` است. نبود نیاز به کارت/روش پرداخت نیز از منابع بررسی‌شده اثبات نشده (`UNKNOWN`).

مانع مهم منطقه و حریم خصوصی: Regional Services یک Enterprise add-on است و Workers regionalization فقط اجرای Worker را محدود می‌کند؛ کد و secretهای Worker همچنان globally deployed هستند. همچنین درخواست‌های outbound به سرویس‌های دیگر الزاماً با همان محدودیت منطقه‌ای پوشش داده نمی‌شوند. این گزینه با شرط سخت‌گیرانهٔ منطقه/کمینه‌سازی انتقال هنوز تأیید نیست.

## یافته‌های تأییدشده

| موضوع | واقعیت منبع رسمی در تاریخ بررسی | وضعیت پروژه |
|---|---|---|
| FastAPI | Python Workers از ASGI adapter پشتیبانی می‌کند و FastAPI قابل اجراست. | پشتیبانی فنی؛ runtime خود فهم‌یار `NOT_RUN` |
| قیمت پایه | Workers Free برابر `$0/mo` است. | قیمت پایه `PASS`؛ نبود کارت `UNKNOWN` |
| سهمیه | 100,000 درخواست/روز؛ 10 ms CPU/request؛ 128 MB RAM؛ Worker size 64 MiB. | Known limits؛ آزمون CPU محصول `NOT_RUN` |
| Region | Regional Services یک Enterprise add-on است؛ با صفر هزینهٔ اجباری تضمین نشده. | `BLOCKED` |
| Code/secrets | code و secrets در دیتاسنترهای Cloudflare globally deployed می‌شوند؛ region فقط execution را محدود می‌کند. | ریسک code residency؛ برای دادهٔ حساس تأیید نیست |
| Logs/Observability | Workerهای جدید به‌طور پیش‌فرض Observability روشن دارند؛ logs شامل invocation، custom logs و errors هستند. | `PRIVACY_RISK` تا وقتی خاموشی و اثر آن تست شود |
| قیمت‌گذاری Logs پس از 1 Dec 2026 | Workers Logs وارد مدل Observability pricing شده؛ Free allowance برابر 0.5 GB/day ingestion با 7-day retention در سطح حساب است. هزینه به حجم داده و storage تعلق دارد؛ این با جدول قدیمی 200k logs/day و 3-day retention قبل از تغییر قیمت‌گذاری متفاوت است. | باید مصرف مشترک حساب و رفتار quota بررسی شود؛ صفرهزینهٔ قطعی برای log volume نامحدود نیست |
| محل ذخیرهٔ Logs | اگر Customer Metadata Boundary پیکربندی نشده باشد، logs ممکن است در core data centers جهانی نگهداری شوند. | `UNKNOWN / PRIVACY_BLOCKER` |
| خاموشی Logs | Wrangler دارای `observability.enabled` / `logs.enabled` است؛ باید روی Worker واقعی تنظیم و نبود persistence آزموده شود. | پیکربندی ممکن، اثر واقعی `NOT_RUN` |
| نیاز به کارت | در صفحات رسمی بررسی‌شده تعیین نشده. | `UNKNOWN` |

## تصمیم

1. Workers فعلاً فقط نامزد فنی برای prototype با ورودی ساختگی و غیرشخصی است.
2. استفاده از دادهٔ شناسایی‌پذیر دانش‌آموز یا دادهٔ واقعی ممنوع می‌ماند تا منطقه، retention، log persistence، شرایط حساب و مجوز روشن شود.
3. deployment، ایجاد حساب، افزودن payment method یا credential انجام نشده است.
4. اگر region guarantee الزام قطعی باشد، Regional Services/Enterprise در شرایط فعلی با صفر هزینهٔ اجباری اثبات نشده و گزینه `BLOCKED` است.

## آزمون‌های لازم قبل از G3

- اجرای `pywrangler dev`/Worker در runtime واقعی و ثبت خروجی خام؛
- benchmark CPU واقعی برای health، UI و POST analyze در حد 10 ms؛
- بررسی واقعی activation/sign-up بدون کارت؛
- تنظیم `observability.enabled=false` و آزمون واقعی عدم persistence؛
- بررسی سهمیه، observability ingestion و توقف امن بدون upgrade/payments؛
- تعیین الزام منطقه‌ای در قواعد رسمی جشنواره و تحلیل مسیر outbound؛
- آزمون TLS، abuse controls، rollback، حذف/عدم‌ذخیره و کلاینت مستقل.

## Gateها

- G0: `PARTIAL / UNKNOWN` — قیمت پایه و limits شناخته شده؛ کارت، قواعد رسمی و region requirement باز.
- G1: `PARTIAL` — هسته و R6 ساختاری بهبود یافته؛ کل rubric و exhaustive syntax/role combinations بسته نیست.
- G2: `NOT_RUN` — blind و مطالعهٔ انسانی آموزشی انجام نشده.
- G3: `BLOCKED` — deployment و region/privacy/CPU/card verification انجام نشده.
- G4: `NOT_RUN` — دو ممیزی مستقل hash-locked و دفاع دانش‌آموز انجام نشده.

## منابع رسمی

- FastAPI on Python Workers (last updated 2026-08-28): https://developers.cloudflare.com/workers/languages/python/packages/fastapi/
- Workers limits (last updated 2026-11-25): https://developers.cloudflare.com/workers/platform/limits/
- Workers Free pricing: https://www.cloudflare.com/plans/developer-platform/
- Regional Services (Enterprise add-on): https://developers.cloudflare.com/data-localization/regional-services/
- Workers Regionalization caveats: https://developers.cloudflare.com/data-localization/how-to/workers/
- Workers Logs (last updated 2026-12-08): https://developers.cloudflare.com/workers/observability/logs/workers-logs/
- Observability pricing (current from 2026-12-01): https://developers.cloudflare.com/observability/pricing/
- Wrangler Observability configuration: https://developers.cloudflare.com/workers/wrangler/configuration/

**Non-claims:** هیچ حساب، token، deployment، درخواست account-side یا دادهٔ واقعی دانش‌آموزی استفاده نشده است. نیاز به کارت `UNKNOWN` است؛ runtime performance روی Workers `NOT_RUN` است؛ Free پایه به‌تنهایی G3 را PASS نمی‌کند.
