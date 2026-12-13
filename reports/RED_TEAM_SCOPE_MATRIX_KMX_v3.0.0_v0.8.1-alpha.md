# ماتریس دامنهٔ Red-Team — خوارزمی‌مکس v3.0.0 / فهم‌یار 0.8.1-alpha

**روش:** بررسی دفاعی و فقط در محیط محلی با دادهٔ مصنوعی. هیچ آزمون به سامانهٔ ثالث، شبکهٔ عمومی، حساب واقعی یا دادهٔ شخصی هدایت نشده است.

## توانایی‌هایی که اکنون واقعاً در محصول هستند

- parser نمادین محدود و allowlist؛ آزمون‌های injection شناخته‌شده در مجموعهٔ regression موجود.
- endpointهای JSON با Pydantic و `extra='forbid'` در مدل‌های سطح API.
- body limit برابر 32 KiB، security headers، عدم بازتاب payloadهای validation در پاسخ خطا، عدم ذخیره‌سازی برنامه‌ای در هسته.
- Planner فقط preview است؛ solver و verifier را اجرا نمی‌کند و ورودی خام را بازنمی‌گرداند.
- UI هم‌مبدأ و CSP محدود؛ API docs/OpenAPI خاموش.

## جدول تهدیدها و وضعیت

| خانوادهٔ تهدید | وضعیت در این build | شواهد/محدودیت |
|---|---|---|
| تزریق عبارت و دسترسی به نام‌های خصوصی Python | `PASS_WITHIN_TEST_SET` | regression parser؛ پوشش تمام رشته‌ها/مسیرهای کتابخانه‌ای ادعا نمی‌شود. |
| فیلد اضافی، فیلد لازمِ مفقود و ورودی نامعتبر Planner | `PASS_WITHIN_AUDIT_SCOPE` | 126 قرارداد و 262 کنترل؛ نوع/محدوده/معنای همهٔ مقادیر هنوز `NOT_RUN`. |
| درخواست بسیار بزرگ و پاسخ‌های خطا | `PARTIAL` | body limit و مدل‌های محدود تست شده‌اند؛ fuzz کامل شبکه/edge انجام نشده. |
| XSS/DOM injection گسترده | `NOT_RUN` | تست نفوذ مستقل مرورگر انجام نشده؛ UI از داده‌های محدود API استفاده می‌کند. |
| SSRF، webhook و import URL | `NOT_APPLICABLE_CURRENT_BUILD` | این قابلیت‌ها در build حاضر وجود ندارند؛ در صورت افزوده‌شدن، threat model لازم است. |
| session/auth، tenancy، IDOR و privilege escalation | `NOT_APPLICABLE_CURRENT_BUILD` | حساب و tenancy وجود ندارد؛ هیچ auth واقعی پیاده‌سازی نشده. |
| agent/tool abuse، handoff و approval spoofing | `NOT_APPLICABLE_CURRENT_BUILD` | عامل اجراکننده، tool registry و handoff خودکار در runtime وجود ندارد. |
| persistence/log exfiltration و multi-user isolation | `PARTIAL / NOT_RUN` | app persistence خاموش؛ logging/retention و جداسازی میزبان Cloud هنوز احراز نشده. |
| dependency/supply-chain | `FAIL / NOT_RUN` | FastAPI/Pydantic محیط build زیر کف امنیتی‌اند؛ database scan، lock و signature انجام نشده‌اند. |
| denial-of-service در Cloud | `NOT_RUN` | هیچ میزبان یا آزمون load عمومی در scope نبوده است. |

## پوشش قرمز ۳۰ موردی پروتکل

۳۰ سناریوی مرجع v3.0 فقط به‌عنوان چک‌لیست تهدید در این سند ثبت‌اند؛ این پروژه ادعا نمی‌کند همهٔ ۳۰ سناریو به‌صورت آزمون اجرایی مستقل پاس شده‌اند. موارد مرتبط با موجودیت‌های غایب در نسخهٔ فعلی `NOT_APPLICABLE_CURRENT_BUILD` هستند، نه `PASS`. موارد Cloud، auth، account، external handoff و agent tool execution تا پیاده‌سازی/استقرار واقعی `NOT_RUN` یا `BLOCKED` می‌مانند.

## قاعدهٔ رفع

هر قابلیت ورودی فایل، OCR، login، history، API key، plugin، webhook، multi-user، external model یا cloud worker پیش از افزودن باید threat model، permission matrix، privacy review، resource bounds، abuse limits، negative tests و kill switch مخصوص خود داشته باشد.
