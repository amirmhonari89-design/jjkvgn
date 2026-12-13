# گزارش شواهد Gate G1 — Batch 13

**تاریخ:** 2026-12-11  
**نسخهٔ محصول:** 0.9.1-alpha  
**هدف:** اجرای مجدد oracleهای مستقل موجود برای سنجش regression در محدوده‌های مشخص ریاضی.

## نتایج اجراشده

| ممیزی | تعداد case/check | mismatch | وضعیت |
|---|---:|---:|---|
| Phase D hashed independent oracle | 10,000 | 0 | PASS_WITHIN_AUDITED_SCOPE |
| Phase B/C independent oracle | 2,080 | 0 | PASS |
| Math engine vs SymPy development oracle | 9,400 | 0 | PASS |
| **مجموع گزارش‌شده** | **21,480** | **0** | **PASS در دامنهٔ سه ممیزی** |

### جزئیات Phase D

۱۰٬۰۰۰ مورد در ده خانواده: modular power (1,600)، modular inverse (1,200)، divisors (800)، CRT (800)، integer partitions (800)، Wilson interval (1,000)، Dijkstra (1,000)، triangle classification (800)، truth table (1,000)، polynomial identity (1,000). برای هر ورودی و خروجی fingerprint مستقل ثبت شده است.

### جزئیات Phase B/C

۲٬۰۸۰ بررسی مستقل، mismatch صفر. گزارش کامل ابزار در `reports/PHASE_BC_INDEPENDENT_ORACLE_AUDIT_0.5.0-alpha.json` ثبت شده است.

### جزئیات Math Engine

۹٬۴۰۰ بررسی در polynomial evaluation، derivative، arithmetic، linear systems، quadratic inequality membership، complex arithmetic و matrix inverse با SymPy 1.14.0؛ mismatch صفر.

## ممیزی fuzz محدود و تکرارپذیر

ابزار جدید `tools/audit_g1_fuzz_batch13.py` با seed ثابت اجرا شد:

- 10,000 رشتهٔ تصادفی محدود برای parser امن؛ 9,969 رد کنترل‌شده، 31 ورودی پذیرفته‌شده، صفر استثنای پیش‌بینی‌نشده.
- 12,600 payload نامعتبر (100 مورد برای هر یک از 126 عملیات)؛ همه با `invalid_input` پاسخ گرفتند، صفر crash، صفر خروجی با ساختار نامعتبر و صفر بازتاب احتمالی رشته‌های بلند ورودی.
- جمع fuzz: 22,600 case؛ `PASS_WITHIN_BOUNDED_FUZZ_SCOPE`.
- جزئیات و fingerprintها: `reports/G1_BOUNDED_FUZZ_BATCH13.json`.

## زمان اجرای مجموعهٔ regression

اجرای `pytest --durations=20` روی میزبان ممیزی: 765 passed و 10 subtests passed در 6.59 ثانیه. کندترین مورد `test_operation_contract_registry_matches_current_source` با 1.35 ثانیه بود؛ آزمون symbolic integral با 0.48 ثانیه در رتبهٔ بعدی قرار گرفت. این اعداد فقط برای میزبان ممیزی هستند و معیار عملکرد Cloud محسوب نمی‌شوند.

## محدودیت‌ها

- این‌ها داده‌های synthetic و fixed-seed هستند، نه blind holdout با custodian مستقل.
- fuzz جدید malformed-input smoke است؛ ورودی‌های معتبرِ محاسباتیِ پرهزینه، CPU/RAM exhaustion، process isolation و concurrency را نمی‌سنجد.
- Phase D فقط ده خانواده از عملیات Phase D را پوشش می‌دهد؛ نه تمام ۱۹ عملیات آن فاز.
- ممیزی Phase B/C و Math Engine می‌توانند در بعضی خانواده‌های ریاضی هم‌پوشانی داشته باشند؛ مجموع ۲۱٬۴۸۰ به معنی ۲۱٬۴۸۰ ورودی یکتا نیست.
- این نتایج اثبات رسمی، ارزیابی اثر آموزشی، ممیزی شخص ثالث یا صحت همهٔ دامنه‌های ورودی را نشان نمی‌دهند.
- ممیزی Phase E در این نوبت به‌عنوان اجرای جدید ثبت نشده است؛ گزارش‌های تاریخی Phase E جایگزین اجرای جاری محسوب نمی‌شوند.

## نتیجهٔ Gate

G1 از نظر شواهد oracle مستقل و fuzz ورودی نامعتبر تقویت شد، اما همچنان `PARTIAL` است تا ورودی‌های معتبرِ پرهزینه، resource isolation، fuzz دامنه‌محور و holdout کور مستقل انجام شود.
