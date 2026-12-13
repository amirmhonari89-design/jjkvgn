# بازبینی امنیت و حریم خصوصی — 0.8.0-alpha

## کنترل‌های موجود در کد (محدودهٔ محلی)

- parser نمادین allowlist با tokenizer و Pratt AST؛ اجرای ورودی کاربر ممنوع.
- dispatcher بسته و versioned با ۱۲۶ operation؛ ناشناخته fail-closed.
- Pydantic schemaهای `extra=forbid` برای مسیرهای ساختاریافته؛ سقف بدنهٔ ASGI برابر ۳۲ KiB حتی برای body چندبخشی/chunked.
- `Cache-Control: no-store` برای API، request ID تصادفی در پاسخ (بدون ذخیره در برنامه)، CSP، nosniff، frame deny، Referrer-Policy، Permissions-Policy و cross-origin resource/opener policy.
- OpenAPI و endpointهای `/docs` و `/redoc` غیرفعال.
- خطاهای validation و API نباید ورودی خام دانش‌آموز را بازتاب دهند.
- UI پاسخ‌ها/راهنماها را با `textContent` و `createElement` نمایش می‌دهد؛ هیچ storage browser برای مربی تمرین استفاده نشده است.
- مربی تمرین synthetic-only، stateless و بدون ذخیرهٔ پاسخ/پیشرفت است؛ XorShift32 صرفاً PRNG بازتولیدپذیر است، نه CSPRNG.
- intent فارسی فقط چهار pattern می‌پذیرد و proposal می‌دهد؛ confirmation و solve جداست.

## آزمون‌ها و شواهد نسخه

- اجرای جاری نسخهٔ ۰٫۸ پس از اصلاح health metadata: `pytest -q` برابر ۴۶۲ passed؛ صفر failed.
- API smoke: ۱۴/۱۴؛ Wheel نصب‌شده خارج از پوشهٔ سورس: ۶/۶ بررسی smoke با `--no-deps` روی محیط مشترک فعلی. این تست سازگاری با dependencyهای اصلاح‌شده را اثبات نمی‌کند.
- Learning independent oracle: ۵٬۰۰۰ case و ۱۰٬۰۰۰ fingerprint؛ mismatch=0 در پنج skill.
- Blind-split tool fixture: PASS_STRUCTURE_ONLY؛ `blindness=NOT_VERIFIABLE_FROM_FILES`, `independent_custody=NOT_RUN`.
- B/C: ۲٬۰۸۰؛ D: ۱۰٬۰۰۰؛ E: ۱٬۶۹۰ مورد oracle انتخابی؛ mismatch=0 در محدوده‌های گزارش‌شده.
- TASK-010: ۱۸۱ رکورد/۲٬۶۳۴ field checks؛ V12 ۱۸۱/۱۸۱؛ R6 ۷۰/۷۰؛ پوشش R1–R5 `PARTIAL` ۱۱۰/۱۱۱.

## ریسک‌های باز — نباید به‌عنوان کنترل مستقرشده تلقی شوند

1. SymPy و عملیات سنگین به process isolation، timeout، CPU/memory quotas و concurrency cap در host نیاز دارند؛ deployment audit نشده.
2. auth، user/session controls، rate limiting توزیع‌شده، quota، bot/abuse monitoring، incident response و kill switch در میزبان واقعی نداریم/ارزیابی نشده‌اند.
3. Cloud region، provider telemetry، edge/application logs، retention، backups، access policy و deletion policy از کد محلی اثبات نمی‌شوند.
4. TLS/HSTS edge و secrets management میزبان بررسی نشده.
5. vulnerability DB scan اجرا نشده؛ `pip-audit`/ابزار معتبر در این environment اجرا نشده؛ lockfile hash-locked جامع، signature و provenance attestations کامل نیست.
6. License پروژه `NOT_SET` است؛ انتشار عمومی/IP review `BLOCKED`.
7. مربی تمرین exam-secure نیست؛ seed و challenge ID قابل مشاهده/بازسازی‌اند و ترتیب hint در backend stateless enforce نمی‌شود.
8. synthetic oracle، correctness proof، blind generalization یا اثر آموزشی را ثابت نمی‌کند.

## ارزیابی

- کنترل‌های کدنویسی داخلی: `PARTIAL`.
- استفادهٔ عمومی/Cloud deployment: `BLOCKED` تا G3، license، vulnerability، privacy و abuse review واقعی.


## بازبینی تازهٔ وابستگی‌ها — 2026-12-09

### نسخه‌های مشاهده‌شده در محیط توسعه

- FastAPI `0.128.2`؛ کمتر از کف اصلاح‌شدهٔ `0.163.2`.
- Pydantic `2.13.5`؛ کمتر از کف اصلاح‌شدهٔ `2.14.2`.
- نسخه‌های نصب‌شده در این محیط به معنی نسخه‌های مجاز release نیستند؛ metadata پروژه به نسخه‌های حداقلی اصلاح‌شده افزایش یافت.

### Advisories رسمی بررسی‌شده

- FastAPI `GHSA-f56c-v883-vx8r` (High، منتشرشده 2026-11-17): بازهٔ آسیب‌پذیر `>=0.123.2,<0.163.2` و نسخهٔ اصلاح‌شده `0.163.2`. شرح advisory به query/header و Form/File در endpointها وابسته است؛ route declarations فعلی در این build query/header/form parameters نشان ندادند، اما این مشاهده dependency قدیمی را مجاز نمی‌کند.
- Pydantic `GHSA-gj4f-r7mf-jjxh`: Fraction string exponent DoS، اصلاح در 2.14.0.
- Pydantic `GHSA-955g-x97g-8mcp`: multi-host URL quadratic parsing، اصلاح در 2.14.0.
- Pydantic `GHSA-qpmf-fgh3-ff25`: extra-key validation bypass در مدل‌های `extra='allow'`، اصلاح در 2.14.2.
- Pydantic `GHSA-3r8g-cqwr-jr29`: alias/extra validation bypass برای TypedDict/dataclass، اصلاح در 2.14.2.

پیکربندی request modelهای این محصول `extra='forbid'` دارد و مسیرهای جاری از query/header/form پارامتر استفاده نمی‌کنند؛ این، ارزیابی **شرط اثر** در کد فعلی است و جایگزین ارتقای نسخه نیست.

### اقدام انجام‌شده

- `pyproject.toml` و `requirements.txt`: FastAPI `>=0.163.2,<1.0`; Pydantic `>=2.14.2,<3.0`.
- preflight نسخهٔ نصب‌شده را در runtime اعلام و در صورت پایین بودن کف، `FAIL` می‌کند.
- آزمون‌های فعلی روی نصب قدیمی برای regression کد اجرا می‌شوند؛ این به معنی تست سازگاری dependencyهای جدید نیست.

### وضعیت باقیمانده

- نصب FastAPI/Pydantic اصلاح‌شده و اجرای regression روی آن‌ها: `NOT_RUN` (DNS/PyPI قابل دسترس نبود).
- vulnerability DB scan با pip-audit/OSV: `NOT_RUN` (ابزار و feed در این محیط موجود نبودند).
- dependency lock دارای hash و امضای artifact: `NOT_RUN`.
- compatibility matrix / clean-room install: `NOT_RUN`.
- انتشار/استقرار: تا بسته‌شدن این موارد `BLOCKED`.


## اصلاح حریم خصوصی Batch 12 — 2026-12-11

- یافته: نسخهٔ قبلی reasoning داخلی ارائه‌دهنده را در شیء پیام assistant و history نشست volatile نگهداری می‌کرد و ممکن بود در درخواست بعدی به provider بازفرستاده شود.
- اصلاح: agent دیگر `reasoning_content` را به پیام‌های continuation اضافه نمی‌کند؛ `_save_turn` فقط متن مکالمهٔ قابل‌نمایش را ذخیره می‌کند؛ provider stream نیز reasoning delta را در پیام نهایی agent تجمیع نمی‌کند.
- دفاع در عمق: session store فیلدهای اضافی مانند `reasoning_content` را هنگام ذخیره‌سازی نادیده می‌گیرد.
- آزمون‌ها: مسیر tool-call، stream و session store با marker مصنوعی آزموده شدند؛ marker نباید در پاسخ، history یا پیام continuation ظاهر شود.
- دامنهٔ ادعا: این اصلاح مانع ذخیره/بازارسال reasoning از طریق لایه‌های داخلی فهم‌یار می‌شود؛ رفتار نگهداری داده در ارائه‌دهندهٔ بیرونی تابع قرارداد و سیاست همان ارائه‌دهنده است و در اینجا اثبات نمی‌شود.


## اصلاح صحت خروجی Cognitive Agent — Batch 14 / 2026-12-11

- یافته: پس از موفقیت verifier، متن نهایی provider همچنان آزادانه به کاربر نمایش داده می‌شد؛ در نتیجه ممکن بود ابزار جواب درست را تأیید کند اما مدل در پاسخ نهایی عدد متفاوتی بنویسد.
- اصلاح: اگر همهٔ نتایج ریاضی `verified` باشند، پاسخ نهایی از payload ساختاریافتهٔ همان ابزار ساخته می‌شود و متن عددی provider جایگزین آن می‌شود. فیلدهای توضیحی غیرضروری از نمایش ساختاریافته حذف می‌شوند.
- fail-closed: اگر حتی یک نتیجه وضعیت غیر از `verified` داشته باشد (از جمله `unknown` یا ترکیب verified/unknown)، متن مدل و جواب عددی قطعی نمایش داده نمی‌شود.
- آزمون‌ها: provider متنی با عدد اشتباه، مسیر stream، وضعیت unknown و نتایج ترکیبی بررسی شدند.
- دامنهٔ ادعا: این کنترل فقط از تناقض متن نهایی provider با خروجی تأییدشدهٔ ابزار جلوگیری می‌کند؛ به‌تنهایی صحت همهٔ solverها یا همهٔ ورودی‌ها را اثبات نمی‌کند.


## سازگاری verifier ریشهٔ دوم و benchmark کاتالوگ — Batch 15 / 2026-12-11

- یافته: verifier عملیات `arithmetic.sqrt` برای ورودی گنگ `2` قالب متنی `?(2)` را انتظار داشت، در حالی که solver مقدار دقیق را به‌صورت `√(2)` برمی‌گرداند؛ این باعث رد نادرست نتیجهٔ درست می‌شد.
- اصلاح: verifier اکنون همان نمایش دقیق قراردادی solver را مستقلاً با مقدار ریشهٔ محاسبه‌شده مقایسه می‌کند؛ آزمون tamper نیز اطمینان می‌دهد `?(2)` به‌عنوان مقدار دست‌کاری‌شده پذیرفته نشود.
- benchmark کاتالوگ: 126 عملیات نمونهٔ حل‌شده؛ 120 verifier pass، 6 unknown، صفر fail. unknownها شامل algebra.polynomial.solve، calculus.derivative، calculus.integral، school.solve_equation، symbolic.cancel و symbolic.simplify هستند و پاسخ قطعی برای آن‌ها همچنان suppress می‌شود.
- benchmark یک نمونهٔ curated برای هر عملیات است و worst-case/resource exhaustion را پوشش نمی‌دهد.


## کنترل دسترسی preview — Batch 16 / 2026-12-11

- Basic Auth اختیاری با متغیرهای `FAHMYAR_ACCESS_USERNAME` و `FAHMYAR_ACCESS_PASSWORD` پیاده‌سازی شد. با `FAHMYAR_REQUIRE_ACCESS_AUTH=1`، نبود هر یک از credentialها به پاسخ 503 منجر می‌شود؛ سرویس به حالت open fallback نمی‌کند.
- همهٔ مسیرها جز `/api/health` محافظت می‌شوند؛ health probe فقط وضعیت عمومی و نسخه/تعداد عملیات را نشان می‌دهد.
- بررسی احراز هویت در outer ASGI body middleware و قبل از buffer کردن بدنه انجام می‌شود؛ این موضوع برای مسیرهای چندرسانه‌ای با سقف 12MB مهم است.
- local development بدون متغیرهای auth همچنان باز است. برای deployment، credentialها فقط در secret environment variables میزبان تنظیم شوند و Basic Auth فقط پشت HTTPS استفاده شود.
- این کنترل جایگزین rate limiting توزیع‌شده، WAF، MFA یا مدیریت هویت کاربران نیست؛ brute-force protection و host-level controls همچنان باز هستند.


## اصلاح متن رضایت ارسال بیرونی — Batch 17 / 2026-12-11

- متن قدیمی consent modal می‌گفت reasoning داخلیِ ذخیره‌شده در RAM ممکن است به provider ارسال شود؛ پس از Batch 12 این گزاره نادرست بود.
- متن اصلاح شد: reasoning دریافتی از provider در تاریخچهٔ فهم‌یار ذخیره یا در درخواست بعدی بازفرستاده نمی‌شود. همچنین retention سمت provider تابع سیاست همان سرویس است و از داخل فهم‌یار کنترل نمی‌شود.
- تست regression متنی اضافه شد تا disclosure با رفتار کد هماهنگ بماند.


## تفکیک وضعیت providerها — Batch 18 / 2026-12-11

- یافته: `provider_gateway.provider_status` از تنظیمات Cognitive Agent استفاده می‌کرد و در صورت آماده‌بودن config تعداد provider ثبت‌شده را 1 گزارش می‌کرد، در حالی‌که registry این gateway خالی بود. این می‌توانست وضعیت grammar-chat محلی را با provider اختیاری Cognitive اشتباه کند.
- اصلاح: status این gateway اکنون فقط registry واقعی خودش را گزارش می‌کند و تا زمان ثبت adapter، network calls را disabled نشان می‌دهد. مسیر `/api/cognitive/status` مرجع جداگانهٔ provider اختیاری Cognitive است.
- آزمون‌ها: حتی با env کامل provider، `/api/ai/provider-status` و `/api/chat/capabilities` باید gateway را disabled و بدون انتقال داده گزارش کنند.
