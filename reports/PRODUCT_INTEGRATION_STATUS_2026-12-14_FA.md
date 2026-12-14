# FAHMYAR — وضعیت یکپارچهٔ مهندسی تا 2026-12-14

**شاخه:** `mre-13-a-e-product-integration`  
**آخرین commit کد و آزمون:** `047ab9b56b825067d08c4d7f63531aaedc7f97fc`  
**main:** بدون تغییر؛ merge و deploy انجام نشده‌اند.

## شواهد نهایی CI
[اجرای CI یکپارچه](https://github.com/amirmhonari89-design/jjkvgn/actions/runs/49233159578)

- Linux: ۱۰۳۵ تست + ۱۸ زیرآزمون موفق.
- Windows-native: ۱۰۳۵ تست + ۱۸ زیرآزمون موفق.
- Web tests: موفق.
- operation evidence: ۱۲۶/۱۲۶ smoke؛ ۱۲۶ PASS؛ ۰ FAIL؛ ۰ UNKNOWN؛ ۰ NOT_RUN.
- required/optional semantic field gaps: صفر.
- static verifier route signals: ۱۰۳.
- unit catalog: ۶۷ واحد، تبدیل مفقود در کاتالوگ: صفر.
- ماتریس boundary/inconsistent هنوز PARTIAL؛ audit status عمداً PARTIAL_NOT_RELEASE_READY است.

## قابلیت‌های پیاده‌شده در این شاخه
- A1: lowerer اجرایی IR v2 برای numeric-only `arithmetic.evaluate` و اتصال محدود به Solve/Chat؛ دیگر عملیات‌ها هنوز مسیر legacy کنترل‌شده دارند.
- B1: اجرای probe نماینده روی ۱۲۶ handler از طریق solver و verifier.
- C1: grammar محدود دو مجهول با مجموع و اختلاف جهت‌دار و ساخت IR v2.
- D1: backend اختیاری PostgreSQL برای nonce/worker lease؛ unit tests از fake DB استفاده می‌کنند.
- E1: Hypothesis property tests برای تبدیل دقیق واحد و fuzz Unicode parser.
- F2: preview صریح DAG با validation topology و redaction.
- G2: executor واقعی حداکثر ۸ گره، فقط arithmetic numeric، با انتقال exact value بعد از solver PASS و verifier PASS.
- H2: verifier برای زیرمجموعهٔ ODEهای مقدار اولیهٔ کامل و منظم؛ حالت‌های خارج دامنه UNKNOWN.
- I2: توضیح فارسی deterministic مبتنی بر trace واقعی؛ بدون ادعای تولید chain-of-thought.
- J2: endpoint محدود فارسی→IR v2→Planner preview برای دو مجهول و دستگاه دو معادله.

## کارهای باز که مانع اعلام تکمیل پروژه‌اند
1. IR v2 lowering هنوز فقط یک عملیات از ۱۲۶ عملیات را به‌طور lossless اجرا می‌کند؛ مهاجرت کامل API/Planner/Solve/Chat هنوز انجام نشده است.
2. قراردادهای عملیاتی هنوز برای هر branch و postcondition مستقل، ماتریس boundary/inconsistent کامل ندارند؛ ۱۰۳ static verifier route signals مساوی ۱۲۶ verifier مستقل اثبات‌شده نیست.
3. parser فارسی هنوز grammar محدود است و holdout blind مستقل/custodian ندارد؛ J2 فقط به یک قالب دستگاه دو معادله وصل است.
4. PostgreSQL backend با fake driver تست شده؛ تست روی PostgreSQL واقعی، چند replica، race/failover و secret manager انجام نشده است. هویت و نشست production سمت سرور نیز نیازمند اتصال به سرویس احراز هویت واقعی است.
5. Cloud-only deploy با هزینهٔ اجباری صفر انتخاب/تأیید نشده؛ OCI ظرفیت Home Region و شرایط حساب، و محدودیت‌های پلن‌های رایگان باید عملی بررسی شوند.
6. G2 عمومی نیست و فقط arithmetic عددی را می‌پذیرد؛ چندنوعی، واحددار، نمادین و cancellation واقعی تکمیل نشده‌اند.
7. I2/J2 هنوز توضیح و تجزیهٔ عمومی برای همهٔ ۱۲۶ عملیات یا مسائل پیچیده نیستند.
8. L2: تست پذیرش end-to-end محصول کامل، نسخهٔ Release Candidate، بسته‌بندی نهایی، مستندات نهایی کاربر و عملیات، مجوزها و release notes هنوز کامل نیست.

## سیاست انتشار
بدون تأیید صریح، providerهای بیرونی غیرفعال می‌مانند، داده به سرویس خارجی ارسال نمی‌شود، هیچ هزینه یا منبع پولی پذیرفته نمی‌شود، و `main` تغییر نمی‌کند.
