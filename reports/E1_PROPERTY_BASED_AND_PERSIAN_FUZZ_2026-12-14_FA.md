# E1 — property-based testing و fuzz دامنه‌محور

**شاخه:** `mre-07-e1-property-fuzz`

این افزودهٔ آزمون‌ها از Hypothesis برای دو سطح استفاده می‌کند:

1. آزمون round-trip تبدیل واحدها با Fractionهای تصادفی و جفت‌واحدهای دارای تبدیل دقیق، شامل تبدیل‌های affine دما.
2. fuzz ورودی‌های Unicode برای parser فارسی، با کنترل اینکه هیچ ورودی‌ای باعث اجرای solver، persistence یا بازتاب متن خام در IR نشود.

این تست‌ها کیفیت تبدیل دقیق و رفتار fail-closed parser را در دامنهٔ مصنوعی بهبود می‌دهند؛ آن‌ها جایگزین load test چند replica، external blind evaluation یا fuzz کل ۱۲۶ handler نیستند.
