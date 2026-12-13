# ماتریس شواهد Gate — فهم‌یار 0.7.0-alpha

تاریخ: 2026-12-09. دامنه: source tree نسخهٔ 0.7.0-alpha و artifactهای محلی همین build.

| Gate | وضعیت | شواهد قابل مشاهده | شکاف / مانع |
|---|---|---|---|
| G0_SCOPE_AND_RULES | `PARTIAL/UNKNOWN` | research log نسخهٔ پایه و دریافت بستهٔ پروژه | شیوه‌نامهٔ رسمی جاریِ محور برنامه‌نویسی/هوش مصنوعی و شرط‌های داوری هنوز از منبع اولیهٔ رسمی تثبیت نشده؛ هزینهٔ صفرِ مسیر Cloud نیز احراز نشده |
| G1_CORE_CORRECTNESS | `PARTIAL` | ۴۵۹ تست؛ planner audit ۱۳۵/۱۳۵؛ ۱۲۶ عملیات؛ شواهد B/C/D/E/F و TASK-010 پایه | planner صحت حل را ثابت نمی‌کند؛ verifier مستقل همهٔ عملیات و fuzz/edge کامل نیست؛ oracleهای B/C/D/E/F دامنهٔ محدود دارند |
| G2_GENERALIZATION_AND_EDUCATION | `NOT_RUN` | fixture جدایی ساختاری: ۲ dev + ۲ holdout | blindness=`NOT_VERIFIABLE_FROM_FILES`; independent custody=`NOT_RUN`; مطالعهٔ آموزشی/دانش‌آموزی اجرا نشده |
| G3_CLOUD_PRIVACY_AND_OPERATIONS | `BLOCKED` | کد API محلی؛ body cap 32 KiB؛ no-store و security headers؛ ops preflight محلی | میزبان Cloud انتخاب و ممیزی نشده؛ region، retention، logging، auth، rate limit، abuse detection، TLS edge، concurrency، rollback و هزینهٔ واقعی نامعلوم |
| G4_INDEPENDENT_COMPETITION_READINESS | `NOT_RUN` | اسناد فنی و بستهٔ بازتولیدپذیر؛ راهنمای دفاع دانش‌آموز | دو reviewer مستقل، license/IP review، شیوه‌نامهٔ رسمی، دفاع زنده و گزارش مرحله‌ای جشنواره انجام نشده |

## وضعیت شواهد جدید Planner

| شناسهٔ کاتالوگ | وضعیت v0.7 | دلیل |
|---|---|---|
| `BRAIN-002` | `PARTIAL` | preview ساختاری دارد، ولی IR جامع و schema نوع‌دار برای تمام operationها ندارد |
| `BRAIN-006` | `PARTIAL` | خانوادهٔ حل‌گر با قواعد ثابت پیشنهاد می‌شود؛ planner تطبیقی/بهینه‌ساز نیست |
| `N-013` | `PARTIAL` | اولین پیاده‌سازی preview ساخته شده، تکمیل schema/independent audit باقی است |
| `ENG-004-01` | `PARTIAL` | ساختار JSON وجود دارد؛ schema کامل و versioned برای همهٔ node types/units/assumptions نیست |
| `ENG-004-02` | `NOT_RUN` | oracle مستقل برای صحت معنایی IR اجرا نشده |
| `ENG-004-03` | `PARTIAL` | سقف فیلد/گره/عمق و سقف کلی HTTP هست؛ benchmark منابع planner کامل نیست |
| `ENG-004-04` | `PARTIAL` | سیاست `none_inferred` و assumptions خالی صریح‌اند؛ type/unit/domain inference جامع نداریم |
| `ENG-004-05` | `PARTIAL` | parser allowlist، رد payload نامعتبر و بودجه محدود؛ red-team مستقل کامل نیست |
| `ENG-004-06` | `PARTIAL` | determinism موردی بررسی شد؛ full hermetic build/lockfile/attestation کامل نیست |
| `ENG-010-01` | `PARTIAL` | API contract و خروجی نسخه‌دار موجود است؛ JSON schema جامع planner ندارد |
| `ENG-010-02` | `NOT_RUN` | مقایسهٔ مستقل solver choice با gold policy/benchmark وجود ندارد |
| `ENG-010-03` | `PARTIAL` | resource profile فقط برچسب توصیفی است؛ isolation/benchmark عملیاتی نیست |
| `ENG-010-04` | `PARTIAL` | domain/phase/operation از registry بسته گرفته می‌شود؛ قیود واقعی operation کامل validate نمی‌شوند |
| `ENG-010-05` | `PARTIAL` | تست‌های منفی و parser allowlist داریم؛ red-team گسترده و third-party audit باقی است |
| `ENG-010-06` | `PARTIAL` | تکرارپذیری ساختاری در audit محلی PASS؛ lockfile، امضای release و build hermetic باقی است |

`D:USR-003`، `OPEN-INCONSISTENCY-01` و هر اختلاف برچسب انسانی تغییر نمی‌کنند مگر با adjudication مستند انسانی.

## تفسیر

`PASS` در یک آزمون محدود به همان دامنهٔ آزمون تعلق دارد. این ماتریس هیچ Gate کلی را با موفقیت محدود یک تست ارتقا نمی‌دهد. `G1` در کل همچنان `PARTIAL` است؛ `G2` `NOT_RUN`؛ `G3` `BLOCKED`؛ `G4` `NOT_RUN`.


## اجرای مجدد فاز E در این نوبت

اجرای کامل `audit_phase_e_independent.py` به سقف زمان اجرای محیط خورد؛ نتیجهٔ اجرای مجدد `NOT_RUN_RESOURCE_LIMIT` است. گزارش `PHASE_E_EVIDENCE_CARRYFORWARD_0.7.0-alpha.json` هش گزارش پایه و byte-identity سه فایل solver را می‌نگارد. این carry-forward جایگزین اجرای تازه نیست.
