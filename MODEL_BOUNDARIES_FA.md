# مرزهای مدل و موتور — 0.6.0-alpha

- جواب‌های ریاضی توسط solverهای deterministic و عملیات ثبت‌شده تولید می‌شوند؛ LLM منبع نتیجه یا verdict نیست.
- ورودی متن فارسی فقط چهار الگوی دقیق و محدود دارد؛ endpoint تنها proposal قابل بازبینی می‌سازد.
- متن ناشناخته به‌جای حدس، abstain می‌شود.
- parser به Python execution دسترسی نمی‌دهد و symbol/function allowlist دارد.
- فازهای B تا E و عملیات F دامنه‌های منتخب و محدودند؛ برخی خروجی‌ها عددی/تقریبی‌اند.
- نمودار از sample محدود تولید می‌شود؛ continuity/differentiability را اثبات نمی‌کند.
- `proof.verify_identity` یک grammar محدود دارد؛ proof certificate عمومی نیست.
- مربی تمرین پنج مهارت synthetic دارد؛ seed و challenge ID قابل مشاهده‌اند؛ این feature آزمون امن، ضدتقلب یا adaptive tutor نیست و outcome آموزشی را ثابت نمی‌کند.
- پاسخ تمرین با Fraction exact بررسی می‌شود؛ پاسخ غلط راه‌حل را فاش نمی‌کند، اما کاربرِ دستکاری‌کننده می‌تواند مستقیماً API hint/index را درخواست کند چون backend stateless است.
- OCR، handwriting، free-form language understanding، theorem proving عمومی، PDE، topology و functional analysis پیاده نیستند.
- hashes و tests شناسایی/شواهد محدودند؛ نه هوش، correctness proof، امضای دیجیتال یا گواهی امنیت.
