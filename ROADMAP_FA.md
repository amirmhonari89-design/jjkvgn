# نقشهٔ راه فهم‌یار — 0.6.0-alpha

## فازهای اجرایی

| فاز | دامنه | وضعیت در این build |
|---|---|---|
| A | legacy corpus و تحلیل گام‌های حل | `PARTIAL`؛ D:USR-003 منتظر adjudication انسانی |
| B | ریاضیات پایه/مدرسه‌ای و جبر و محاسبات منتخب | `IMPLEMENTED_WITHIN_CATALOG`؛ ۶۴ عملیات |
| C | حسابان، چندمتغیره، ODE، جبر خطی/آمار منتخب | `IMPLEMENTED_WITH_LIMITS`؛ ۲۸ عملیات |
| D | روش‌های عددی، منطق/گسسته/هندسه و آمار منتخب | `IMPLEMENTED_WITH_LIMITS`؛ ۱۹ عملیات |
| E | نظریهٔ اعداد، گراف، هندسهٔ محاسباتی و استنباط منتخب | `IMPLEMENTED_WITH_LIMITS`؛ ۱۴ عملیات |
| F | plot sampled، intent فارسی محدود و مربی تمرین پنج‌مهارتی | `PARTIAL`؛ ۱ عملیات محاسباتی + پنج skill آموزشی |
| G | Cloud-only، عملیات، امنیت میزبان و privacy | `BLOCKED`؛ پیش‌نیازها مستندند، deployment واقعی انجام نشده |
| H | قواعد رسمی، blind eval، اثر آموزشی، audit مستقل و دفاع | `NOT_RUN`؛ ابزار کمکی و برنامه موجودند، ارزیابی واقعی نیست |

عدد ۱۲۶ فقط شمار عملیات محاسباتی رجیستری B–F است؛ skillهای آموزشی و legacy جزو آن نیستند.

## معیار پذیرش هر feature جدید

قرارداد ورودی/خروجی، دامنه و محدودیت، پیچیدگی/بودجه، حالت undefined/singular، verifier یا invariant، تست مثبت/منفی/مرزی، UI/API parity، dependency/license/cost، provenance و red-team باید همراه هر feature باشد. افزایش LOC یا count بدون این شواهد پیشرفت محسوب نمی‌شود.

## شواهد فاز F در 0.6

- ۵ skill؛ ۵٬۰۰۰ تمرین تولیدشده و بررسی‌شده از ۲۰۰ seed × ۵ item × ۵ skill.
- oracle از متن سؤال خروجی مورد انتظار را مستقل می‌سازد و با endpoint checker مقایسه می‌کند.
- ۱۰٬۰۰۰ SHA-256 fingerprint: input/expected و observed output برای هر case.
- mismatch مشاهده‌شده صفر؛ محدود به مولد/مهارت‌های مصنوعی موجود.
- ابزار split audit روی fixture مصنوعی: structural pass؛ blindness و independent custody اثبات نشده.

## مانع‌ها و توقف‌ها

- هیچ Cloud provider تا زمان benchmark واقعی برای CPU/memory/startup و هزینه انتخاب نمی‌شود.
- شیوه‌نامهٔ رسمی محور باید از آموزش‌وپرورش/سامانه رسمی گرفته شود؛ مقالهٔ ثانویه و بازنشر جای آن نیست.
- `D:USR-003` صرفاً با تصمیم انسانی تغییر می‌کند.
- license، vulnerability scan، lockfile/signature، host auth/rate limit/log retention و دو ممیزی مستقل بازند.
- هر هزینهٔ اجباری یا الزام کارت/اشتراک، قید صفرهزینه را نقض می‌کند و مسیر مربوط رد می‌شود.

## Gateها

| Gate | وضعیت | شرط بسته‌شدن |
|---|---|---|
| G0 | `PARTIAL/UNKNOWN` | سند رسمی محور، حریم خصوصی/IP، هزینه/میزبان و الزامات دقیق |
| G1 | `PARTIAL` | مستقل‌سازی oracle، test matrix کامل‌تر برای ۱۲۶ operation، fuzz/resource audit |
| G2 | `NOT_RUN` | holdout خانواده‌محور با custodian مستقل، leakage audit، مطالعهٔ اثر آموزشی با رضایت |
| G3 | `BLOCKED` | host واقعی با Cloud-only runtime، region/retention، TLS/auth/abuse/cost/rollback proof |
| G4 | `NOT_RUN` | دو بازبینی مستقل hash-locked، license/IP، demo تکرارپذیر و دفاع عملی دانش‌آموز |

هیچ فاز یا gate بر پایهٔ شبیه‌سازی محلی به PASS ارتقا نمی‌یابد.

## افزودهٔ تصمیم میزبانی — 2026-12-11

- Cloudflare Workers Free برای اجرای backend کامل رد شد (CPU/memory سقف بسیار محدود).
- Hugging Face Spaces compute برای حساب شخصی به PRO نیاز دارد و با قید عدم اشتراک پولی سازگار نیست.
- Render Free فقط نامزد preview کنترل‌شده است و هنوز تأیید نشده؛ محدودیت 0.1 CPU/512MB، sleep و cold start باید در benchmark واقعی سنجیده شود.
- Gate G3 همچنان `BLOCKED` است؛ گزارش رسمی: `CLOUD_HOSTING_FEASIBILITY_2026-12-11_FA.md`.

## افزودهٔ شواهد G1 — Batch 13 (2026-12-11)

- سه oracle مستقل اجرا شدند: Phase D (10,000)، Phase B/C (2,080)، و Math Engine vs SymPy (9,400)؛ مجموع 21,480 check گزارش‌شده و mismatch صفر.
- این مجموعه synthetic/fixed-seed است و بعضی خانواده‌ها ممکن است بین ممیزی‌ها هم‌پوشانی داشته باشند؛ شمارش به معنی 21,480 ورودی یکتا یا اثبات رسمی نیست.
- G1 همچنان `PARTIAL` است؛ fuzz/resource isolation و holdout کور مستقل هنوز بسته نشده‌اند.
- جزئیات: `G1_INDEPENDENT_AUDIT_BATCH13_FA.md` و `GATE_EVIDENCE_MATRIX_v0.9.1_FA.md`.

- fuzz محدود Batch 13: 10,000 ورودی parser و 12,600 payload نامعتبر برای 126 عملیات؛ crash=0 و بازتاب احتمالی=0. این آزمون جایگزین stress test ورودی‌های معتبر و process isolation نیست.

## افزودهٔ صحت پاسخ Cognitive — Batch 14 / 0.9.2-alpha

- خروجی عددی نهایی در Cognitive Agent از نتیجهٔ ساختاریافتهٔ ابزار verified ساخته می‌شود، نه متن آزاد provider.
- هر نتیجهٔ غیر verified یا ترکیب وضعیت‌ها به suppression منتهی می‌شود.
- 769 تست و 10 subtest موفق؛ Gate G1 هنوز به دلیل valid worst-case resource audit، process isolation و dependency/security scans در وضعیت PARTIAL باقی است.

## افزودهٔ Benchmark کاتالوگ — Batch 15 / 0.9.3-alpha

- یک fixture حل‌شده برای هر 126 عملیات پیدا و benchmark شد؛ 120 verifier pass، شش unknown و صفر fail.
- ناسازگاری نمایش دقیق `arithmetic.sqrt` در verifier اصلاح و تست tamper اضافه شد.
- G1 همچنان PARTIAL است؛ benchmark یک نمونهٔ معمولی از هر عملیات است، نه آزمون worst-case یا resource isolation.


## افزودهٔ Preview Access Control — Batch 16 / 0.9.4-alpha

- Basic Auth با secret environment variables و fail-closed در پیکربندی ناقص اضافه شد.
- middleware احراز هویت قبل از خواندن body اجرا می‌شود؛ از buffer شدن درخواست‌های بزرگ unauthenticated جلوگیری می‌کند.
- 777 تست و 10 subtest موفق؛ G3 همچنان BLOCKED تا تکمیل rate limit، dependency/security scan و host validation.

## افزودهٔ Batch 17/18 — 0.9.6-alpha

- متن رضایت بیرونی دیگر ادعای قدیمی ارسال reasoning ذخیره‌شده را ندارد و محدودیت retention سمت provider را روشن می‌کند.
- status gateway محلی فقط registry واقعی خودش را گزارش می‌کند؛ وضعیت Cognitive provider از endpoint جداگانه خوانده می‌شود.
- Gate matrix جاری: `GATE_EVIDENCE_MATRIX_v0.9.6_FA.md`.


## افزودهٔ Batch 19 — 0.9.7-alpha

- تکمیل عملی verifierهای شش fixture قبلی unknown در دامنه‌های صریح؛ catalog fixture benchmark برای ۱۲۶ عملیات اکنون ۱۲۶ pass و بدون unknown/fail است.
- حفظ محدودیت دامنه در simplify/cancel و افزودن آزمون‌های tamper، ورودی مرزی و مشتق/انتگرال پیچیده.
- worker ایزوله برای solver+verifier با سقف CPU/RAM/time و دو slot در هر process؛ integration در math API و chat.
- آزمون هم‌زمانی و benchmark شش workload مصنوعی منابع؛ دو worker overlap واقعی و بیشینهٔ RSS مشاهده‌شده ۱۳۶٬۳۴۷٬۶۴۸ بایت.
- G1 از نظر کد و آزمون داخلی ارتقا یافته اما Gate رسمی PARTIAL است تا Windows native، host load/worst-case و review مستقل تکمیل شود.
- نسخهٔ جاری software RC برابر `0.9.7-alpha` است؛ همچنان production-ready نیست.
