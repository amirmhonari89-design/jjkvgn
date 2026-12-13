# معماری فهم‌یار — 0.8.0-alpha

## نمای لایه‌ای

1. **Browser UI:** رابط فارسی RTL؛ فرم‌های metadata-driven؛ JSON پیشرفته؛ خروجی ساختاریافته؛ SVG/chart renderer محدود؛ پنل پیشنهاد زبان فارسی؛ مربی تمرین با state موقتی داخل صفحه.
2. **HTTP boundary:** FastAPI؛ request body cap برابر ۳۲ KiB؛ schema validation با `extra=forbid`؛ request ID تصادفی/موقتی؛ no-store برای API؛ CSP و security headers؛ OpenAPI/docs خاموش.
3. **Closed operation registry:** ۱۲۶ عملیات محاسباتی در B–F؛ قابلیت‌ها و شمار فازها از registry استخراج می‌شوند؛ ناشناخته‌ها fail-closed.
4. **Math IR و solver planner:** endpoint مستقل `/api/math/plan` همچنان preview-only با قرارداد field-set برای ۱۲۶ عملیات است؛ مسیر گفت‌وگوی 0.8.2 یک Typed Math IR v1 محدود با schema/semantic validation و proposal/confirmation را به همان planner متصل می‌کند. این IR جامع تمام ۱۲۶ عملیات نیست و Planner بهینه/benchmark-backed نشده است.
5. **Parser/normalizer:** tokenizer و Pratt AST allowlist؛ تبدیل ارقام/نشانه‌های مجاز؛ ورودی کاربر به Python code تبدیل/اجرا نمی‌شود.
6. **Domain solvers:** Fraction/Decimal و الگوریتم‌های مستقیم؛ SymPy 1.14.0 برای عملیات نمادین/جبرخطی؛ mpmath 1.3.0 در وابستگی runtime؛ بودجه‌های صریح برای عمق، اندازه، ماتریس، نمونه و خروجی.
7. **Learning practice:** `learning.py` مجزا از math registry؛ پنج skill ساختگی؛ XorShift32 صرفاً برای reproducibility و نه امنیت؛ پاسخ exact با Fraction؛ بدون پایگاه داده، حساب دانش‌آموز یا ذخیرهٔ پیشرفت.
8. **Evidence & operations:** unit/integration tests؛ oracleهای B/C/D/E؛ oracle متنی تمرین F؛ split structure audit؛ legacy corpus verifier؛ package manifest و preflight محلی. v0.8.2 مسیر chat integration و verifier محدود برای هفت operation منتخب را اضافه کرده است؛ محدودیت verifier و dependency floor در progress report ثبت است.

## مسیرها

`UI → HTTP schema → dispatcher / learning route → bounded calculation → schema output → safe renderer`

مسیر `interpret-fa` فقط proposal برمی‌گرداند؛ اجرای محاسبه نیازمند بازبینی داده در فرم و درخواست جداگانهٔ `math/solve` است. مربی تمرین به API جداگانهٔ skill/practice/hint/check متصل است.

## مرز state و privacy

- دادهٔ مسئله و پاسخ تمرین در پایگاه دادهٔ برنامه ذخیره نمی‌شود.
- state مربی فقط در حافظهٔ صفحه تا تعویض/بستن آن نگه داشته می‌شود.
- API stateless است؛ seed و challenge ID بازتولیدپذیرند، محرمانه نیستند.
- request ID برای correlation در response است؛ در کد جاری persistence یا server-side log ایجاد نمی‌شود.
- host logs, edge retention, backups, provider telemetry و region از کد محلی قابل اثبات نیستند.

## مرز runtime

کد/localhost فقط development evidence است. runtime محصول باید Cloud-only باشد؛ میزبان، region، retention، auth، rate-limit، abuse controls، TLS، rollback و هزینهٔ واقعی هنوز انتخاب و ممیزی نشده‌اند. بنابراین G3 `BLOCKED` است.

## مرز ادعا

بدون LLM برای تعیین جواب ریاضی؛ بدون NLP عمومی؛ بدون OCR؛ بدون proof assistant عمومی؛ بدون آزمون امن؛ بدون اثبات اثر آموزشی؛ بدون ادعای تمام ریاضیات. SHA-256 و Merkle صرفاً fingerprint و ردیابی تمامیت هستند، نه امضای دیجیتال یا اثبات صحت محاسبات.

## v0.8 planning boundary

`POST /api/math/plan` enforces a generated, versioned required/optional **field-name** contract for each of the 126 registered operations. The registry is extracted before solver data access (125 `_keys` guards); the Phase-F visualization contract is manually transcribed from its inline precondition. Source hashes are checked when the contract registry is loaded. The planner does not perform JSON value type/range/semantic validation, execute a solver, run a verifier, persist the request, or prove mathematical correctness. A `FIELD_SET_PASS` is explicitly limited to field names only.

## Dependency security floor

`GET /api/ops/preflight` reports installed FastAPI/Pydantic versions and fails its local preflight when they are below FastAPI `0.163.2` or Pydantic `2.14.2`. The package metadata sets these minimums. This is not a vulnerability database audit and does not prove runtime compatibility on the patched dependency stack. As of this build environment, installed versions are older, internet/DNS package retrieval is unavailable, so fixed-stack install and regression test remain `NOT_RUN`.


## گفت‌وگوی تأییدشده (v0.8.2-alpha)

درخواست محاوره‌ای در template parser محدود فارسی به proposal تبدیل می‌شود؛ Typed Math IR v1 و Planner contract دوباره اعتبارسنجی می‌شوند؛ اجرای solver فقط پس از تأیید صریح کاربر صورت می‌گیرد؛ سپس verifier محدود، پاسخ را قبول/رد/نامشخص می‌کند. تنها `PASS` اجازهٔ انتشار answer را دارد. پشتیبانی چت به هفت operation فهرست‌شده در `README_FA.md` محدود است. مدل بیرونی و persistence خاموش‌اند.

## تفکیک providerها — 0.9.6-alpha

- `conversation.py` از grammar parser محلی و verifierهای محلی استفاده می‌کند؛ این مسیر external data transfer ندارد.
- `provider_gateway.py` فقط registry مربوط به gateway این مسیر است و تا زمان ثبت adapter صریحاً disabled می‌ماند.
- Cognitive Agent در `cognitive/` یک مسیر جداگانه و اختیاری است؛ وضعیت آن فقط از `/api/cognitive/status` خوانده می‌شود و برای هر نوبت به تأیید صریح کاربر نیاز دارد.
- `/api/ai/provider-status` و `/api/chat/capabilities` وضعیت gateway محلی را گزارش می‌کنند و نباید آماده‌بودن Cognitive provider را به‌عنوان provider ثبت‌شدهٔ grammar-chat نشان دهند.


## پردازش محاسبات ایزوله — 0.9.7-alpha / Batch 19

- مسیرهای `/api/math/solve` و اجرای محاسبه در گفت‌وگوی تأییدشده، solver و verifier را با هم در یک worker فرزند یک‌بارمصرف اجرا می‌کنند؛ فرایند API مستقیماً solver را اجرا نمی‌کند.
- worker با پیام JSON محدود (حداکثر ۳۲ KiB ورودی و ۱ MiB خروجی) راه‌اندازی می‌شود؛ خطاهای worker، timeout و ظرفیت تکمیل‌شده به پاسخ تأییدنشده تبدیل نمی‌شوند.
- سقف هر worker: ۸ ثانیه CPU، سقف ۷۶۸ MiB (در POSIX با `RLIMIT_AS` و در Windows با Job Object)، مهلت دیواری ۱۲ ثانیه.
- حداکثر دو worker در هر فرایند برنامه پذیرفته می‌شوند؛ درخواست اضافه بدون صف نامحدود رد می‌شود. این سقف per-process است، نه global across all server instances؛ برای استقرار چند worker/server باید ظرفیت کل میزبان جداگانه محدود شود.
- در نتیجه، ظرفیت نظری دو worker به‌تنهایی تا ۱٫۵ GiB بودجهٔ حافظه می‌خواهد، علاوه بر API process و سیستم‌عامل. میزبان ۵۱۲ MiB برای این معماری مناسب نیست.
- خروجی شامل زمان و RSS اندازه‌گیری‌شدهٔ worker است؛ در API capabilities و chat capabilities نیز حدود اجرا اعلام می‌شوند. مقادیر monotonic خام فقط در گزارش داخلی benchmark باقی می‌مانند و به پاسخ عمومی فرستاده نمی‌شوند.
- آزمون runtime این build در POSIX/Linux انجام شده است. کد Windows Job Object اضافه شده و compile/static-reviewed شده، اما اجرای native روی Windows هنوز `NOT_RUN` است؛ محدودیت‌های دقیق Windows نباید از آزمون Linux استنتاج شوند.
- benchmark شش workload مصنوعی و تست concurrency فقط شواهد نمونه‌ای هستند؛ نه اثبات حداکثر worst-case برای تمام ۱۲۶ عملیات یا تضمین ظرفیت هر میزبان.
