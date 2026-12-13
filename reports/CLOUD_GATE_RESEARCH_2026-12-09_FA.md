# گزارش امکان‌سنجی Cloud-only فهم‌یار — 2026-12-09

**شناسه:** KMX-CLOUD-20261209-001  
**دامنه:** بررسی اسناد رسمی Cloudflare Workers به‌عنوان نامزد میزبانی FastAPI؛ بدون ساخت حساب، اتصال token، انتشار عمومی یا ارسال داده.

## نتیجهٔ اجرایی

Cloudflare Workers از نظر فنی نامزد مناسبی برای اجرای FastAPI با Python Workers است؛ اما در وضعیت فعلی **برای G3 تأیید نمی‌شود**. پلن Free با قیمت منتشرشدهٔ صفر دلار و محدودیت‌های مشخص وجود دارد، ولی سه ابهام/مانع مهم باقی است: سقف 10 ms CPU هر درخواست، عدم اثبات نیازنداشتن به کارت هنگام فعال‌سازی، و منطقه‌بندی پردازش که در مستند رسمی به Regional Services به‌عنوان Enterprise add-on وابسته است. کد و secretهای Worker نیز طبق caveat مستند، globally deployed می‌مانند حتی اگر execution منطقه‌ای شود.

## یافته‌های تأییدشده از اسناد رسمی

| موضوع | شاهد مستند | وضعیت پروژه |
|---|---|---|
| FastAPI روی Python Workers | مستند FastAPI صریحاً پشتیبانی FastAPI و ASGI server داخلی Workers را توضیح می‌دهد. | `SUPPORTED_TECHNICALLY` |
| قیمت پایهٔ Workers Free | صفحهٔ قیمت رسمی Workers Free را `$0/mo` معرفی می‌کند. | `PASS` فقط برای قیمت اعلام‌شده؛ نه برای نبود نیاز کارت |
| سقف پلن Free | 100,000 درخواست در روز، 10 ms CPU برای هر درخواست، 128 MB حافظه، Worker size برابر 64 MiB. | `KNOWN_LIMIT`; عملکرد واقعی فهم‌یار روی این runtime `NOT_RUN` |
| Static assets | پلن Free می‌تواند static assets را میزبانی کند. | `SUPPORTED_TECHNICALLY`؛ مسیر عملی پروژه هنوز روی Workers اجرا نشده |
| Observability / Logs | برای Workerهای جدید، Observability به‌صورت پیش‌فرض فعال گزارش شده؛ logs می‌توانند invocation logs، custom logs و خطاها را شامل شوند. | `PRIVACY_RISK` تا وقتی پیکربندی و رفتار واقعی تأیید نشود |
| خاموش‌کردن logging persistence | مستند Wrangler می‌گوید `observability.enabled` shorthand برای `logs.enabled` است و default آن برای Worker تازه true است؛ API نیز تنظیم enabled را می‌پذیرد. | تنظیم `false` قابل‌پیکربندی است، اما اثر آن در deployment واقعی هنوز `NOT_RUN` |
| نگهداری log در Free | حداکثر 200,000 log events در روز و 3 روز retention برای Workers Free. | `KNOWN_LIMIT`; log content و metadata واقعی در پروژه هنوز `NOT_RUN` |
| منطقه‌بندی execution | Regional Services می‌تواند TLS termination و Worker execution را در منطقهٔ انتخابی محدود کند. | فقط در صورت دسترسی و entitlement |
| قیمت/دسترسی منطقه‌بندی | Regional Services یک Enterprise add-on است. | `BLOCKED` تحت قید هزینهٔ اجباری صفر، مگر اینکه entitlement بدون هزینه و مجاز مستند شود؛ فعلاً چنین مدرکی نداریم |
| محل کد/secretها | مستند Workers Data Localization تصریح می‌کند code و secrets در همهٔ data centers مستقر می‌شوند؛ Regional Services فقط execution را regionalize می‌کند. | با تفسیر سخت‌گیرانهٔ «نگهداری/استقرار منطقه‌ای»، ناسازگاری باقی است |
| نیاز به کارت/روش پرداخت | در اسناد بررسی‌شده تأیید نشد. | `UNKNOWN`؛ از روی قیمت $0/mo نتیجه نمی‌گیریم که کارت لازم نیست |

## تصمیم فنی

1. Cloudflare Workers را به‌عنوان **نامزد فنی اول برای یک prototype صرفاً با دادهٔ مصنوعی** نگه می‌داریم.
2. آن را در این مرحله برای استفاده با دادهٔ واقعی دانش‌آموز یا دادهٔ شخصی تأیید نمی‌کنیم.
3. deployment انجام نمی‌شود؛ ساخت حساب، اتصال credential، فعال‌سازی سرویس یا انتشار عمومی در این بررسی رخ نداده است.
4. اگر شرط منطقهٔ مشخص برای پردازش یا code residency در پروژه الزام قطعی باشد، Regional Services/Enterprise با قید صفرهزینه سازگار به نظر نمی‌رسد و این گزینه برای G3 `BLOCKED` باقی می‌ماند.
5. اگر استفادهٔ رقابتی فقط با دادهٔ ساختگی و بدون نیاز به region guarantee پذیرفته شود، می‌توان یک deployment آزمایشی محدود را بعد از بررسی no-card، شرایط حساب، هزینهٔ add-onهای اجباری و آزمون CPU انجام داد؛ اما این هنوز مجوز انتشار نیست.

## آزمون‌های لازم پیش از بازکردن G3

- اجرای `pywrangler dev` با نسخهٔ رسمی و ثبت خروجی خام build/runtime؛
- اندازه‌گیری CPU runtime برای health، GET UI، و POST analyze در Workers (نه benchmark محلی) و اثبات زیر 10 ms در سناریوی موردنظر؛
- بررسی واقعی sign-up/activation بدون افزودن کارت یا payment method؛
- اعمال `observability.enabled = false` و اثبات عدم ذخیرهٔ invocation/custom logs برای Worker؛
- بررسی Terms، account availability، quota reset، رفتار quota exhaustion، و توقف بدون upgrade/payments؛
- تعیین اینکه region-specific processing الزام رسمی پروژه/جشنواره هست یا صرفاً ترجیح؛
- در صورت نیاز به region، اثبات entitlement و هزینهٔ آن؛ اگر هزینهٔ اجباری دارد، provider رد شود؛
- آزمون TLS، abuse controls، timeout، rollback، و حذف/عدم‌ذخیرهٔ داده.

## وضعیت Gateها پس از این پژوهش

- `G0 = PARTIAL / UNKNOWN`: قیمت پایه و سقف Free مستند شد؛ کارت، حساب، منطقه و مقررات رسمی جشنواره باز است.
- `G1 = PARTIAL`: شواهد هستهٔ ریاضی در بستهٔ 0.1.4 موجود است؛ اجرای Workers runtime انجام نشده.
- `G2 = NOT_RUN`: blind و آزمون آموزشی هنوز انجام نشده.
- `G3 = BLOCKED`: deployment انجام نشده؛ region add-on Enterprise و CPU سقف 10 ms موانع اصلی‌اند.
- `G4 = NOT_RUN`: دو ممیزی مستقل نهایی و دفاع عملی دانش‌آموز هنوز اجرا نشده‌اند.

## منابع رسمی

- Cloudflare FastAPI on Python Workers: https://developers.cloudflare.com/workers/languages/python/packages/fastapi/
- Cloudflare Python Workers: https://developers.cloudflare.com/workers/languages/python/
- Workers limits: https://developers.cloudflare.com/workers/platform/limits/
- Workers Free / Paid pricing: https://www.cloudflare.com/plans/developer-platform/
- Regional Services: https://developers.cloudflare.com/data-localization/regional-services/
- Workers data localization: https://developers.cloudflare.com/data-localization/how-to/workers/
- Workers Logs: https://developers.cloudflare.com/workers/observability/logs/workers-logs/
- Wrangler observability configuration: https://developers.cloudflare.com/workers/wrangler/configuration/

**روش:** بررسی اسناد رسمی ناشر در تاریخ 2026-12-09. هیچ حساب/سرویسی ایجاد نشده، هیچ deployment یا درخواست شبکه‌ای به حساب کاربری انجام نشده، و هیچ دادهٔ واقعی دانش‌آموزی ارسال نشده است.
