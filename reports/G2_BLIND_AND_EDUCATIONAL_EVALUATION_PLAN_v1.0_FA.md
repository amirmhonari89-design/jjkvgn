# طرح آزمون تعمیم و ارزیابی آموزشی — نسخهٔ 1.0

`G2_GENERALIZATION_AND_EDUCATION = NOT_RUN`

## اهداف جداگانه

1. **Generalization:** سنجش روی خانواده‌های قالبی که در development و regression دیده نشده‌اند.
2. **Educational validity:** بررسی اینکه توضیح‌ها به فهم و انتقال مهارت کمک می‌کنند، بدون آنکه پاسخ آماده را جایگزین تفکر دانش‌آموز کنند.
3. **Human reliability:** سنجش توافق دو برچسب‌گذار مستقل، سپس adjudication اختلاف‌ها.

## طرح blind

- split بر پایهٔ `template_family_id` است، نه تقسیم تصادفی ردیف‌ها.
- blind set توسط سرپرست داده جدا نگه داشته می‌شود؛ prompt/code builder به محتوای آن دسترسی ندارد.
- تمام templateهای نزدیک/تکراری پیش از freeze با fingerprint و بررسی معنایی شناسایی می‌شوند.
- نسخهٔ parser، schema، test protocol، gold labelها و hashها پیش از بازکردن blind set قفل می‌شوند.
- پس از دیدن blind labels، هر اصلاح الگوریتم به نسخهٔ جدید و blind set جدید نیاز دارد.
- نمونه‌های USER-001..003 بدون مجوز/رضایت معتبر وارد مطالعهٔ تازه نمی‌شوند.

## برچسب‌گذاری انسانی

- دو ارزیاب مستقل برای هر sample؛ هر دو از خروجی مدل و برچسب هم بی‌خبر باشند.
- rubric و مثال‌های مرزی قبل از برچسب‌گذاری قفل شوند.
- disagreement روی status، first_error_step، answer_check، abstention و evidence coverage جداگانه گزارش شود.
- adjudicator سوم یا جلسهٔ داوری، فقط با ثبت دلیل، اختلاف را حل کند.
- هیچ مدل یا سازنده‌ای مجاز نیست خودش برچسب user-submitted را adjudicate کند.

## معیارها

- status macro-F1 و per-class precision/recall;
- exact match برای `first_error_step`، `answer_check` و `process_assessment`;
- abstention rate به تفکیک علت، همراه false-positive و false-negative;
- coverage و selective risk در آستانه‌های abstention;
- subgroupها بر اساس حالت ورودی، نوع ارقام، نوع نماد، قالب و طول؛ بدون استفاده از ویژگی هویتی غیرضروری;
- confidence interval مناسب (مثلاً Wilson برای نسبت‌ها) و raw numerator/denominator;
- latency و خطای API جدا از کیفیت تشخیص ریاضی.

## ارزیابی آموزشی

- طرح مطالعه، consent، مجوز مدرسه/سرپرست، data minimization و نگهداری محدود پیش از جذب شرکت‌کننده تأیید شود.
- آزمون pre/post و مسئلهٔ انتقالیِ جدید؛ گروه مقایسه یا طرح مناسب دیگر با مشاور آموزشی تعیین شود.
- سنجش توانایی توضیح یک گام، کشف خطای عمدی، و حل مسئلهٔ انتقالی؛ نه فقط رضایت یا سرعت.
- معلم/ارزیاب انسانی مسئول تفسیر نتیجه است؛ موتور جایگزین قضاوت آموزشی نیست.

## وضعیت

هیچ نمونهٔ blind یا مطالعهٔ انسانی در این نسخه ایجاد/اجرا نشده است. حجم نمونه و توان آماری باید پیش از آزمون توسط طراح مطالعه تعیین شود؛ این سند به‌عمد عدد نمونهٔ ساختگی پیشنهاد نمی‌کند.
