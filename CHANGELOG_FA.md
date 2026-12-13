# تغییرات — فهم‌یار

## 0.6.0-alpha — 2026-12-09

- افزودن مربی تمرین stateless با پنج مهارت مصنوعی و شناسهٔ challenge بازتولیدپذیر.
- بررسی پاسخ دقیق با Fraction؛ جواب غلط راه‌حل را افشا نمی‌کند؛ جواب درست مراحل حل را نشان می‌دهد.
- endpointهای `/api/learning/skills`, `/practice`, `/hint`, `/check`.
- UI مربی تمرین RTL؛ ایجاد تمرین، بررسی جواب، راهنمای مرحله‌ای و نمایش گام‌ها با DOM safe APIs و بدون ذخیرهٔ browser storage.
- request body cap در سطح ASGI برای بدنهٔ کامل/chunked، request ID موقتی، no-store و security headers.
- خاموش‌شدن OpenAPI و docs عمومی.
- endpoint `/api/ops/preflight` وضعیت‌های process محلی را از شواهد میزبان و ارزیابی مستقل تفکیک می‌کند.
- ابزار structural development/holdout audit با fixture مصنوعی؛ گزارش صریح NOT_VERIFIABLE برای blindness.
- oracle مستقل متن‌محور برای لایهٔ تمرین: ۵٬۰۰۰ case، ۱۰٬۰۰۰ fingerprint، صفر mismatch مشاهده‌شده.
- مگا‌پرامپت v1.2، Gate Evidence Matrix، research update و راهنمای دفاع دانش‌آموز.

## 0.5.0-alpha

- Phase E (۱۴ عملیات)، Phase F اولیه (plot sampled و intent فارسی محدود)، ۱۲۶ عملیات محاسباتی.
- Oracle B/C/D/E، registry/Merkle fingerprint و اصلاحات دقت عددی/هندسی.

## 0.4.0-alpha و پیش‌تر

سوابق توسعه و آزمون در changelog و گزارش‌های versioned همان نسخه نگهداری می‌شود.


## 0.7.0-alpha — 2026-12-09
- افزودن Math IR Preview اولیه با توصیف نوع فیلدها، نمادها و خلاصهٔ AST برای ورودی‌های نمادین مجاز.
- افزودن Solver Planner قطعی با انتخاب خانوادهٔ حل‌گر و پروفایل منابع توصیفی.
- افزودن پیشنهاد روش verifier به‌صورت برنامه؛ اجرای verifier هنوز `NOT_RUN` است.
- افزودن API `/api/math/plan` و دکمهٔ پیش‌نمایش مسیر حل در رابط فارسی RTL.
- تضمین عدم بازتاب مقادیر خام ورودی و عدم ذخیره‌سازی در endpoint برنامه‌ریزی.


## 0.8.0-alpha — 2026-12-09
- ارتقای Planner Preview به نسخهٔ 0.2.0 و Math IR Preview به 1.1؛ رجیستری قرارداد فیلدهای الزامی/اختیاری برای تمام ۱۲۶ عملیات اضافه شد.
- قراردادها با probe پیش از دسترسی به مقادیر استخراج شده‌اند؛ ۱۲۵ عملیات از guardهای `_keys` و قرارداد visualization فاز F از precondition inline ثبت شده است.
- planner اکنون برای فیلد مفقود یا ناشناخته fail-closed می‌کند؛ فقط `FIELD_SET_PASS` را در محدودهٔ نام فیلدها اعلام می‌کند و type/semantic validation را `NOT_RUN` نگه می‌دارد.
- parser preview برای relation و لیست expressionهای شناخته‌شده گسترش یافت؛ هیچ solver یا verifier اجرا نمی‌شود.
- ابزار `extract_operation_contracts.py` و ممیزی planner قراردادمحور اضافه شدند؛ hash منبع solverها در بارگذاری registry کنترل می‌شود.
- preflight محلی حداقل نسخهٔ امن FastAPI/Pydantic را می‌سنجد و در runtime قدیمی `FAIL` می‌دهد؛ این کنترل جایگزین vulnerability database scan نیست.
- کف وابستگی در metadata به FastAPI `>=0.163.2` و Pydantic `>=2.14.2` افزایش یافت؛ نصب این نسخه‌ها و آزمون کامل روی stack اصلاح‌شده در این محیط به‌دلیل نبود شبکه `NOT_RUN` است.



## 0.8.2-alpha — 2026-12-10
- اتصال گفت‌وگوی stateless به parser قالب‌محور فارسی؛ ساخت proposal و Typed Math IR v1 بدون اجرای محاسبه.
- افزودن schema و semantic validation برای IR، متغیرها، قیود، source span و منع ذخیرهٔ متن خام.
- افزودن مسیر explicit confirmation و تطبیق canonical proposal قبل از اجرا.
- افزودن verifierهای محدود برای حل معادلهٔ تک‌متغیره، عملیات نمادین منتخب، مشتق و انتگرال نامعین.
- افزودن Result Envelope v1؛ suppression پاسخ برای verifier fail/unknown/not_run.
- افزودن رابط مکالمه‌ای RTL، پیش‌نمایش داده‌ها و IR، تأیید اجرای solver، پاک‌سازی نشست و render امن با textContent.
- افزودن provider governance fail-closed؛ provider در این نسخه disabled و هیچ تماس شبکه‌ای وجود ندارد.
- حفظ میزکار ۱۲۶ عملیات و مربی پنج‌مهارتی؛ نسخهٔ محصول به 0.8.2-alpha ارتقا یافت.


## 0.8.3-alpha — 2026-12-10
- افزودن ورودی فایل JSON با حد ۲۴ KiB، شیء ریشه، عمق/گره/آرایه/رشتهٔ محدود و رد کلیدهای prototype-sensitive؛ parsing فقط در مرورگر.
- افزودن CSV عددی تک‌ستونی با پشتیبانی ارقام فارسی/عربی و سقف ۵۰۰ مقدار؛ نگاشت محدود به آمار توصیفی.
- افزودن مرحلهٔ preview و انتقال دستی به فرم؛ اجرای API فقط از دکمهٔ جداگانهٔ حل.
- اصلاح درخواست‌های هم‌زمان گفت‌وگو با AbortController و sequence token؛ حذف خروجی دیررس، انقضای پیشنهاد قبلی، بازیابی متن در خطای شبکه و سقف ۴۰ پیام DOM.
- افزودن آزمون Node برای ورودی فایل، آزمون‌های manifest، checker هش/اندازه، و PowerShell برای نصب/تست محیط مجزای Windows.
- ارتقای نسخهٔ محصول به 0.8.3-alpha؛ رجیستری ۱۲۶ عملیات و هستهٔ محاسباتی موجود تغییر نکرده‌اند.
- FastAPI/Pydantic در محیط سازنده هنوز پایین‌تر از کف امنیتی هستند؛ نصب stack اصلاح‌شده، pip-audit، lockfile کامل و اجرای واقعی Windows همچنان NOT_RUN/BLOCKED هستند.


## 0.9.0-alpha — Natural Arithmetic Language Slice
- Added a bounded Persian arithmetic grammar and independent symbolic arithmetic check.
- Connected natural arithmetic proposals to the existing typed conversation pipeline.
- Added focused end-to-end regression tests; broad natural-language understanding remains out of scope.

## Verifier Batch 11 — 2026-12-11
- ممیزی عضویت دقیق رجیستری فعال انجام شد: ۱۲۶ عملیات در رجیستری و ۱۲۶ عملیات در مجموعهٔ solver؛ هیچ اختلاف یا عملیات بدون مسیر verifier باقی نماند.
- ۱۸ verifier صریح برای حل چندجمله‌ای درجهٔ حداکثر دو با ریشه‌های گویا، قدرمطلق مختلط، نقاط بحرانی چندمتغیره، روش‌های عددی، استنباط آماری و نمونه‌برداری نمودار اضافه شد.
- verifierها با محاسبهٔ مستقل، بازسازی قیود، کنترل residual، بررسی دامنه و سازگاری ساختار خروجی کار می‌کنند؛ برای حالت‌های خارج از دامنه `unknown` می‌دهند.
- ۸ مسیر legacy قبلی هم در ممیزی جدا ثبت شدند؛ این مسیرها محدود به دامنه‌اند و معادل پوشش کامل تمام حالت‌های ورودی نیستند.
- آزمون‌های مثبت، دست‌کاری خروجی، edge case و پوشش رجیستری افزوده شدند؛ مجموعهٔ کامل Python با ۷۶۳ تست و ۱۰ subtest، آزمون Node با ۸ تست، parity رابط وب (۴/۴) و compileall همگی موفق شدند.


## 0.9.1-alpha — Privacy hardening / Batch 12
- اصلاح نشت دادهٔ داخلی مدل: `reasoning_content` دیگر در history نشست ذخیره نمی‌شود و در دور بعدی به ارائه‌دهنده بازفرستاده نمی‌شود.
- خروجی stream ارائه‌دهنده reasoning داخلی را در پیام نهایی agent تجمیع یا منتشر نمی‌کند؛ فقط deltaهای محتوای قابل‌نمایش عبور می‌کنند.
- لایهٔ session store به‌صورت دفاع در عمق، فیلدهای reasoning را از رکوردهای تاریخچه حذف می‌کند.
- آزمون‌های regression برای مسیر tool-call، stream و session store اضافه شدند.


## 0.9.2-alpha — Cognitive Math Output Guard / Batch 14
- اصلاح یک نقص صحت در Cognitive Agent: پاسخ عددی نهایی دیگر از متن آزاد provider گرفته نمی‌شود؛ برای عملیات verified، خروجی ساختاریافتهٔ همان ابزار مستقل و تأییدشده به‌عنوان پاسخ نمایش داده می‌شود.
- هر وضعیت غیر از `verified` به‌صورت fail-closed پاسخ مدل را suppress می‌کند؛ وضعیت‌های ناشناخته نیز دیگر اجازهٔ عبور متن مدل را ندارند.
- آزمون regression برای پاسخ عددی متناقض مدل، مسیر stream و وضعیت‌های unknown/mixed اضافه شد.


## 0.9.3-alpha — Verifier consistency + catalog benchmark / Batch 15
- اصلاح verifier ریشهٔ دوم برای هم‌خوانی با نماد دقیق solver (`√(...)`)؛ تست مثبت برای ریشهٔ دوم گنگ و تست tamper اضافه شد.
- ابزار benchmark بازتولیدپذیر برای یک نمونهٔ معتبر از هر 126 عملیات اضافه شد؛ 120 verifier pass و 6 unknown مورد انتظار، بدون fail.
- زمان solver/verifier و RSS محیط ممیزی ثبت شد؛ این داده‌ها benchmark میزبان ابری محسوب نمی‌شوند.


## 0.9.4-alpha — Preview access control / Batch 16
- Basic Auth اختیاری برای سرویس‌های preview اضافه شد؛ local development در حالت پیش‌فرض باز می‌ماند.
- با `FAHMYAR_REQUIRE_ACCESS_AUTH=1` نبود credentialها به 503 fail-closed می‌شود؛ credential ناقص نیز سرویس را باز نمی‌گذارد.
- همهٔ مسیرها به‌جز `/api/health` محافظت می‌شوند؛ پاسخ‌های 401/503 دارای no-store و security headers هستند.
- کنترل دسترسی در ASGI body middleware و پیش از خواندن body اجرا می‌شود تا درخواست چندرسانه‌ای unauthenticated تا سقف 12MB buffer نشود.
- تست‌های regression برای missing/wrong/malformed credentials، health exemption و عدم خواندن body اضافه شدند.


## 0.9.5-alpha — Consent disclosure correction / Batch 17
- متن تأیید ارسال بیرونی با رفتار واقعی Batch 12 هماهنگ شد: reasoning دریافتی از provider در تاریخچهٔ فهم‌یار ذخیره یا در درخواست بعدی بازفرستاده نمی‌شود.
- متن رضایت اکنون صریح می‌گوید retention سمت provider تابع سیاست همان سرویس است و از داخل فهم‌یار قابل‌کنترل نیست.
- تست regression برای جلوگیری از بازگشت متن افشای قدیمی اضافه شد.


## 0.9.6-alpha — Provider gateway status separation / Batch 18
- وضعیت provider برای grammar-chat gateway از پیکربندی جداگانهٔ Cognitive Agent تفکیک شد.
- gateway تا زمان ثبت adapter در registry همیشه disabled گزارش می‌شود؛ تعداد registered provider از registry واقعی خوانده می‌شود.
- مسیر `/api/cognitive/status` مرجع وضعیت provider اختیاری Cognitive باقی می‌ماند؛ `/api/ai/provider-status` و `/api/chat/capabilities` دیگر وضعیت فعال Cognitive را به gateway محلی نسبت نمی‌دهند.
- تست regression برای env پیکربندی‌شده و routeهای status اضافه شد.


## 0.9.7-alpha — G1 hardening / Batch 19 (2026-12-11)
- گسترش verifier شش نمونهٔ قبلی `unknown`: ریشه‌های گنگ/مختلط چندجمله‌ای درجهٔ ۱ و ۲، مشتق توابع متعالی در دامنهٔ allowlist، پادمشتق دارای `erf`، جواب‌مجموعه‌های نمادین پشتیبانی‌شده و هم‌ارزی توابع کسری روی دامنهٔ اصلی.
- ثبت قیود حذف‌شدهٔ مخرج هنگام parse عبارت؛ برای نمونه `x/x` فقط با حفظ `x != 0` قابل تأیید است.
- افزودن بررسی مستقل انتگرال معین چندجمله‌ای با کران‌های ثابت؛ دامنه‌های خارج از verifier همچنان `unknown` باقی می‌مانند.
- افزودن worker یک‌بارمصرف برای solver+verifier؛ سقف ۸ ثانیه CPU، سقف حافظه/فضای آدرس ۷۶۸ MiB در هر worker، timeout دیواری ۱۲ ثانیه و حداکثر دو worker هم‌زمان در هر فرایند ASGI؛ اضافه‌بار بدون صف نامحدود رد می‌شود.
- یکپارچه‌سازی worker در مسیرهای `/api/math/solve` و اجرای تأییدشدهٔ گفت‌وگو؛ شکست/timeout/busy به انتشار نتیجهٔ تأییدنشده منجر نمی‌شود.
- افزودن گزارش benchmark مصنوعی منابع و آزمون‌های concurrency/edge-case/tamper؛ probe مستقل در child process نشان داد RLIMIT_AS تخصیص فراتر از بودجهٔ آزمایشی را مسدود و RLIMIT_CPU فرایند را با SIGXCPU متوقف می‌کند، بدون تغییر سقف‌های production؛ آزمون کامل Python: ۸۰۵ passed و ۱۰ subtests.
- محدودیت: اجرای بومی Windows Job Object، host load-test واقعی و اثبات worst-case برای تمام ورودی‌های معتبر در محیط فعلی انجام نشده؛ G1 از نظر فنی روی میزبان ممیزی به‌طور گسترده تقویت شده اما Gate نهایی هنوز `PARTIAL` است.
