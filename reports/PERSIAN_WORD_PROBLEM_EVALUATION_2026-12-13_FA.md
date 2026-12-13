# ارزیابی محدود فهم مسائل کلامی فارسی — 2026-12-13

## طراحی مجموعه

- مجموعهٔ development شامل **۱۴ مورد مصنوعی** و holdout شامل **۱۰ مورد مصنوعی** است؛ مجموعاً ۲۴ نمونه.
- holdout فقط در ارزیابی خوانده می‌شود و در grammar/parser استفاده نمی‌شود.
- پوشش فعلی شامل جمع، تفاضل جهت‌دار، ضرب، درصد، نسبت، دو موجودیت با کمیت‌های متصل، دو مجهول با دو رابطهٔ صریح (اختلاف جهت‌دار و مجموع)، واحدهای همسان، ناسازگاری واحد، ابهام و متن خارج از grammar است.
- هر candidate باید IR v2 معتبر، بدون متن خام، بدون persistence و بدون اجرای solver برگرداند.
- نسخهٔ parser در این ارزیابی: `fa-word-problem-grammar/0.2.0`.

## سنجه‌ها و دامنهٔ تفسیر

ابزار `tools/audit_persian_word_problem_eval.py` برای هر split این موارد را محاسبه می‌کند:

- exact status/template accuracy؛
- candidate precision و recall بر مبنای تطبیق دقیق template؛
- candidate rate، abstain rate و clarification rate؛
- mismatchها با شناسهٔ case، بدون بازتاب متن نمونه؛
- نقض privacy/non-execution برای candidateها.

این سنجه‌ها **فقط روی همین مجموعهٔ مصنوعی کوچک** معنا دارند. precision/recall محاسبه‌شده تخمین عملکرد روی مسائل واقعی یا توزیع آزاد زبان فارسی نیست. وضعیت clarification و abstain نیز با برچسب‌های همین fixture سنجیده می‌شود.

## محدودیت‌ها و عدم ادعا

- هر دو split synthetic هستند و نمایندهٔ توزیع واقعی مسائل فارسی نیستند.
- holdout از development جدا شده، اما custodian شخص ثالث ندارد؛ ارزیابی کور مستقل انجام نشده است.
- توسعه‌دهنده به هر دو split در مخزن دسترسی دارد؛ بنابراین sealed بودن فایل، معادل محرمانگی/کوربودن سازمانی نیست.
- grammar همچنان محدود و template-based است؛ فهم آزاد فارسی، پوشش همهٔ صورت‌های چندمجهولی یا decomposition عمومی به DAG اثبات نشده است.
- تبدیل واحد در parser فارسی خودکار انجام نمی‌شود؛ در ناسازگاری واحد یا ابهام، parser باید clarification بخواهد.
- candidateها به solver چندعملیاتی متصل نشده‌اند و خروجی parser به‌تنهایی پاسخ حل‌شده محسوب نمی‌شود.

## وضعیت

- development: 14 synthetic cases.
- holdout: 10 synthetic evaluation cases.
- parser metrics: PASS فقط در محدودهٔ fixtureهای ثبت‌شده، مشروط به اجرای CI.
- blind_external_holdout: BLOCKED — به مجموعهٔ مستقل و ارزیاب/نگهدارندهٔ ثالث نیاز دارد.
- multi-operation decomposition and solver integration: NOT_IMPLEMENTED.
