# فهم‌یار 0.9.0-alpha — برش نخست موتور عبارت حسابی فارسی

**نسخه:** `0.9.0-alpha`  
**وضعیت:** `PARTIAL_INTERNAL_ALPHA`  
**رجیستری محاسباتی:** ۱۲۶ عملیات محدود در فازهای B تا F؛ فاز A میراثی و جداست.  
**مربی تمرین:** ۵ مهارت ساختگی، دقیق و بدون ذخیرهٔ پیشرفت.  
**عدم‌ادعا:** این نسخه تمام ریاضیات، proof assistant عمومی، محصول نهایی، runtime مستقر یا اثر آموزشی اثبات‌شده نیست.

## قابلیت افزوده‌شده در 0.9.0-alpha

- **مفسر محدود عبارت حسابی فارسی:** ارقام فارسی/عربی/لاتین و بخشی از عددهای نوشتاری فارسی، چهار عمل اصلی، توان و پرانتز را با grammar صریح و Pratt parser به عبارت استاندارد تبدیل می‌کند.
- **اتصال به گفت‌وگوی تأییدشده:** عبارت به `arithmetic.evaluate` و Typed Math IR می‌رود؛ اجرا همچنان نیازمند تأیید صریح کاربر است.
- **بازبینی جواب:** یک بازبینی نمادین جداگانه نتیجهٔ موتور حساب را با عبارت اصلی مقایسه می‌کند. نتیجه در وضعیت `fail` یا `unknown` منتشر نمی‌شود.
- **رابط خواناتر:** عبارت استانداردشده و نتیجهٔ دقیق حسابی در کارت گفت‌وگو نمایش داده می‌شود.

**محدودیت مهم 0.9:** این موتور هنوز فهم عمومی زبان طبیعی، مسئله‌های متنی چندمرحله‌ای، همهٔ عبارات ریاضی یا استدلال آزاد ندارد. مدل زبانی بیرونی همچنان خاموش است.

## قابلیت‌های افزوده‌شده در 0.8.2-alpha

- **گفت‌وگوی ریاضی stateless:** `/api/chat/propose` یک متن فارسی را با الگوهای دقیق محدود تفسیر می‌کند؛ `/api/chat/execute` تنها پس از تأیید صریح proposal اجرا می‌شود.
- **Typed Math IR v1:** متغیر، دامنه، معلوم‌ها، مجهول‌ها، قیدها، source spans، فرض‌ها و ambiguity در ساختاری نسخه‌دار؛ متن خام در IR ذخیره نمی‌شود.
- **راستی‌آزمای مستقل محدود:** verifier برای حل معادلهٔ تک‌متغیره، ساده‌سازی/بسط/تجزیه/کسر نمادین، مشتق و انتگرال نامعین. خروجی چت فقط با `verification.status=pass` جواب را منتشر می‌کند.
- **Result Envelope v1:** وضعیت pipeline، solver، verifier، محدودیت‌ها و provenance نسخه‌دار.
- **UI گفت‌وگو:** پیش‌نمایش proposal/IR و دکمهٔ تأیید؛ محتوای ورودی با DOM `textContent` نمایش داده می‌شود؛ تاریخچه در حافظهٔ سرور یا browser storage ذخیره نمی‌شود.
- **درگاه مدل خارجی fail-closed:** وضعیت provider خاموش است؛ هیچ provider یا تماس شبکه‌ای فعال نیست. ماژول policy تنها شروط رضایت/هزینه/منطقه/retention را کنترل می‌کند و فرستندهٔ داده ندارد.


## قابلیت‌های افزوده‌شده در 0.8.3-alpha

- **ورود فایل JSON:** فایل حداکثر ۲۴ KiB در مرورگر خوانده می‌شود؛ ریشه باید شیء JSON باشد و عمق، طول آرایه، شمار گره‌ها، طول رشته و کلیدهای حساس کنترل می‌شوند.
- **ورود CSV آماری:** فقط یک ستون عددی، حداکثر ۵۰۰ مقدار؛ ارقام فارسی/عربی به رقم استاندارد تبدیل می‌شوند. این import به `statistics.describe` نگاشت می‌شود.
- **پیش‌نمایش و تأیید:** هیچ فایل به‌طور خودکار ارسال یا اجرا نمی‌شود؛ کاربر ابتدا preview را می‌بیند، سپس داده را به فرم منتقل می‌کند و در نهایت خودش دکمهٔ حل را می‌زند.
- **پایداری رابط گفت‌وگو:** درخواست‌های قبلی هنگام ارسال درخواست تازه یا پاک‌سازی لغو می‌شوند؛ خروجی دیررس کنار گذاشته می‌شود، proposal قبلی منقضی می‌شود، متن در خطای شبکه بازمی‌گردد و تاریخچهٔ DOM حداکثر ۴۰ پیام نگه می‌دارد.
- **کنترل کیفیت بسته:** SHA-256 و اندازهٔ تمام فایل‌های فهرست‌شده در manifest با ابزار مستقل بررسی می‌شود؛ دارایی‌های وب اکنون ۴ فایل mirror شده‌اند.
- **راهنمای محیط تمیز Windows:** `scripts/verify_clean_windows.ps1` محیط مجازی جدا می‌سازد، وابستگی‌ها را فقط در همان محیط نصب می‌کند و سپس آزمون‌ها را اجرا می‌کند. این script در Windows واقعی این نوبت اجرا نشده است.

**حد CSV:** فایل چندستونی، نقل‌قول‌دار، فرمول spreadsheet یا جداکننده‌های داخل مقدار پذیرفته نمی‌شود. این ورودی، import عمومی spreadsheet نیست.

## آنچه واقعاً موجود است

- **Planner Preview 0.8:** `/api/math/plan`، قرارداد required/optional برای ۱۲۶ عملیات و fail-closed روی فیلدهای ناقص/ناشناخته؛ `FIELD_SET_PASS` فقط نام فیلدها را می‌سنجد، نه نوع یا معنا. solver/verifier اجرا نمی‌شوند.

- **موتور محاسباتی:** dispatcher بسته و نسخه‌دار؛ parser نمادین allowlist؛ عملیات exact و approximate با قراردادهای محدود؛ رد ناشناخته‌ها و ورودی‌های خارج از بودجه.
- **فازهای B تا E:** ۱۲۵ عملیات در حساب، جبر، حسابان، چندمتغیره، ODE خطی محدود، جبر خطی، آمار، احتمال، روش‌های عددی، نظریهٔ اعداد، گراف و هندسهٔ محاسباتی منتخب.
- **فاز F:** یک عملیات نمونه‌برداری تابع، قالب‌های محدود تفسیر فارسی، پنج مهارت مربی تمرین و اکنون مسیر گفت‌وگوی تأییدشده با verifier محدود. مهارت‌های تمرین جزء شمارش ۱۲۶ عملیات رجیستری نیستند.
- **رابط:** UI فارسی RTL و واکنش‌گرا، فرم پویا، JSON پیشرفته، نمایش خروجی، نمودار نمونه‌برداری‌شده و مربی تمرین.
- **API:** همهٔ محاسبات در FastAPI سمت سرور؛ request size cap، پاسخ API با no-store، security headers، request ID موقتی، schema سخت‌گیر و OpenAPI/docs خاموش.
- **ارزیابی:** ابزار جداسازی ساختاری development/holdout برای دادهٔ مصنوعی؛ این ابزار قادر به اثبات کورماندن واقعی یا custody مستقل نیست.

## محدودهٔ مربی تمرین (فاز F)

مهارت‌ها: معادلهٔ خطی، جمع کسر، درصد، دنبالهٔ حسابی و ریشه‌های درجهٔ دوی تجزیه‌پذیر. تمرین‌ها با seed و شناسهٔ محدود بازتولید می‌شوند؛ پاسخ درست با حساب دقیق سنجیده می‌شود؛ پاسخ غلط پاسخ نهایی را آشکار نمی‌کند؛ راهنماها در UI مرحله‌به‌مرحله درخواست می‌شوند. همهٔ تمرین‌ها مصنوعی‌اند و هیچ نام، حساب کاربری یا تاریخچه‌ای ذخیره نمی‌شود.

**مرز مهم:** seed در درخواست/پاسخ قابل مشاهده است و مولد رمزنگاری نیست؛ این ابزار تمرین کلاسی است، نه آزمون امن یا سامانهٔ ضدتقلب. API بدون session state نمی‌تواند ترتیب راهنماها را در برابر درخواست مستقیم تضمین کند؛ ترتیب تک‌به‌تک در رابط رعایت می‌شود.

## راه‌اندازی توسعهٔ محلی

```bash
python -m venv .venv
# محیط را فعال کنید
python -m pip install -r requirements.txt
python -m uvicorn fahmyar_core.api:app --host 127.0.0.1 --port 8000
```

این اجرا فقط برای توسعه/آزمون است. قید پروژه برای runtime محصول Cloud-only است. نبود میزبان واقعیِ تأییدشده به معنی `BLOCKED` است؛ localhost یا deployment فرضی جایگزین نیست.

## مسیرهای API

- `GET /api/health`
- `GET /api/chat/capabilities`
- `POST /api/chat/propose`
- `POST /api/chat/execute`
- `GET /api/ai/provider-status`
- `GET /api/math/operations`
- `GET /api/math/capabilities`
- `GET /api/ops/preflight` — پیش‌بررسی صادقانه؛ وضعیت میزبان را تصدیق نمی‌کند.
- `POST /api/math/plan` — پیش‌نمایش redacted Math IR / Solver Planner، بدون اجرا
- `POST /api/math/solve`
- `POST /api/math/interpret-fa` — چهار الگوی محدود؛ فقط پیشنهاد، اجرای جداگانه لازم است.
- `POST /api/analyze` — مسیر میراثی تحلیل گام‌به‌گام.
- `GET /api/learning/skills`
- `POST /api/learning/practice`
- `POST /api/learning/hint`
- `POST /api/learning/check`
- `GET /` و `GET /static/*` — رابط وب.

OpenAPI و مسیرهای مستندات عمومی در این build غیرفعال‌اند. قرارداد کامل در `API_CONTRACT_FA.md` آمده است.

## آزمون و بازتولید

```bash
pytest -q
python tools/extract_operation_contracts.py --check
python tools/audit_planner.py --out reports/PLANNER_CONTRACT_AUDIT_v0.8.3-alpha.json
node --check web/app.js
node --check web/input_import.js
node --test tests/js/input_import.test.cjs
python tools/verify_web_asset_parity.py
python -m compileall -q fahmyar_core tools verify_corpus.py
python tools/audit_learning_oracle.py --out reports/PHASE_F_LEARNING_ORACLE_v0.8.3-alpha.json
python tools/audit_blind_split.py \
  --development tests/fixtures/blind_split/development.json \
  --holdout tests/fixtures/blind_split/holdout.json \
  --out reports/BLIND_SPLIT_TOOL_FIXTURE_DEMO_v0.8.3-alpha.json
python tools/api_smoke_0_8_3.py
python tools/audit_phase_d_10k.py --out reports/PHASE_D_10K_HASHED_ORACLE_v0.8.3-alpha.json
python tools/audit_phase_e_independent.py --out reports/PHASE_E_INDEPENDENT_ORACLE_v0.8.3-alpha.json
python tools/build_manifest.py
python tools/verify_package_manifest.py
```

شواهد این build:
- آزمون خودکار پس از ادغام 0.8.3: **۴۹۵ passed / ۰ failed** (0.8.3-alpha; محیط ساخت با نسخه‌های نصب‌شدهٔ زیر کف امنیتی) در source tree.
- API smoke نسخهٔ 0.8.3: **۱۹/۱۹**؛ API parameter surface شامل ۱۶ route و صفر پارامتر query/header/form تعریف‌شده.
- operation contract registry: **۱۲۶/۱۲۶**؛ Planner contract audit: **۲۶۲/۲۶۲**.
- `compileall`, `node --check` و برابری byte-level بین `web/*` و `fahmyar_core/assets/web/*`: **PASS**؛ manifest بسته: **۳۵۴/۳۵۴** فایل، صفر خطا.
- B/C: **۲٬۰۸۰** بررسی؛ Phase D: **۱۰٬۰۰۰** مورد؛ Phase E: **۱٬۶۹۰**؛ مربی تمرین: **۵٬۰۰۰**؛ mismatch گزارش‌شده در scope هر ممیزی صفر.
- نسخه‌های نصب‌شده در محیط سازنده: FastAPI **0.128.2** و Pydantic **2.13.5**؛ هر دو پایین‌تر از کف metadata هستند؛ بنابراین dependency floor همچنان `FAIL` و آزمون روی stack اصلاح‌شده `NOT_RUN` است.
- فاز B/C: ۲٬۰۸۰ بررسی مستقل انتخاب‌شده؛ mismatch گزارش‌شده صفر.
- فاز D: ۱۰٬۰۰۰ case مصنوعیِ ممیزی‌شده؛ mismatch گزارش‌شده صفر.
- فاز E: ۱٬۶۹۰ case مصنوعیِ ممیزی‌شده؛ mismatch گزارش‌شده صفر.
- فاز F تمرین: ۵٬۰۰۰ case در پنج مهارت؛ ۱۰٬۰۰۰ fingerprint ورودی/مشاهده؛ mismatch گزارش‌شده صفر.
- دمو ابزار holdout: ۲ رکورد development و ۲ رکورد holdout؛ `PASS_STRUCTURE_ONLY`، درحالی‌که blindness=`NOT_VERIFIABLE_FROM_FILES` و independent custody=`NOT_RUN` است.
- TASK-010 میراثی: ۱۸۱ رکورد، ۲٬۶۳۴ مقایسهٔ فیلدی و صفر اختلاف در دامنهٔ بررسی‌شده؛ یک اختلاف برچسب انسانی همچنان باز است.

هش‌ها fingerprint رکوردهای واقعی و قابل‌بازتولیدند؛ اثبات صحت عمومی، استقلال مطلق oracle یا generalization نیستند. جزئیات خام در `reports/` است.

## حریم خصوصی و حدود عملیاتی

در برنامه persistence مسئله/تمرین خاموش است؛ مربی تمرین هیچ پروفایل یا سابقه‌ای نمی‌سازد. API پاسخ‌های no-store و request ID موقتی دارد؛ request ID در این نسخه ذخیره یا log نمی‌شود. این کنترل‌ها سیاست logging و retention میزبان ابری را ثابت نمی‌کنند. auth، rate limit توزیع‌شده، abuse monitoring، process isolation، TLS/HSTS edge، region و backup/deletion policy در میزبان واقعی هنوز اجرا و ارزیابی نشده‌اند.

## کنترل وابستگی و امنیت

حداقل نسخهٔ نصب در metadata: FastAPI `>=0.163.2` و Pydantic `>=2.14.2`. `/api/ops/preflight` کف نسخهٔ نصب‌شده را بررسی می‌کند. در محیط توسعهٔ فعلی نسخه‌های قدیمی‌تر هستند؛ DNS اجازهٔ نصب نسخه‌های اصلاح‌شده را نداد، بنابراین اجرای آزمون روی stack اصلاح‌شده و vulnerability DB scan هنوز `NOT_RUN` است. پیش از deploy باید روی محیط تمیز و با dependencyهای اصلاح‌شده دوباره تست شود.

## Gateها و وضعیت

`G0=PARTIAL/UNKNOWN`; `G1=PARTIAL`; `G2=NOT_RUN`; `G3=BLOCKED`; `G4=NOT_RUN`.

`D:USR-003` فقط با adjudication انسانی تغییر می‌کند. مجوز پروژه `NOT_SET` است؛ vulnerability DB scan و دو ممیزی مستقل hash-locked کامل نیستند. محصول به‌عنوان نهایی، deploy-ready یا پذیرفته‌شدهٔ جشنواره معرفی نمی‌شود.


### پیش‌نمایش مسیر حل در نسخهٔ 0.8
در میزکار می‌توان پیش از اجرا، «پیش‌نمایش مسیر حل» را دید. نسخهٔ ۰٫۸ قرارداد نام فیلدهای هر ۱۲۶ عملیات را بررسی می‌کند؛ این بررسی نوع/بازه/معنای مقادیر نیست و هیچ محاسبه‌ای انجام نمی‌دهد. endpoint سلامت نیز نسخهٔ محصول را جدا از نسخهٔ موتور و Planner اعلام می‌کند.


## راستی‌آزمایی جشنواره
گزارش جست‌وجوی 2026-12-09 در `FESTIVAL_RULES_RESEARCH_UPDATE_2026-12-09_v1.2_FA.md` است. منبع اولیهٔ رسمی برای شیوه‌نامهٔ تخصصی محور هدف هنوز احراز نشده؛ G0 به همین دلیل `PARTIAL/UNKNOWN` می‌ماند.


## مسیر گفت‌وگوی تأییدشده (0.8.2-alpha)

### نمونهٔ پیشنهاد

`POST /api/chat/propose`

```json
{"text":"معادله ۲x+۱=۹ را حل کن"}
```

پاسخ proposal شامل operation، دادهٔ استخراج‌شده، Typed Math IR، پیش‌نمایش مسیر حل، `proposal_id` و `requires_confirmation=true` است. در این مرحله `execution_performed=false` است.

### اجرای تأییدشده

کلاینت باید دقیقاً داده/IR پیشنهاد را بازبینی کند و سپس آن را همراه `confirmed=true` به `POST /api/chat/execute` بفرستد. شناسهٔ proposal برای تشخیص تغییر محتوای پیشنهاد محاسبه می‌شود؛ **توکن امنیتی یا جایگزین احراز هویت نیست**. endpoint stateless است و نگهداری نشست ندارد.

### محدودهٔ verifier

گفت‌وگوی آزاد فقط عملیات دارای verifier مستقل مشخص را می‌پذیرد: حل معادلهٔ یک‌متغیره، simplify/expand/factor/cancel، derivative و انتگرال نامعین. برای عملیات خارج از این دامنه باید از میزکار ساختاریافته استفاده شود. `unknown`, `fail` و `not_run` جواب را سرکوب می‌کنند.

Verifierهای این milestone از SymPy استفاده می‌کنند؛ به همین دلیل independent در این متن به «مسیر محاسبه/مقایسهٔ جدا از خروجی اعلامی solver» اشاره دارد، نه استقلال الگوریتمی/سازمانی کامل یا اثبات ریاضی عمومی.

### AI/provider

این release مدل زبانی بیرونی فعال ندارد. parser مکالمه‌ای deterministic و template-based است. هیچ‌گونه متن مسئله، IR یا فایل به provider خارجی ارسال نمی‌شود. `/api/ai/provider-status` وضعیت disabled را گزارش می‌کند. ماژول `provider_gateway.py` فقط سیاست fail-closed رضایت و شروط لازم را مدل می‌کند؛ ارسال شبکه‌ای در این نسخه پیاده نشده است.

## مرزهای نسخه

OCR، دست‌خط، PDF intake، صوت، حافظهٔ پایدار، حساب کاربری، UI مبتنی بر React/assistant-ui، multi-agent و Cloud runtime در این release پیاده نشده‌اند. نسخهٔ محصول همچنان internal alpha و deployment همچنان BLOCKED است.

## کاتالوگ افزایشی نسخهٔ 0.8.3-alpha
`FAHMYAR_CATALOG_DELTA_v2.5.csv` فقط نیازمندی‌های جدید/متأثر از این build را ثبت می‌کند. وضعیت PARTIAL برای هر مورد فاقد browser E2E یا اجرای واقعی Windows حفظ شده است؛ این دلتا جایگزین کاتالوگ مادر ۲٬۸۲۸ ردیفی نیست.


## شواهد build نسخهٔ 0.8.3-alpha (2026-12-10)
- آزمون Python: **۴۹۵/۴۹۵ PASS**؛ اجرای کامل روی interpreter موجود Python 3.13.
- آزمون مستقل Node برای import: **۸/۸ PASS**؛ syntax check هر دو فایل JS موفق.
- compileall: PASS؛ parity دارایی وب: **۴/۴** بایت‌به‌بایت.
- API smoke: **۱۹/۱۹ PASS**؛ این تست صحت انعکاس وضعیت وابستگی را نیز بررسی می‌کند، نه اینکه نسخه‌های فعلی را امن اعلام کند.
- operation contract: **۱۲۶/۱۲۶**؛ Planner: **۲۶۲/۲۶۲**.
- Phase D: **۱۰٬۰۰۰** case، صفر mismatch؛ Phase E: **۱٬۶۹۰** case، صفر mismatch؛ تمرین: **۵٬۰۰۰** case، صفر mismatch؛ همه فقط در محدودهٔ ممیزی‌شده.
- R6: ۱۸۱ رکورد، ۷۰ مورد غیراتمی، صفر اختلاف؛ blind fixture: `PASS_STRUCTURE_ONLY` فقط، blindness و custody مستقل `NOT_RUN`.
- wheel نسخهٔ 0.8.3 ساخته و smoke شده؛ dependencyها در این محیط به stack اصلاح‌شده ارتقا نیافته‌اند.
- مرورگر E2E: `BLOCKED` به‌علت سیاست Chromium (`ERR_BLOCKED_BY_ADMINISTRATOR`)؛ اسکریپت Windows واقعی `NOT_RUN`.
