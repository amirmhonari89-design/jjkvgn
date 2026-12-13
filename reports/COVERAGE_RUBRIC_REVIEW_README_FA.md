# ضمیمهٔ ممیزی rubric_v2_1 — TASK-010 R1

این ضمیمه ممیزی فقط‌خواندنیِ برچسب `expected_evidence_coverage` در Dataset v0.3.3-R1 و Vectors v0.1.6-R1 است.

## نتیجه

- ۱۸۱ رکورد در منبع وجود دارد.
- ۱۱۱ رکورد دارای transition قابل ارزیابی برای atomization هستند.
- هر ۱۳ رکوردی که منبع `compressed` زده، در بازاعمال دستی R1–R5 دست‌کم دو اتم حذف‌شده دارد.
- از ۹۸ رکورد `expanded`، ۹۷ مورد با قواعد atomization سازگارند.
- یک اختلاف باقی است: `D:USR-003`؛ بازاعمال rubric آن را candidate برای `compressed` نشان می‌دهد، در حالی که برچسب فعلی `expanded` است.
- ۷۰ رکورد دیگر فقط در histogram precedence (missing_context / not_assessable / ambiguous / incomplete) شمرده شده‌اند؛ در این ضمیمه بازطبقه‌بندی مستقل R6 انجام نشده است.

**وضعیت: PARTIAL.** این بازاعمال، بررسی دستیِ مدل‌یار است؛ داوری انسانی مستقل یا ممیزی مدل بیرونی نیست. نسبت ۱۱۰/۱۱۱ فقط سازگاری برچسب‌ها روی نمونه‌های assessable است و معیار دقت محصول نیست.

## حفاظت داده

هیچ Dataset/Vector یا annotation اصلاح نشده است. `D:USR-003` همچنان `PENDING_HUMAN_ADJUDICATION` است. این فایل‌ها حاوی دادهٔ خصوصی پروژه‌اند؛ آن‌ها را عمومی یا برای آموزش مدل بیرونی استفاده نکنید.

## بازتولید

```bash
python audit_evidence_coverage.py \
  --dataset /path/to/Dataset_v0.3.3-R1.json \
  --vectors /path/to/Vectors_v0.1.6-R1.json \
  --out COVERAGE_RUBRIC_REVIEW_v1.0.json \
  --csv COVERAGE_RUBRIC_RECORD_LEDGER_v1.0.csv
```

فایل Python فقط ledger و شمارش را بازسازی می‌کند؛ operation-count notes یک rule re-application مدل‌یار هستند، نه parser اثبات‌گر عمومیِ minimum-atom distance.
