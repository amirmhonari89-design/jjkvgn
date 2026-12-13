# گزارش Batch 15 — Benchmark کاتالوگ و سازگاری verifier

**نسخه:** 0.9.3-alpha  
**تاریخ:** 2026-12-11

## Benchmark کاتالوگ

ابزار `tools/benchmark_catalog_samples_batch15.py` از fixtureهای تست موجود، برای هر عملیات یک ورودی حل‌شده انتخاب کرد و زمان solver و verifier را جداگانه اندازه گرفت.

| شاخص | نتیجه |
|---|---:|
| عملیات ثبت‌شده | 126 |
| عملیات دارای fixture حل‌شده | 126 |
| verifier pass | 120 |
| verifier unknown | 6 |
| verifier fail | 0 |
| median end-to-end | 0.232 ms |
| p95 end-to-end | 18.087 ms |
| max end-to-end | 83.389 ms |
| process max RSS در میزبان ممیزی | 138,864 KiB |

شش مورد `unknown` عبارت‌اند از: `algebra.polynomial.solve`، `calculus.derivative`، `calculus.integral`، `school.solve_equation`، `symbolic.cancel` و `symbolic.simplify`. این‌ها به معنی پاسخ تأییدشده نیستند؛ سیاست fail-closed حفظ می‌شود.

## نقص کشف‌شده و اصلاح‌شده

در `arithmetic.sqrt`، verifier برای ریشهٔ دوم گنگ `?(2)` را انتظار داشت، اما solver مقدار دقیق را `√(2)` تولید می‌کرد. verifier به‌اشتباه خروجی صحیح را fail می‌کرد. قالب verifier با قرارداد solver همسان شد و تست regression و tamper اضافه شد.

## محدودیت‌ها

- فقط یک fixture پذیرفته‌شده از تست‌های موجود برای هر عملیات استفاده شده است؛ worst-case نیست.
- زمان‌ها و RSS مربوط به محیط ممیزی هستند و به Render، Cloudflare یا هر میزبان دیگری تعمیم داده نمی‌شوند.
- این benchmark concurrency، cold start، memory peak در عملیات adversarial، process isolation و شبکه را نمی‌سنجد.
- شش عملیات `unknown` همچنان بدون verifier مستقل کافی باقی می‌مانند؛ نتیجهٔ قطعی آن‌ها نباید منتشر شود.
