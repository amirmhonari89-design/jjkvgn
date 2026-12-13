# ممیزی واقعی سورس FAHMYAR و وضعیت MRE

**تاریخ ممیزی:** 2026-12-13  
**نسخهٔ محصول در سورس:** `0.9.8-alpha`  
**شاخهٔ ممیزی/توسعه:** `mre-00-audit-ci-20261213`  
**مبنای مقایسه:** `main` در commit `24ed5ca5607af970b056b28f17af972436ce154f`  
**وضعیت:** ممیزی سورس انجام شد؛ ارتقای اولیهٔ Planner پیاده و آزمون شد؛ IR v2 و حل مسائل چندمرحله‌ای هنوز پیاده نشده‌اند.

---

## 1. دامنهٔ بررسی

سورس واقعی مخزن، از جمله این اجزا بررسی شد:

- `fahmyar_core/math_workbench.py`، `advanced_math.py` و فازهای D/E/F
- `typed_ir.py` و schema نسخهٔ 1
- `planner.py`، `contracts.py` و `conversation.py`
- `math_isolation.py`، `math_worker.py` و `math_result_policy.py`
- مسیرهای `verification.py` و `validator.py`
- API، مسیر Cognitive، تست‌ها، registry و گزارش‌های release

موتور موجود باید توسعه یابد، نه اینکه از صفر جایگزین شود. رجیستری بستهٔ 126 عملیات، parser محدود و امن، حل‌گرهای دقیق و اجرای جداشده در worker دارایی‌های موجود پروژه‌اند.

## 2. معماری جاری که از کد تأیید شد

1. مسیر گفت‌وگو در `conversation.py` ابتدا الگوهای محدود فارسی و parser حسابی را امتحان می‌کند.
2. پیشنهاد گفت‌وگویی در `/api/chat/propose` تولید می‌شود و بدون تأیید اجرا نمی‌شود.
3. `TypedMathIR` فعلی برای proposal ساخته و اعتبارسنجی می‌شود.
4. `plan_math_request` پیش‌نمایش جداگانهٔ عملیات، خلاصهٔ عبارت و روش solver/verifier را تولید می‌کند.
5. اجرای solve در مسیر جداگانه و از طریق worker محدودشده انجام می‌شود؛ نتیجه فقط با سیاست verifier مجاز می‌شود.
6. Planner فقط preview است؛ خود endpoint نه solver را اجرا می‌کند و نه verifier را.

## 3. شکاف‌های معماری با اولویت

### MRE-A01 — دو قرارداد IR جدا

- `typed_ir.py` از `IR_SCHEMA_VERSION = 1.0` استفاده می‌کند.
- `planner.py` قرارداد جداگانهٔ `fahmyar.math_ir.preview` با `IR_VERSION = 1.1` دارد.
- پاسخ گفت‌وگو هر دو نمایش را در قسمت‌های مختلف برمی‌گرداند.
- هنوز یک قرارداد واحد با migration/version compatibility بین IR مکالمه و IR برنامه‌ریز وجود ندارد.

**اقدام:** طراحی و مهاجرت به یک IR نسخه‌دار واحد، با حفظ مرز privacy و رد صریح IR قدیمی/نامعتبر.

### MRE-A02 — مدل معنایی کم‌عمق

در Typed IR فعلی واحد فقط رشته است؛ مدل ابعادی، quantity، entity و رابطهٔ صریح میان موجودیت‌ها وجود ندارد. همچنین در `conversation.py` مقادیر عددی با regex از عبارت استخراج و به‌صورت `Known` درج می‌شوند؛ این کار به‌تنهایی معنای «دادهٔ معلوم مسئله» را اثبات نمی‌کند.

**اقدام:** جداکردن numeric literal از known quantity، تعریف unit/dimension و entity/relation با span و provenance، و پرهیز از حدس واحد یا نقش معنایی.

### MRE-A03 — قراردادهای عملیات فقط نام فیلدها را می‌دانند

`operation_contracts_v1.json` صریحاً `required_optional_field_names_only` و `value_validation: not_inferred` را ثبت می‌کند. Planner کنترل نام فیلدها را انجام می‌دهد؛ اعتبارسنجی نوع، بازه و معنای مقدار در این قرارداد انجام نمی‌شود.

**اقدام:** قرارداد معنایی مستقل برای هر عملیات یا خانوادهٔ عملیات، با type/range/shape/invariant و تست‌های مثبت، منفی و مرزی. تا آن زمان Planner باید وضعیت value validation را NOT_RUN نگه دارد.

### MRE-A04 — Planner فعلی portfolio یا decomposition نیست

انتخاب خانوادهٔ solver با prefix عملیات و metadata رجیستری انجام می‌شود. در نسخهٔ پیشین dependency DAG چندمرحله‌ای یا تجزیهٔ مسئلهٔ کلامی وجود نداشت.

**اقدام:** DAG چندعملیاتی فقط پس از آنکه IR بتواند quantity/entity/relation/unknown/constraint را به‌طور معتبر مدل کند؛ هیچ تجزیه‌ای نباید از روی حدس زبانی اجرا شود.

### MRE-A05 — فهم فارسی محدود است

مسیر گفت‌وگو الگوهای محدود معادله و دستور زبان حسابی کنترل‌شده را می‌پذیرد. مسئله‌های کلامی آزاد مانند نسبت، چند برابر، مجموع، تغییر واحد و روابط چندموجودیتی هنوز به‌صورت عمومی تفسیر نمی‌شوند.

**اقدام:** grammar و ontology کوچک و نسخه‌دار؛ تولید candidate IR، سپس validation و clarification/abstain در ابهام. مدل زبانی، در صورت تأیید آینده، فقط پیشنهاددهندهٔ ساختار باشد نه solver مرجع.

### MRE-A06 — عدم تطابق شناسهٔ نسخه‌ها

در فایل‌های بررسی‌شده:
- package metadata: `0.9.8a0`
- `fahmyar_core.__version__`: `0.9.8-alpha`
- `math_workbench.ENGINE_VERSION`: `0.6.0-alpha`
- `MATH_OPERATIONS_REGISTRY_v4.0.json`: محصول/موتور `0.5.0-alpha`

**اقدام:** یک source of truth نسخه و تولید گزارش/registry از همان مرجع؛ تا آن زمان این تفاوت‌ها باید در provenance آشکار بمانند.

### MRE-A07 — الزامات بیرونی و عملیاتی هنوز gate دارند

- consent مسیر Cognitive یک Boolean سمت client است، نه رسید cryptographic کوتاه‌عمر، متصل به principal/session/content/destination و یک‌بارمصرف.
- محدودیت worker فعلی به هر process مربوط است؛ کنترل global میان چند process/replica اثبات نشده است.
- Cloud-only runtime و میزبان واقعی هنوز BLOCKED هستند؛ هیچ provider یا مقصد خارجی در این مرحله فعال نشده است.

**اقدام:** ابتدا consent امن و سیاست منابع سراسری؛ سپس benchmark و ارزیابی میزبان. هیچ ارسال دادهٔ واقعی به provider بدون gateهای لازم فعال نمی‌شود.

## 4. تغییر پیاده‌شده در این شاخه

### Planner 0.3.0 — Preview-only dependency DAG

Planner اکنون `planner_dag` با schema `fahmyar.planner_dag/1.0` بازمی‌گرداند. گره‌ها:

1. `contract_validation`
2. `expression_preflight`
3. `solver_dispatch`
4. `independent_verification`
5. `explanation_rendering`

یال‌ها و ترتیب توپولوژیک صریح‌اند. این گراف در proposalهای chat نیز نمایش داده می‌شود.

**مرزهای عمدی این milestone:**

- scope فقط `single_operation` است.
- `multi_operation_decomposition = NOT_IMPLEMENTED`.
- solver/verifier/explanation همگی `NOT_RUN` هستند.
- resource profile یک نگاشت ایستا است؛ برای درخواست خاص اندازه‌گیری نشده است.
- DAG هیچ مقدار ورودی، expression خام یا متن کاربر را در خود تکرار نمی‌کند.
- endpoint همچنان preview است و اجرا/ذخیره‌سازی انجام نمی‌دهد.

## 5. شواهد آزمون

### خط مبنا قبل از تغییر Planner
- Python: 847 passed، 10 subtests passed
- `compileall`: موفق
- operation contract registry: `CONTRACT_REGISTRY_MATCH:126`
- JavaScript syntax/test و web asset parity: موفق

### پس از تغییر Planner — GitHub Actions run 9
- Python 3.13: **849 passed، 10 subtests passed**
- `compileall`: موفق
- operation contract registry: **126/126 match**
- JavaScript syntax check: موفق
- JavaScript tests: موفق
- packaged web assets: **4/4 parity، صفر خطا**

این شواهد فقط همان محیط CI و آزمون‌های ثبت‌شده را ثابت می‌کنند؛ جایگزین تست Windows native، host benchmark، stress test توزیع‌شده یا review مستقل نیستند.

## 6. ترتیب بعدی کار

1. **MRE-02:** IR واحد v2 و migration؛ تعریف quantity/entity/relation/unit dimension/source provenance، با عدم ذخیرهٔ raw user text.
2. **MRE-03:** semantic operation contracts؛ type/range/shape/semantic validation به‌صورت قابل‌تولید و قابل‌آزمون.
3. **MRE-04:** استخراج کنترل‌شدهٔ کمیت‌ها و روابط فارسی و آزمون روی دادهٔ مصنوعی و holdout.
4. **MRE-05:** DAG چندعملیاتی با وابستگی‌های واقعی و topological execution plan؛ هنوز preview تا بسته‌شدن validation gates.
5. **MRE-06/07:** solver orchestration و verifier مستقل مبتنی بر IR/constraint/unit.
6. **R1/R3/G3:** consent رسیدمحور، محدودیت منابع سراسری و cloud-host validation پیش از هر provider/deployment.

`D:USR-003` بدون adjudication انسانی تغییر نکرده است. این شاخه به‌صورت Draft PR باقی می‌ماند و به `main` ادغام نشده است.
