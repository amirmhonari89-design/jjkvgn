# ممیزی پوشش شواهد — نسخهٔ 1.1 (فقط‌خواندنی)

این ضمیمه هیچ Dataset/Vector یا برچسب منبعی را تغییر نمی‌دهد. نسخهٔ 1.1 دو دامنهٔ جدا را گزارش می‌کند:

## R6 — طبقه‌بندی ساختاری precedence

- ۷۰ رکورد غیر-atomization با parser مستقل `Fraction`، بازپخش first-barrier و metadata نقش خط، دوباره طبقه‌بندی ساختاری شدند.
- نتیجه: **۷۰/۷۰ تطبیق با دستهٔ R6 منبع، صفر اختلاف**.
- شمار دسته‌ها: missing_context=2، not_assessable=25، ambiguous=37، incomplete=6.
- نمونهٔ مهم `TASK008-M05` به‌درستی به‌دلیل ناسازگاری ساختاری نقش خط `not_assessable` باقی می‌ماند؛ صورت اصلی قابل‌تحلیل است.

این PASS فقط برای طبقه‌بندی ساختاری R6 است؛ نه بازحساب تعداد اتم‌های R1–R5 و نه داوری انسانی مستقل.

## R1–R5 — atomization

- ۱۱۱ transition قابل‌سنجش: ۱۳/۱۳ compressed و ۹۷/۹۸ expanded در بازاعمال مدل‌یار دستی سازگارند.
- یک اختلاف باقی است: `D:USR-003`؛ candidate بازاعمال rubric با برچسب منبع متفاوت است.
- این رکورد عمداً تغییر نکرده و `PENDING_HUMAN_ADJUDICATION` باقی مانده است.

## وضعیت نهایی

`R6_STRUCTURAL = PASS`; `R1_R5_ATOMIZATION = PARTIAL`; `FULL_COVERAGE_REVIEW = PARTIAL`. هیچ‌کدام شواهد دقت محصول، تعمیم یا اثر آموزشی نیستند.

## بازتولید

```bash
python tools/audit_coverage_r6_structure.py \
  --dataset tests/fixtures/task010/Dataset_v0.3.3-R1.json \
  --vectors tests/fixtures/task010/Vectors_v0.1.6-R1.json \
  --out reports/COVERAGE_R6_STRUCTURAL_CONSISTENCY_v1.0.json
python tools/audit_evidence_coverage.py \
  --dataset tests/fixtures/task010/Dataset_v0.3.3-R1.json \
  --vectors tests/fixtures/task010/Vectors_v0.1.6-R1.json \
  --out /tmp/COVERAGE_RUBRIC_REVIEW_v1.0.json \
  --csv /tmp/COVERAGE_RUBRIC_RECORD_LEDGER_v1.0.csv
```

خروجی v1.0 حفظ شده است؛ گزارش ترکیبی v1.1 و ledger آن در `COVERAGE_RUBRIC_REVIEW_v1.1.json` و `COVERAGE_RUBRIC_RECORD_LEDGER_v1.1.csv` قرار دارند. داده‌های `USR-*` خصوصی‌اند؛ این بسته برای ممیزی داخلی است و نباید بدون مجوز منتشر شود.
