# مرز اجرای Math IR v2 و سیاست سازگاری v1

تاریخ: ۱۳ دسامبر ۲۰۲۶

## آنچه اکنون در مسیر واقعی فعال است

1. `/api/math/plan` ساختار ورودی را از پل `ir_bridge_v2` عبور می‌دهد و خلاصهٔ redacted از IR v2 برمی‌گرداند.
2. `/api/math/solve` همان ساختار را پیش از اجرا اعتبارسنجی می‌کند، fingerprint استاندارد SHA-256 از IR موقت می‌سازد و آن را همراه درخواست به worker محدودشده می‌فرستد.
3. worker در محیط جداگانه، IR v2 را دوباره از همان `operation/data` می‌سازد، schema و ارجاع‌ها را اعتبارسنجی می‌کند و fingerprint را با مقایسهٔ constant-time بررسی می‌کند. در صورت عدم تطابق، پیش از dispatch حل‌گر fail-closed می‌شود.
4. مسیر chat نیز proposal v1 را برای سازگاری حفظ می‌کند، اما preview و اجرای تأییدشدهٔ آن از همین دروازهٔ IR v2 عبور می‌کنند.
5. fingerprint فقط اثرانگشت canonical ساختار IR است؛ خود IR یا متن مسئله در گزارش worker ذخیره یا چاپ نمی‌شود.

## محدودیت صریح

این تغییر، اتصال اجرایی و کنترل یکپارچگی IR v2 را تا مرز worker برقرار می‌کند؛ اما **به معنی بازنویسی ۱۲۶ kernel برای مصرف مستقیم objectهای IR v2 نیست**. پس از عبور از دروازه، handlerهای نسخه‌دار فعلی هنوز آرگومان‌های ساختاریافتهٔ سازگار (`operation/data`) را مصرف می‌کنند. این مرز در attestation با `solver_adapter=legacy_structured_arguments` آشکار است.

برای تکمیل واقعی A1 باید compiler/adapter معنایی از IR v2 به درخواست typed هر عملیات ساخته و هر handler و verifier به‌تدریج به مصرف همان قرارداد منتقل شود. تا آن زمان وضعیت A1 کامل اعلام نمی‌شود.

## سیاست backward compatibility و مهاجرت

- قرارداد v1 در مسیر مکالمه تا پایان مهاجرت به‌صورت compatibility envelope باقی می‌ماند؛ v1 منبع حقیقت برای قابلیت‌های جدید نیست.
- adapter مهاجرت v1→v2 تنها در صورت اعتبار ساختاری و نگاشت معنایی شناخته‌شده اجازهٔ تبدیل دارد. واحد ناشناخته به ambiguity/clarification تبدیل می‌شود؛ حدس واحد ممنوع است.
- هر IR با `raw_text_present=true` رد می‌شود. هیچ مسیر migration مجاز به انتقال متن خام prompt به گزارش، لاگ یا persistent store نیست.
- حذف v1 فقط پس از تحقق هم‌زمان این gateها مجاز است: همهٔ APIها و chat به v2 مهاجرت کنند؛ همهٔ handlerها و verifierها ورودی typed v2 را مصرف کنند؛ تست برابری رفتار dual-stack و migration fixtureها سبز شوند؛ deprecation در نسخهٔ مستقل و changelog اعلام شود.
- تا پیش از آن، v1 فقط برای compatibility محدود است و نباید با IR v2 یا اثبات معنایی کامل اشتباه گرفته شود.

## Source Span و حریم خصوصی

SourceSpan فقط شناسهٔ source و offsetهای محدود را نگه می‌دارد. متن اصلی منبع در IR ذخیره نمی‌شود؛ expressionهای canonical در حافظهٔ موقت برای validation موجودند، اما خلاصهٔ API آن‌ها را redacted می‌کند. fingerprint تنها به worker منتقل می‌شود. ذخیره‌سازی مسئله و provider خارجی در این مسیر فعال نیست.

## وضعیت

- planner/api v2 validation: ACTIVE
- worker-side v2 rebuild + fingerprint binding: ACTIVE
- direct v2 kernel consumption: NOT_COMPLETE
- v1 compatibility/deprecation policy: DOCUMENTED
- A1 final gate: PARTIAL — تکمیل direct typed solver adapter برای تمام عملیات و تست‌های end-to-end باقیمانده است.
