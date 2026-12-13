# گزارش پیشرفت یکپارچهٔ فهم‌یار — 0.8.2-alpha

**تاریخ ساخت:** 2026-12-10  
**مبنای سورس:** `FAHMYAR_CORE_MVP_v0.8.1-alpha`  
**وضعیت:** `PARTIAL_INTERNAL_ALPHA`  
**هدف این milestone:** تکمیل بخش قابل‌استفادهٔ «گفت‌وگو → IR → تأیید → حل قطعی → verifier → نتیجه» در کنار حفظ میزکار و مربی موجود.

## تغییرات کد در نسخهٔ 0.8.2-alpha

1. Typed Math IR v1 در runtime اضافه شد؛ همراه JSON Schema، ارجاع شناسه‌ها و source span validation.
2. مسیر گفت‌وگوی stateless اضافه شد: parser الگو-محور فارسی، proposal ID، بازبینی داده‌ها و اجرای تأییدشده.
3. APIهای `/api/chat/capabilities`, `/api/chat/propose`, `/api/chat/execute` اضافه شدند.
4. Independent verifier برای حل معادلهٔ تک‌متغیره، تبدیل‌های نمادین، مشتق و انتگرال نامعین اضافه شد.
5. جواب در `Result Envelope` فقط در حالت verifier=`pass` منتشر می‌شود؛ `fail/unknown/not_run` پاسخ را سرکوب می‌کند.
6. UI محاوره‌ای فارسی با حباب پیام، نمایش proposal/IR، تأیید صریح، نتیجهٔ تأییدشده و پاک‌سازی نشست افزوده شد.
7. همهٔ عملیات ریاضی قبلی و مربی پنج‌مهارتی حفظ شده‌اند.

## محدودهٔ فعال گفت‌وگو

- `school.solve_equation`
- `symbolic.simplify`, `symbolic.expand`, `symbolic.factor`, `symbolic.cancel`
- `calculus.derivative`, `calculus.integral` (نامعین)

پارسر زبان طبیعی «مدل زبانی» نیست؛ template-based و محدود است. Provider بیرونی خاموش و هیچ داده‌ای از سیستم خارج نمی‌شود.

## مرزهای ادعا

- این release به assistant-ui/React مهاجرت نکرده؛ UI فعلی vanilla JS و server-rendered static files است.
- OCR، دست‌خط، PDF، صدا، ترجمه، پایگاه‌داده، حساب کاربری، حافظهٔ پایدار و AI provider هنوز پیاده‌سازی نشده‌اند.
- Chat route فقط عملیات دارای verifier مستقل مشخص را می‌پذیرد.
- verifierهای استفاده‌شده همگی بر پایهٔ SymPy هستند؛ این استقلال الگوریتمی/سازمانی کامل نیست و oracle مستقل خارجی محسوب نمی‌شود.
- سایر ۱۱۹+ عملیات همچنان از میزکار ساختاریافتهٔ موجود قابل اجرا هستند، اما این مسیر چت برای آن‌ها verdict مستقل صادر نمی‌کند.
- Cloud runtime هنوز BLOCKED است؛ localhost صرفاً توسعه/آزمون است.
- License پروژه `NOT_SET`؛ G0/G2/G3/G4 بسته نشده‌اند.
- `D:USR-003` و `OPEN-INCONSISTENCY-01` تغییر نکرده و `BLOCKED` می‌مانند.

## شواهد اجرایی پس از ادغام

| بررسی | نتیجه | تفسیر |
|---|---:|---|
| pytest full suite | ۴۸۸/۴۸۸ | `PASS`؛ تمام تست‌های موجود پس از ادغام |
| operation contracts | ۱۲۶/۱۲۶ | `PASS`؛ تطبیق hash منبع و قرارداد |
| planner audit | ۲۶۲/۲۶۲ | `PASS` در دامنهٔ بررسی ساختاری/قراردادی |
| API smoke | ۱۸/۱۸ | `PASS` با TestClient محلی؛ شامل chat propose/execute |
| B/C oracle | ۲٬۰۸۰ | `PASS`؛ mismatch صفر در scope گزارش |
| Phase D oracle | ۱۰٬۰۰۰ | `PASS_WITHIN_AUDITED_SCOPE`؛ mismatch صفر در ۱۰ خانواده از ۱۹ عملیات فاز D |
| Phase E oracle | ۱٬۶۹۰ | `PASS_WITHIN_AUDITED_SCOPE`؛ mismatch صفر در دامنهٔ گزارش |
| Learning oracle | ۵٬۰۰۰ | `PASS_WITHIN_AUDITED_SCOPE`؛ ۱۰٬۰۰۰ fingerprint، mismatch صفر |
| Wheel target smoke | ۸/۸ | `PASS` با نصب `--no-deps` در target جداگانه؛ نه clean-room |
| Python compileall | — | `PASS` |
| JavaScript syntax | — | `PASS` با Node `--check` |
| web/package asset parity | ۳/۳ فایل | `PASS`؛ فایل‌های JS/HTML/CSS byte-identical |

این شواهد، correctness عمومی همهٔ عملیات، مستقل‌بودن کامل verifierها (همگی بر پایهٔ SymPy)، مرورگر end-to-end، اجرای PowerShell ویندوز، محیط clean-room یا deployment ابری را اثبات نمی‌کنند.

## وضعیت محیط و blockerها

- FastAPI مشاهده‌شده: `0.128.2` در برابر حداقل `0.163.2`؛ Pydantic مشاهده‌شده: `2.13.5` در برابر حداقل `2.14.2`. preflight در این محیط `FAIL` است؛ آزمون روی dependency stack واجد شرایط `NOT_RUN` باقی می‌ماند.
- اسکن CVE/OSV، pip-audit، clean-room dependency install، hash-lock کامل و امضای release: `NOT_RUN`.
- اجرای واقعی PowerShell روی Windows، browser E2E، mobile/responsive screen reader audit: `NOT_RUN`.
- Provider بیرونی disabled؛ هیچ داده‌ای ارسال نشده است. OCR/PDF/تصویر/صوت، حافظهٔ پایدار، اکانت، collaboration و Cloud production تکمیل نشده‌اند.

## نسبت پیشرفت کل پروژه

این build یک مسیر قابل‌استفادهٔ انتهابه‌انتها را در بخش گفت‌وگوی ریاضی تکمیل کرده، اما این به معنی تکمیل ۵۰٪ کل پروژه نیست. Master Plan دارای ۲٬۸۲۸ ردیف نیازمندی اتمی است؛ بخش زیادی از نیازمندی‌های Cloud، ورودی چندرسانه‌ای، UI/دسترس‌پذیری، مطالعهٔ آموزشی، ممیزی و حاکمیت هنوز اثبات نشده‌اند. چون ردیف‌ها وزن و معیار تجمیع یکسان/تصویب‌شده ندارند و وضعیت‌های زیادی هنوز تاریخی یا NOT_RUN هستند، درصد کل پروژه به‌صورت عدد قطعی محاسبه نمی‌شود. Delta v2.4 فقط وضعیت مواردی را که در این build شواهد مستقیم دارند، به‌روزرسانی می‌کند.

## Gateها و موارد انسانی

`G0=PARTIAL/UNKNOWN`; `G1=PARTIAL`; `G2=NOT_RUN`; `G3=BLOCKED`; `G4=NOT_RUN`.

مجوز پروژه `NOT_SET`؛ `D:USR-003` و `OPEN-INCONSISTENCY-01` همچنان `BLOCKED` هستند و هیچ adjudication یا تغییر برچسبی انجام نشده است.
