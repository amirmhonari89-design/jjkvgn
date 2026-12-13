# مربی تمرین مرحله‌ای — مشخصات فاز F / 0.6.0-alpha

## هدف

افزودن تمرین مصنوعی و پاسخ‌سنجی exact به UI، با حداقل داده و بدون ادعای سامانهٔ tutoring عمومی.

## مهارت‌ها

1. `linear_equation` — معادلهٔ خطی یک مجهولی.
2. `fraction_addition` — جمع دو کسر.
3. `percentage_of` — درصد یک مقدار.
4. `arithmetic_sequence` — جملهٔ nام دنبالهٔ حسابی.
5. `quadratic_roots` — ریشه‌های صحیح متمایز برای معادلهٔ درجهٔ دو تجزیه‌پذیر.

## رفتار

- تولید تمرین با `(skill_id, seed, index)` بازتولیدپذیر است.
- پاسخ اولیه شامل سؤال، فرمت پاسخ و challenge ID است؛ مقدار جواب و solution steps افشا نمی‌شوند.
- UI دکمهٔ hint را به ترتیب index افزایش می‌دهد.
- checker از Fraction exact و parse محدود ریشه‌ها استفاده می‌کند.
- پاسخ غلط راه‌حل را نشان نمی‌دهد؛ پاسخ درست، جواب و مراحل را برمی‌گرداند.
- هیچ user profile، score history، اسم، ایمیل، مدرسه یا پاسخ ذخیره نمی‌شود.

## API

`GET /api/learning/skills`
`POST /api/learning/practice` `{skill_id, seed, count}`
`POST /api/learning/hint` `{challenge_id, hint_index}`
`POST /api/learning/check` `{challenge_id, answer}`

حدود: seed در بازهٔ uint32؛ count حداکثر ۵؛ challenge index صفر تا چهار؛ answer حداکثر ۱۲۰ نویسه؛ request body حداکثر ۳۲ KiB.

## امنیت/حریم خصوصی/محدودیت

- PRNG از نوع XorShift32 است و CSPRNG نیست.
- seed و ID قابل مشاهده‌اند؛ این تمرین‌ها برای آزمون محرمانه مناسب نیستند.
- endpoint hint stateless است؛ ترتیب درخواست‌ها در سرور enforce نشده و فقط UI آن را یکی‌یکی نمایش می‌دهد.
- state فعلی در حافظهٔ صفحه است؛ refresh باعث از بین رفتن session می‌شود.
- پاسخ‌سنجی answer string را به evaluator Python تبدیل نمی‌کند.
- oracle از متن سؤال پاسخ را مستقل استخراج می‌کند؛ generator همچنان بخشی از سیستم تحت آزمون است.
- این feature یادگیری مؤثر، شخصی‌سازی، تشخیص misconception یا curriculum کامل را ثابت نمی‌کند.

## معیار پذیرش نسخه

- پاسخ اولیه فاقد `expected` و solution steps باشد.
- تمام پنج skill بازتولیدپذیر و answer checker exact باشد.
- جواب اشتباه solution ندهد؛ جواب درست solution بدهد.
- ورودی فارسی و malformed IDs کنترل شود.
- UI با `textContent`/safe DOM و بدون storage عمل کند.
- تست API و oracle مستقل متن‌محور اجرا شود.
