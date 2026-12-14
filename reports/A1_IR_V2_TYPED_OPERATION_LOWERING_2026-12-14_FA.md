# A1 — نخستین مسیر lowering اجرایی از IR v2

**شاخه:** `mre-04-a1-ir-v2-lowering`  
**دامنه:** عملیات‌هایی که همهٔ ورودی typed آن‌ها از IR v2 موجود قابل بازسازی است.

## عملیات‌های فعلی در allowlist

- `arithmetic.evaluate`
- `algebra.polynomial.simplify`
- `symbolic.apart`, `symbolic.cancel`, `symbolic.expand`, `symbolic.factor`, `symbolic.simplify`
- `algebra.polynomial.solve`
- `school.solve_equation`, `school.solve_inequality`
- `school.solve_system`

## تغییر مسیر

- API حل برای عملیات‌های allowlist، ورودی worker را از IR v2 بازسازی می‌کند.
- مسیر اجرای Chat نیز برای همین عملیات‌ها از lowerer استفاده می‌کند.
- adapter IR را دوباره اعتبارسنجی می‌کند، با operation intent و قرارداد required/optional تطبیق می‌دهد و در صورت ابهام یا mismatch fail-closed است.
- عملیات‌های خارج از allowlist فعلاً از مسیر ورودی legacy کنترل‌شده استفاده می‌کنند؛ نباید ادعا شود ۱۲۶ عملیات به IR v2 مهاجرت کرده‌اند.

## محدودیت

این milestone مهاجرت کامل همهٔ ۱۲۶ عملیات نیست. عملیات‌هایی که به bounds، tolerance، substitutions، ماتریس، بردار، flag یا فیلدهای ساختاری نیاز دارند، تا زمانی که همهٔ این داده‌ها با provenance در IR v2 قابل بازسازی نباشند، lower نمی‌شوند.
