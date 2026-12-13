# Gate Evidence Matrix — Fahmyar 0.8.1-alpha

| Gate | وضعیت | شواهد فعلی | مدرک لازم برای بستن |
|---|---|---|---|
| G0 Scope & rules | `PARTIAL/UNKNOWN` | برنامهٔ محصول و محدودیت صفرهزینه/Cloud-only روشن‌اند؛ شیوه‌نامهٔ تخصصی جاری از منبع اولیه احراز نشده. | PDF رسمی محور برنامه‌نویسی/هوش مصنوعی با صادرکننده/تاریخ/نسخه و نگاشت الزامات؛ امکان‌سنجی میزبان zero-mandatory-cost. |
| G1 Core correctness | `PARTIAL` | 462 tests، contract 126، Planner 262، API14، B/C2080، E1690، learning5000، corpus181/181 و R6 70/70. | قرارداد نوع/محدوده/معنا، independent oracle همهٔ operationها، fuzz/resource tests، patched dependency stack، scan و code review. |
| G2 Generalization & education | `NOT_RUN` | fixture separation فقط `PASS_STRUCTURE_ONLY`; blindness/custody قابل‌اثبات نیست. | custodian مستقل، holdout واقعی، protocol پیش‌ثبت‌شده، baseline، consent و مطالعهٔ اثر آموزشی. |
| G3 Cloud/privacy/ops | `BLOCKED` | no persistence در app؛ body cap و headers؛ dependency floor در builder FAIL. | dependency scan/lock/clean-room، provider/region/log retention/TLS/auth/rate-limit/abuse/rollback/deletion و zero-cost proof روی host واقعی. |
| G4 Independent competition readiness | `NOT_RUN` | runbook و مستندات وجود دارد؛ ولی دو reviewer، لایسنس و دفاع عملی کامل نیست. | تصمیم IP/license، دو ممیزی hash-locked مستقل، دمو و دفاع زندهٔ دانش‌آموز و احراز رسمی ضوابط. |

## ملاحظات دقیق

- 10k Phase D در v0.8.1 اجرا نشد؛ گزارش v0.8.0 به علت یکسانی byte-level solver sources فقط carry-forward است.
- Planner فقط field-name contract را ارزیابی می‌کند؛ type/range/semantic validation هنوز کامل نیست.
- API smoke نسخه‌های پایین محیط فعلی را به‌درستی `FAIL` می‌بیند؛ این نتیجهٔ امنیتی به معنی شکست همهٔ routeهای کاربردی نیست.
- هیچ Gate با تعداد تست یا تعداد هش به‌تنهایی بسته نمی‌شود.
