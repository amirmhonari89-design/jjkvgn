# پوشش دامنهٔ ریاضی و برنامه‌ریز — v5.0

## تغییر نسبت به v4.0

نسخهٔ 0.7.0-alpha هیچ operation ریاضی جدیدی اضافه نکرده است. رجیستری همچنان ۱۲۶ عملیات B–F (B=64, C=28, D=19, E=14, F=1) را نگه می‌دارد. پنج skill مربی تمرین هم خارج از شمارش operationها باقی می‌مانند.

افزودهٔ این نسخه یک endpoint **پیش‌نمایش** است: `POST /api/math/plan`.

## محدودهٔ planner

- عملیات باید دقیقاً در registry بسته موجود باشد.
- نام/نوع operandهای JSON به شکل redacted توصیف می‌شوند.
- فیلدهای عبارتی شناخته‌شده با همان parser امن محدود پیش‌بررسی می‌شوند.
- خلاصهٔ AST شامل free symbols، node count، depth و operation typeهاست.
- خانواده و پروفایل توصیفی حل‌گر با rule-based mapping تعیین می‌شود.
- روش verifier پیشنهادی ارائه می‌شود، اما verifier اجرا نمی‌شود.
- `execution_performed=false`, `persistence=disabled`, `input_contract_status=NOT_RUN`, `solver_plan.execution_status=NOT_RUN`, `verification_plan.status=NOT_RUN`.

## آنچه پشتیبانی نشده

- schema معنایی کامل و type checking تمام پارامترهای هر operation؛
- استنتاج خودکار فرض‌ها، units، sign/domain و constraints؛
- الگوریتم بهینه‌سازی/benchmark برای انتخاب حل‌گر؛
- زمان‌بندی solver portfolio یا اجرای موازی چندحل‌گر؛
- اثبات یا تأیید جواب؛
- general math language understanding.

## نتیجه

Planner یک زیرساخت ابتدایی اما اجرایی برای معماری مغز است. نباید با مغز عمومی یا verifier مستقل اشتباه گرفته شود. تمام ۱۲۶ operation هنوز در حدود مستند v4.0 و رجیستری جاری محدودند.
