# یادداشت انتشار فهم‌یار 0.8.2-alpha

**وضعیت:** `PARTIAL_INTERNAL_ALPHA` · فقط توسعه/آزمون محلی

## قابلیت‌های افزوده
- دستیار گفت‌وگوی ریاضی با parser فارسی محدود و deterministic.
- Typed Math IR v1 و JSON Schema.
- proposal → review → explicit confirmation → planner → solver → verifier → Result Envelope.
- verifier محدود برای حل معادلهٔ تک‌متغیره، عملیات نمادین منتخب، مشتق و انتگرال نامعین.
- جواب تنها در verifier PASS.
- رابط مکالمه‌ای RTL، نمونه‌های آماده و پاک‌سازی مکالمه.
- provider policy fail-closed و بدون هیچ اتصال بیرونی.

## حفظ سازگاری
- registry ۱۲۶ عملیات موجود، planner preview، مسیر `/api/math/solve`، legacy analyze و پنج skill تمرینی حفظ شده‌اند.
- فایل‌های `web/*` و `fahmyar_core/assets/web/*` باید byte-identical بمانند.
- فایل‌های منبع hash شدهٔ operation contract registry دست‌کاری نشده‌اند.

## محدودیت‌ها
- مدل زبانی، OCR، PDF، صدا، حافظه/حساب، React/assistant-ui و Cloud اجرا نشده‌اند.
- verifierهای این نسخه همگی از SymPy استفاده می‌کنند و oracle مستقل خارجی نیستند.
- Cloud-only runtime و جشنواره تأیید نشده‌اند؛ G3 همچنان BLOCKED است.
- `D:USR-003` و `OPEN-INCONSISTENCY-01` دست‌نخورده و BLOCKED هستند.
