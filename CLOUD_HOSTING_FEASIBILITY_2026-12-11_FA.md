# ارزیابی امکان میزبانی ابری صفرهزینه — 2026-12-11

## تصمیم خلاصه

**هیچ گزینهٔ بررسی‌شده‌ای هنوز برای استقرار عمومی و قابل‌اتکای فهم‌یار تأیید نشده است.** برای نمونهٔ آزمایشی کم‌ترافیک، Render Free نامزد قابل بررسی است؛ Cloudflare Workers Free برای موتور کامل محاسباتی رد می‌شود؛ Hugging Face Spaces برای اجرای Gradio/Docker روی حساب شخصی رایگان، طبق مستند فعلی به PRO نیاز دارد و با قید عدم اشتراک پولی سازگار نیست.

## معیارهای غیرقابل مذاکره

- هزینهٔ اجباری ماهانه صفر؛ کارت/اشتراک/دامنهٔ پولی نباید پیش‌نیاز باشد.
- اجرای Python/FastAPI و وابستگی SymPy 1.14.0.
- حافظه و زمان CPU کافی برای عملیات نمادین و verifierهای مستقل.
- امکان محدودکردن هم‌زمانی و محافظت از API عمومی.
- رفتار روشن در restart/sleep؛ دادهٔ نشست در نسخهٔ فعلی volatile است و نباید به filesystem محلی وابسته شود.
- عدم انتشار عمومی سورس تا تعیین مجوز و بررسی IP.

## گزینه‌ها

### 1. Cloudflare Workers Free — رد برای backend کامل

- مستند Cloudflare، پشتیبانی FastAPI روی Python Workers را توضیح می‌دهد و امکان سرو frontend ایستا از همان Worker را هم نشان می‌دهد.
- فهرست رسمی Pyodide شامل SymPy 1.14.0 است؛ پس وجود بسته به‌تنهایی مانع اصلی نیست.
- محدودیت Workers Free: 10 ms CPU برای هر درخواست، 128 MB حافظه برای isolate و سقف 100,000 درخواست در روز.
- نتیجه: عملیات نمادین، حل دستگاه، verifierهای مستقل و importهای سنگین در این سقف CPU/حافظه قابل اتکا نیستند. Cloudflare می‌تواند در معماری بعدی فقط برای asset/CDN یا gateway سبک بررسی شود، نه به‌عنوان موتور اصلی محاسبات.

### 2. Render Free — نامزد فقط برای preview کنترل‌شده

- مستند رسمی Render برای web service رایگان 0.1 CPU و 512 MB RAM را اعلام می‌کند.
- سقف استفادهٔ رایگان 750 ساعت در ماه برای workspace است؛ سرویس پس از 15 دقیقه بی‌ترافیکی sleep می‌شود و بیدارشدن معمولاً حدود یک دقیقه طول می‌کشد.
- Free web service ممکن است در هر زمان restart شود؛ دیسک persistent، SSH و چند instance در پلن رایگان موجود نیست.
- اگر payment method اضافه نشده باشد، عبور از سهمیهٔ bandwidth/pipeline باعث suspend شدن سرویس می‌شود؛ در صورت داشتن payment method، امکان هزینهٔ مازاد باید جداگانه کنترل شود.
- نتیجه: از نظر نوع runtime با FastAPI/Python سازگار و برای demo کم‌ترافیک نامزد است، اما 0.1 CPU و 512 MB برای موتور SymPy باید در محیط واقعی benchmark شود. برای production یا دسترس‌پذیری تضمین‌شده مناسب اعلام نمی‌شود.

### 3. Hugging Face Spaces — رد برای قید حساب شخصی بدون اشتراک

- مستند رسمی می‌گوید Static Spaces برای همه رایگان‌اند، اما Gradio و Docker Spaces که compute اجرا می‌کنند برای حساب شخصی به PRO نیاز دارند.
- CPU Basic با 2 vCPU و 16 GB RAM در جدول سخت‌افزار دیده می‌شود، اما این مشخصات به معنی دسترسی رایگان حساب شخصی به یک Space اجرایی نیست.
- نتیجه: برای backend این پروژه با قید عدم اشتراک پولی انتخاب نمی‌شود؛ Static Space نیز به‌تنهایی FastAPI/SymPy را اجرا نمی‌کند.

## اندازه‌گیری محلی موجود (صرفاً مرجع، نه benchmark میزبان)

در محیط ممیزی همین بسته، import کردن `fahmyar_core.api` حدود 2.88 ثانیه زمان و حداکثر 159,148 KiB RSS مصرف کرد. اجرای کامل pytest با 765 تست و 10 subtest در 6.59 ثانیه تمام شد؛ کندترین تست 1.35 ثانیه بود. این اندازه‌گیری‌ها روی میزبان ممیزی هستند و قابل تعمیم مستقیم به Render یا Cloudflare نیستند؛ فقط نشان می‌دهند باید حافظهٔ startup و زمان import و workloadهای واقعی در میزبان واقعی اندازه‌گیری شوند.

## تصمیم معماری پیشنهادی

1. Backend فعلی به‌صورت یک FastAPI service واحد و stateless از نظر ذخیره‌سازی پایدار باقی بماند؛ session store فعلی volatile است.
2. اگر preview رایگان لازم شد، Render Free تنها نامزد اولیه برای آزمایش میزبانی است؛ یک instance، یک worker و هم‌زمانی محدود، با انتظار cold start و بدون ادعای production.
3. قبل از هر استقرار عمومی، این موارد باید بسته شوند: مجوز پروژه/IP، احراز هویت یا کنترل دسترسی مناسب، rate limit و abuse controls، privacy/retention، secret management، vulnerability scan، dependency floor، benchmark واقعی CPU/RAM، و آزمون rollback.
4. تا زمان انجام این کنترل‌ها، هیچ سرویس عمومی ایجاد یا سورس به مخزن عمومی منتقل نشود.
5. استقرار واقعی و سنجش دسترسی از شبکهٔ کاربر به حساب/میزبان نیاز دارد؛ این مرحله در محیط ممیزی قابل انجام نیست و نباید PASS فرض شود.

## منابع رسمی بررسی‌شده

- Cloudflare FastAPI on Python Workers: https://developers.cloudflare.com/workers/languages/python/packages/fastapi/
- Cloudflare Workers limits: https://developers.cloudflare.com/workers/platform/limits/
- Pyodide built-in package list: https://pyodide.org/en/stable/usage/packages-in-pyodide.html
- Render compute plans: https://render.com/docs/compute-plans
- Render free services: https://render.com/docs/free
- Render free sleep behavior: https://render.com/articles/do-render-apps-sleep-or-have-cold-starts
- Hugging Face Spaces overview: https://huggingface.co/docs/hub/spaces-overview

## وضعیت Gate

- G3 (Cloud-only deployment): **BLOCKED** — فقط feasibility review تکمیل شده؛ هیچ deployment یا host security verification اجرا نشده است.
- تصمیم موقت: **Render Free = preview candidate only, not approved production host**.
