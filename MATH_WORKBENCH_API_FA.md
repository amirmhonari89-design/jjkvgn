# راهنمای API میزکار ریاضی — 0.7.0-alpha

## مسیر استفاده

1. `GET /api/math/capabilities` را بخوان تا scope و phase counts را ببینی.
2. از `GET /api/math/operations` شناسهٔ دقیق را انتخاب کن.
3. داده را مطابق schema همان operation بساز.
4. در صورت نیاز `POST /api/math/plan` را برای پیش‌نمایش استفاده کن؛ این مرحله محاسبه یا verification نیست و `NOT_RUN` می‌ماند.
5. فقط پس از بررسی ورودی، `POST /api/math/solve` را جداگانه اجرا کن.
6. `status`, `result`, `limitations`, `method`, tolerance و residual را جداگانه بررسی کن.

## فازهای رجیستری

- **B=64:** حساب دقیق، جبر، چندجمله‌ای، نظریهٔ اعداد پایه، دنباله/ترکیبیات، هندسه و آمار پایه، ماتریس/بردار، مختلط، منطق، توابع و گراف محدود.
- **C=28:** حسابان یک‌متغیره و چندمتغیره منتخب، ODE خطی محدود، جبر خطی، آمار/توزیع و بهینه‌سازی.
- **D=19:** روش عددی، نظریهٔ اعداد پیمانه‌ای، افراز، منطق، گراف و هندسه/آمار منتخب.
- **E=14:** CRT تعمیم‌یافته، φ، μ، آزمون اول‌بودن قطعی در دامنهٔ ۶۴ بیت، topological sort، SCC، max-flow، polygon area/point-in-polygon، adaptive Simpson، numerical linear solve و Student-t procedures.
- **F=1:** `visualization.sample_function_2d`؛ نمودار از نمونه‌های محدود به دست می‌آید.

## نمونه‌های API

### CRT تعمیم‌یافته

```json
{"operation":"number_theory.chinese_remainder_general","data":{"remainders":[2,6],"moduli":[4,8]}}
```

### فی اویلر و موئبیوس

```json
{"operation":"number_theory.euler_totient","data":{"n":36}}
{"operation":"number_theory.mobius","data":{"n":30}}
```

### جریان بیشینه

```json
{"operation":"graph.maximum_flow","data":{"nodes":["s","a","t"],"edges":[["s","a",5],["a","t",3]],"source":"s","sink":"t"}}
```

### انتگرال عددی تطبیقی

```json
{"operation":"numerical.adaptive_simpson_integral","data":{"expression":"sin(x)","variable":"x","lower":"0","upper":"pi","tolerance":"1e-8","max_depth":18}}
```

### رسم تابع

```json
{"operation":"visualization.sample_function_2d","data":{"expression":"sin(x)","variable":"x","lower":"-pi","upper":"pi","samples":120}}
```

### پیشنهاد متن فارسی

```json
{"text":"مشتق x^2 را نسبت به x بگیر"}
```

`POST /api/math/interpret-fa` تنها `proposal_ready` و `requires_confirmation=true` برمی‌گرداند. پیشنهاد باید در UI بازبینی شود؛ حل به درخواست جداگانه نیاز دارد.

## قرارداد خروجی

پاسخ موفق یک operation ثبت‌شده، `status=solved` و فیلد `result` می‌دهد، اما «solved» یعنی قرارداد همان operation اجرا شده، نه اینکه تعبیر کاربر یا کل حوزهٔ ریاضی پوشش داده شده است. عملیات تقریبی باید error/tolerance/residual/note داشته باشد. عدم همگرایی، ورودی خارج از دامنه یا تصمیم‌ناپذیری نباید به جواب موفق تبدیل شود.

## حدود و syntax

- parser نمادین allowlist است؛ متن Python و attribute access و اجرای کد پشتیبانی نمی‌شود.
- Phase E graph روی شناسه‌های محدود و ظرفیت صحیح نامنفی عمل می‌کند؛ geometry فقط polygon ساده؛ Miller–Rabin فقط زیر ۲^۶۴.
- t-procedures به مفروضات داده و نمونه وابسته‌اند.
- Persian parser فقط چهار pattern دقیق را می‌پذیرد.
- LaTeX preview کامل، OCR، دست‌خط، free-form language, PDE و proof assistant عمومی در scope نیستند.
- جزییات و hashها: `MATH_DOMAIN_COVERAGE_v4.0_FA.md`, `MATH_OPERATION_CATALOG_v4.0_FA.csv` و `reports/MATH_OPERATIONS_REGISTRY_v4.0.json`.


## مربی تمرین (extension محصول 0.6)

برای تمرین‌های مصنوعی از مسیرهای `/api/learning/skills`, `/practice`, `/hint` و `/check` استفاده کن. این بخش خارج از رجیستری ۱۲۶ عملیات است؛ seed قابل مشاهده و بازتولیدپذیر است و به هیچ وجه آزمون امن محسوب نمی‌شود. راهنمای قرارداد دقیق در `API_CONTRACT_FA.md` و `PHASE_F_LEARNING_MODE_FA.md` آمده است.
