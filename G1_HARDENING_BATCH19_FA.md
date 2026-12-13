# گزارش سخت‌سازی صحت و پایداری G1 — Batch 19

**نسخه:** `0.9.7-alpha`  
**تاریخ:** ۱۱ دسامبر ۲۰۲۶  
**محیط اجرا:** محیط ممیزی POSIX/Linux؛ نه لپ‌تاپ کاربر  
**وضعیت:** پیاده‌سازی‌های اصلی و آزمون‌های داخلی موفق؛ Gate رسمی G1 هنوز `PARTIAL`

## ۱. شش مورد unknown قبلی

| عملیات | گسترش دامنهٔ verifier | نتیجهٔ fixture |
|---|---|---|
| `algebra.polynomial.solve` | ریشه‌های گنگ و مختلط برای چندجمله‌ای درجهٔ ۱ و ۲ با ضرایب گویا؛ کنترل مجموعهٔ ریشه، discriminant، polynomial reconstruction و مقدارهای تقریبی | PASS |
| `calculus.derivative` | توابع متعالی مجاز مانند `exp`, `sin`, `cos`, `sinh`, `cosh`, `erf`؛ مرتبه تا ۸؛ مقایسهٔ residual مشتق | PASS |
| `calculus.integral` | پادمشتق‌های دارای `erf` در صورت تکمیل ارزیابی؛ انتگرال معین چندجمله‌ای با کران‌های ثابت | PASS در دامنهٔ تعریف‌شده |
| `school.solve_equation` | برخی مجموعه‌های نامتناهی پشتیبانی‌شده با کلاس و نمایش canonical؛ خارج از آن unknown | PASS برای fixture `sin(x)=0` |
| `symbolic.cancel` | برابری توابع کسری روی دامنهٔ اصلی همراه با کنترل قیود حذف‌نشدنی مخرج | PASS |
| `symbolic.simplify` | همان کنترل دامنه و residual دقیق توابع کسری | PASS |

**حدود:** درجهٔ چندجمله‌ای verifier این مسیر ۱ یا ۲ و ضرایب گویاست؛ مشتق/انتگرال تنها allowlist و شرایط تعریف‌شده را تأیید می‌کنند؛ تمام حالت‌های مجموعهٔ جواب نمادین پوشش داده نشده‌اند؛ هر مورد خارج از دامنه همچنان `unknown` است.

## ۲. اصلاح حفظ دامنه

SymPy ممکن است عبارت‌هایی مثل `x/x` را زودهنگام به `1` ساده کند. parser اکنون مخرج‌ها را پیش از ساده‌سازی ثبت می‌کند. خروجی همراه `domain_constraints` و `equivalence_scope=on_original_domain` است. verifier هم مقدار نهایی و هم قیود دامنه را بررسی می‌کند؛ حذف قید `x != 0` در پاسخ دست‌کاری‌شده fail می‌شود.

## ۳. Process isolation

| کنترل | مقدار |
|---|---:|
| CPU budget هر worker | ۸ ثانیه |
| Memory / address-space cap هر worker | ۷۶۸ MiB |
| Wall-clock timeout | ۱۲ ثانیه |
| worker پذیرفته‌شده در هر process برنامه | ۲ |
| سیاست اضافه‌بار | رد درخواست، بدون صف نامحدود |
| سقف ورودی worker | ۳۲ KiB |
| سقف خروجی worker | ۱ MiB |

- POSIX از `RLIMIT_CPU`, `RLIMIT_AS`, `RLIMIT_CORE` و `RLIMIT_NOFILE` استفاده می‌کند.
- Windows از Job Object برای process CPU-time، process/job memory و kill-on-job-close استفاده می‌کند؛ کد اضافه شده اما native runtime test روی Windows در این محیط `NOT_RUN` است.
- worker حل‌گر و verifier را با هم اجرا می‌کند؛ timeout، worker crash یا busy هیچ پاسخ قطعی منتشر نمی‌کند.
- سقف دو worker در هر process است؛ با چند process یا چند instance، ظرفیت کل باید در میزبان/edge کنترل شود.

## ۴. آزمون‌ها و benchmark

- full pytest: **۸۰۵ passed، ۱۰ subtests passed**.
- verifier routes: **۱۲۶/۱۲۶**، بدون operation بدون route.
- catalog benchmark: یک fixture برای هر ۱۲۶ عملیات؛ **۱۲۶ pass، صفر unknown، صفر fail**.
- compileall: PASS.
- UI asset parity: **۴/۴**.
- synthetic resource benchmark: ۶ workload؛ solver=solved و verifier=pass برای هر ۶؛ بیشینهٔ worker RSS برابر **۱۳۶٬۳۴۷٬۶۴۸ bytes** (حدود ۱۳۰ MiB)؛ دو worker در benchmark concurrency واقعاً overlap داشتند.
- تست هم‌زمانی سه درخواست با دو slot نشان می‌دهد ظرفیت محدود است و درخواست اضافه busy می‌شود.
- OS primitive probe در child process مجزا: RLIMIT_AS با سقف آزمایشی ۳۲ MiB بالاتر از VMS پایه، تخصیص ۲۵۶ MiB را با MemoryError مسدود کرد؛ RLIMIT_CPU با بودجهٔ آزمایشی ۱s/2s فرایند را با `SIGXCPU` متوقف کرد؛ سقف production تغییر نکرد.
- تست‌های tamper، ورودی بزرگ، token overflow، سقف متغیرها، طول عبارت، مشتق order 8 و انتگرال معین اضافه شدند.

فایل دادهٔ خام benchmark: `reports/g1_resource_benchmark_batch19.json`  
فایل دادهٔ خام OS probe: `reports/g1_os_resource_limits_batch19.json`  

## ۵. محدودیت‌ها و گام لازم برای بستن Gate

این شواهد اجرای داخلی روی میزبان POSIX/Linux هستند. شش fixture تکمیلی و یک fixture برای هر عملیات، اثبات صحت برای همهٔ ورودی‌ها نیست. مصرف ۱۳۰ MiB مشاهده‌شده، worst-case را مشخص نمی‌کند. آزمون عملی Windows Job Object، بار سنگین معتبر و نامتناهی روی میزبان مقصد، و آزمون cross-process/global concurrency انجام نشده است. همچنین هر worker می‌تواند تا ۷۶۸ MiB بودجه داشته باشد؛ دو worker تا ۱٫۵ GiB علاوه بر فرایند API و سیستم‌عامل نیاز دارند.

**نتیجه:** پنج محور G1 در پیاده‌سازی داخلی پوشش داده شدند؛ در محیط ممیزی فعلی تست‌ها و benchmarkها پاس شدند. برای بستن رسمی Gate G1 هنوز native Windows validation، host load/resource test و ارزیابی مستقل worst-case لازم است؛ بنابراین برچسب رسمی `PARTIAL` حفظ می‌شود.
