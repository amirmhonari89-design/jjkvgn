# چک‌لیست دروازهٔ Cloud — 0.6.0-alpha

**وضعیت: `BLOCKED` — در این build هیچ deployment اجرا نشده است.**

## شواهد لازم برای PASS در G3

- [ ] مسیر runtime واقعاً Cloud-only است؛ هیچ fallback محلی وجود ندارد.
- [ ] هزینهٔ اجباری صفر با استفادهٔ واقعی/سقف مصرف اثبات شده؛ نیاز به کارت یا پرداخت رد است.
- [ ] provider و data region/data residency/subprocessors مستند و تأیید شده‌اند.
- [ ] retention، log access، backups، deletion و provider telemetry با آزمایش/سند رسمی تأیید شده‌اند.
- [ ] TLS/HSTS edge، secrets management، auth/session و CSRF/CORS posture ممیزی شده‌اند.
- [ ] body limits، rate limit، quotas، timeouts، concurrency، CPU/memory، process isolation و circuit breaker آزموده شده‌اند.
- [ ] abuse monitoring، incident response، kill switch و rollback تمرین شده‌اند.
- [ ] egress محدود؛ no outbound LLM/model call بدون approval دقیق.
- [ ] SBOM از artifact دقیق، vulnerability scan، hash-locked lockfile، signature/provenance و license/IP review کامل است.
- [ ] client-to-server privacy، load، failure-mode و recovery از hash ثابت آزموده شده‌اند.

## تحقیق مقدماتی میزبان

مستندات رسمی Cloudflare Workers که در ۹ دسامبر ۲۰۲۶ بازبینی شد، برای پلن Free اعداد ۱۰۰٬۰۰۰ درخواست در روز، ۱۰ ms CPU برای هر HTTP request، ۱۲۸ MB memory و سقف ۶۴ MiB برای Worker bundle را نشان می‌دهد. این فقط یک نقطهٔ مقایسه است؛ با محدودیت ۱۰ ms نمی‌توان سازگاری runtime Python/SymPy را فرض کرد. تا benchmark واقعی و اثبات پشتیبانی runtime و هزینه صفر، Cloudflare Workers انتخاب‌شده محسوب نمی‌شود.

منبع: https://developers.cloudflare.com/workers/platform/limits/ (آخرین به‌روزرسانی درج‌شده در صفحه: 25 Nov 2026).

هر چک‌نخورده، G3 را `BLOCKED` نگه می‌دارد. localhost یا فایل Docker به‌تنهایی شاهد Cloud نیست.

## افزودهٔ ارزیابی میزبانی 2026-12-11

- Cloudflare Workers Free برای backend کامل رد شد: سقف 10ms CPU و 128MB حافظه برای موتور SymPy/verification مناسب نیست.
- Hugging Face Gradio/Docker Spaces برای حساب شخصی به PRO نیاز دارد؛ با قید عدم اشتراک پولی رد شد.
- Render Free فقط نامزد preview کم‌ترافیک است: 0.1 CPU، 512MB RAM، sleep پس از 15 دقیقه و cold start حدود یک دقیقه؛ benchmark میزبان و کنترل امنیتی انجام نشده است.
- تا بسته‌شدن مجوز/IP، auth/access control، rate limit، privacy، secrets، vulnerability scan و benchmark واقعی، G3 همچنان BLOCKED است.
- جزئیات و منابع رسمی: `CLOUD_HOSTING_FEASIBILITY_2026-12-11_FA.md`.


## Batch 16 — Preview access gate

- Basic Auth اختیاری اضافه شد؛ `FAHMYAR_REQUIRE_ACCESS_AUTH=1` و هر دو credential باید در secret env میزبان تنظیم شوند.
- health probe `/api/health` عمومی است؛ سایر مسیرها محافظت می‌شوند.
- احراز هویت پیش از buffer کردن body انجام می‌شود.
- Basic Auth فقط پشت HTTPS استفاده شود؛ rate limiting/WAF/MFA و host-level validation هنوز لازم‌اند.
- Runbook: `DEPLOYMENT_ACCESS_CONTROL_FA.md`.
