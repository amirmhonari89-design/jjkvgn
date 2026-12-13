# قرارداد API فهم‌یار — 0.8.2-alpha

## اصول

محاسبات ریاضی فقط در سرور و از طریق registry بسته انجام می‌شود. UI مرجع جواب نیست. مربی تمرین یک API stateless جداگانه دارد و دادهٔ کاربر را ذخیره نمی‌کند. پاسخ‌های `/api/*` با `Cache-Control: no-store` برمی‌گردند. بدنهٔ درخواست حداکثر ۳۲٬۷۶۸ بایت است. خطاهای اعتبارسنجی دادهٔ ارسال‌شده را بازتاب نمی‌دهند. OpenAPI و docs عمومی خاموش‌اند.

## مسیرها

| Method | Path | کارکرد |
|---|---|---|
| GET | `/api/health` | نسخه، سلامت runtime و تعداد عملیات/مهارت |
| GET | `/api/chat/capabilities` | محدودهٔ دقیق گفت‌وگو، provider و persistence |
| POST | `/api/chat/propose` | ساخت Typed Math IR و proposal؛ بدون اجرا |
| POST | `/api/chat/execute` | اجرای proposal تأییدشده و انتشار جواب فقط در verifier PASS |
| GET | `/api/ai/provider-status` | وضعیت درگاه مدل بیرونی (در این نسخه disabled) |
| GET | `/api/math/operations` | ۱۲۶ شناسه، دامنه، فاز و metadata |
| GET | `/api/math/capabilities` | دامنه و محدودیت‌های واقعی موتور |
| GET | `/api/ops/preflight` | وضعیت محلی در کنار blockerهای محیط خارجی |
| POST | `/api/math/plan` | پیش‌نمایش redacted مسیر حل، بدون اجرای عملیات |
| POST | `/api/math/solve` | اجرای عملیات موجود در registry |
| POST | `/api/math/interpret-fa` | پیشنهاد از چهار قالب فارسی محدود؛ بدون اجرا |
| POST | `/api/analyze` | تحلیل گام‌به‌گام legacy |
| GET | `/api/learning/skills` | پنج مهارت مصنوعی |
| POST | `/api/learning/practice` | ساخت حداکثر پنج تمرین بازتولیدپذیر |
| POST | `/api/learning/hint` | دریافت یک راهنمای مشخص |
| POST | `/api/learning/check` | بررسی پاسخ دقیق |
| GET | `/`, `/static/*` | رابط و assetها |

`/docs`, `/redoc`, `/openapi.json` در این build غیرفعال هستند.

## Math solve

درخواست عمومی:

```json
{
  "operation": "number_theory.chinese_remainder_general",
  "data": {"remainders": [2, 6], "moduli": [4, 8]}
}
```

عملیات باید دقیقاً در registry نسخه‌دار وجود داشته باشد. schema خروجی validate می‌شود؛ عملیات ناشناخته یا خارج از بودجه باید fail-closed/abstain کند. قراردادهای هر operation در catalog و schema ثبت شده‌اند.

## Preflight عملیاتی

`GET /api/ops/preflight` فقط چیزهایی را گزارش می‌کند که در process قابل مشاهده‌اند. deployment location، provider/region، TLS edge، میزبان rate limiting، log retention، هزینهٔ صفر در استفادهٔ واقعی و مجوز مقررات جشنواره از داخل برنامه قابل اثبات نیستند و `UNKNOWN`/`NOT_RUN` می‌مانند. overall محلی `PARTIAL` به معنی آمادگی deploy نیست.

## مربی تمرین (Phase F extension)

### فهرست مهارت‌ها

`GET /api/learning/skills` پاسخ شامل `persistence=disabled`, `synthetic_only=true` و پنج skill ID است.

### ساخت تمرین

`POST /api/learning/practice`

```json
{"skill_id":"linear_equation","seed":20261209,"count":1}
```

`seed` عدد صحیح ۳۲بیتی؛ `count` بین ۱ تا ۵. خروجی شامل question، challenge ID و answer format است؛ مقدار مورد انتظار و راه‌حل در پاسخ اولیه برگردانده نمی‌شود. شناسه از skill/seed/index تشکیل می‌شود و محرمانه یا غیرقابل حدس نیست.

### راهنما

`POST /api/learning/hint`

```json
{"challenge_id":"linear_equation:20261209:0","hint_index":0}
```

خروجی یک راهنمای مشخص و `has_more` را برمی‌گرداند. UI index را مرحله‌به‌مرحله افزایش می‌دهد. چون API stateless است، سرور ترتیب تاریخی درخواست‌ها را enforce نمی‌کند و کلاینت دستکاری‌شده می‌تواند index بعدی را زودتر درخواست کند.

### بررسی پاسخ

`POST /api/learning/check`

```json
{"challenge_id":"linear_equation:20261209:0","answer":"3"}
```

پاسخ درست با Fraction exact بررسی می‌شود. جواب غلط یا قالب نامعتبر، جواب نهایی و گام‌های حل را فاش نمی‌کند. پس از پاسخ درست، راه‌حل تشریحی باز می‌شود.

پنج skill: `linear_equation`, `fraction_addition`, `percentage_of`, `arithmetic_sequence`, `quadratic_roots` (ریشه‌های صحیحِ متمایز و تجزیه‌پذیر). این مجموعه curriculum کامل نیست.

**امنیت/آموزش:** XorShift32 برای آزمون و reproducibility است، نه CSPRNG. seed قابل مشاهده است. این قابلیت برای تمرین است، نه امتحان امن، ضدتقلب، هویت‌محور یا رتبه‌بندی. هیچ اطلاعات دانش‌آموزی لازم نیست و چیزی ذخیره نمی‌شود.

## پیشنهاد متن فارسی و نمودار

`POST /api/math/interpret-fa` چهار pattern محدود را parse می‌کند و `requires_confirmation=true` برمی‌گرداند. فقط پس از انتقال پیشنهاد به فرم و اجرای جداگانهٔ کاربر، solver فراخوانی می‌شود. تفسیر آزاد زبان طبیعی پشتیبانی نمی‌شود.

`visualization.sample_function_2d` نقاط محدود تابع را نمونه‌برداری می‌کند؛ نمودار نمونه‌برداری‌شده اثبات پیوستگی، مشتق‌پذیری یا رفتار بین نقاط نیست.

## کنترل‌های HTTP و محدودیت میزبان

- body cap: ۳۲ KiB، از جمله درخواست chunked در middleware.
- API no-store، `X-Request-ID` ephemeral، CSP، nosniff، frame deny، permissions policy و same-origin resource/opener policy.
- auth، rate-limit توزیع‌شده، quota، abuse monitoring، process isolation، TLS/HSTS edge و provider retention هنوز در میزبان واقعی استقرار/ممیزی نشده‌اند؛ استفادهٔ عمومی تا G3 `BLOCKED` است.


## v0.8 — پیش‌نمایش قراردادمحور مسیر حل (`POST /api/math/plan`)

نسخهٔ Planner `0.2.0` و Math IR Preview `1.1` است. هر درخواست باید operation را در registry بسته داشته باشد و نام فیلدهای `data` با قرارداد required/optional همان operation تطبیق کند. قراردادها در `fahmyar_core/assets/schemas/operation_contracts_v1.json` نگهداری می‌شوند و SHA-256 فایل‌های منبع guard هنگام بارگذاری registry بررسی می‌شود.

- ۱۲۵ عملیات قرارداد خود را از guardهای `_keys` قبل از دسترسی به مقدار داده استخراج می‌کنند؛ قرارداد `visualization.sample_function_2d` از precondition inline در `phase_f.py` ثبت شده است.
- فیلد الزامی مفقود یا فیلد ناشناخته با `invalid_input` رد می‌شود؛ نام و مقدار فیلد ناشناخته در پاسخ بازتاب نمی‌یابد.
- `input_contract.status=FIELD_SET_PASS` فقط تطبیق **نام فیلدها** را می‌رساند؛ `value_type_validation=NOT_RUN` و `semantic_validation=NOT_RUN` باقی می‌مانند.
- `solver_plan.execution_status=NOT_RUN`، `verification_plan.status=NOT_RUN`، `execution_performed=false` و `persistence="disabled"` برقرار است.
- این endpoint solver/verifier را فراخوانی نمی‌کند و خروجی آن گواهی صحت نیست. برای محاسبه، endpoint جداگانهٔ `/api/math/solve` لازم است.
- هر تغییر در فایل‌های منبع guard، hash را stale می‌کند و planner fail-closed می‌شود تا registry مجدداً استخراج و بررسی شود.

## پیش‌بررسی امنیت وابستگی‌ها (`GET /api/ops/preflight`)

preflight نسخهٔ نصب‌شدهٔ FastAPI و Pydantic را با حداقل نسخه‌های اصلاح‌شدهٔ ثبت‌شده در `ops.py` مقایسه می‌کند. پایین‌تر بودن نسخه باعث `security_dependency_minimums=FAIL` و `overall_status=FAIL` می‌شود. این کنترل فقط version floor است؛ اسکن کامل CVE/OSV، سازگاری runtime با نسخه‌های تازه و ممیزی انسانی مستقل را ثابت نمی‌کند.


## مسیر مکالمه‌ای تأییدشده (0.8.2)

### Proposal

`POST /api/chat/propose`

```json
{"text":"معادله ۲x+۱=۹ را حل کن"}
```

- `text`: متن ۳ تا ۵۰۰ نویسه.
- خروجی `proposal_ready` شامل operation، data، IR v1، plan خلاصه، proposal_id و `requires_confirmation=true` است.
- این endpoint هیچ solverی را اجرا نمی‌کند و هیچ داده‌ای را persist نمی‌کند.
- متن نامشخص با `not_interpreted` برمی‌گردد؛ parser حدس آزاد نمی‌زند.

### Execute

`POST /api/chat/execute`

بدنه باید شامل `proposal_id`, `operation`, `data`, `ir`, `confirmed=true` باشد. `proposal_id` از canonical JSON عملیات/داده/IR به دست می‌آید تا تغییرات بین preview و execute تشخیص داده شوند؛ این شناسه توکن امنیتی نیست و backend auth/session برقرار نمی‌کند.

pipeline به ترتیب IR validation → تطبیق IR با دادهٔ عملیات → planner contract → solver → independent verifier اجرا می‌شود. جواب فقط در صورت `verification.status=pass` در `answer` قرار می‌گیرد؛ در غیر این صورت `answer=null` است.

### Verifier boundary

پشتیبانی چت: `school.solve_equation`, `symbolic.simplify`, `symbolic.expand`, `symbolic.factor`, `symbolic.cancel`, `calculus.derivative`, `calculus.integral` (نامعین). عملیات خارج از این فهرست در chat پذیرفته نمی‌شود؛ API structured solver مستقل باقی است.

### Provider policy

`GET /api/ai/provider-status` و `GET /api/chat/capabilities` اعلام می‌کنند که provider بیرونی disabled است. هیچ network adapter فعال نیست. `provider_gateway.py` فقط consent gate را enforce می‌کند و اجرای درخواست خارجی را رد می‌کند تا بررسی zero-cost, region, terms/training, retention/deletion و approval جداگانه انجام شود.
