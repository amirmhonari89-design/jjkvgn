# FAHMYAR Multimodal Cognitive Core 1.0-alpha1

این بسته یک وصلهٔ افزایشی برای سورس فعلی FAHMYAR 0.9.0-alpha / Cognitive Core 0.9.1 است. رابط اصلی را بازطراحی نمی‌کند.

## آنچه اضافه می‌کند

- ورودی تصویر JPEG / PNG / GIF / WebP از طریق endpoint مکالمه؛ بررسی Base64، امضای واقعی فایل، MIME، سقف هر تصویر ۳ MiB، حداکثر ۳ تصویر و سقف مجموع ۶ MiB.
- پیوست متنی با پسوندهای محدود مانند TXT، MD، CSV، JSON و کدهای متنی؛ هر فایل تا ۶۴ KiB و مجموع تا ۱۶۰ هزار نویسه.
- پیوست‌ها فقط برای همان نوبت ارسال می‌شوند و Base64/متن خام فایل وارد حافظهٔ نشست نمی‌شود؛ در تاریخچه فقط یادداشت وجود پیوست باقی می‌ماند. reasoning_content مدل فقط به‌صورت محدود و موقت در زمینهٔ نشست RAM نگهداری می‌شود تا چرخهٔ ابزار DeepSeek قابل ادامه باشد؛ در پاسخ قابل‌مشاهدهٔ کاربر نمایش داده نمی‌شود و روی دیسک نوشته نمی‌شود.
- سقف بدنهٔ درخواست فقط برای مسیرهای Cognitive Turn به ۱۲ MiB افزایش می‌یابد؛ سقف سایر APIها همان ۳۲ KiB می‌ماند.
- پشتیبانی Thinking و reasoning_effort برای مدل‌های DeepSeek؛ reasoning_content در زمینهٔ موقت نشست RAM نگهداری می‌شود، اما در رابط کاربر نمایش داده نمی‌شود و ذخیره‌سازی دائمی ندارد.
- تأیید جداگانهٔ کاربر برای هر نوبت قبل از ارسال متن/فایل به ارائه‌دهندهٔ بیرونی.
- وضعیت provider gateway و Cognitive API از یک تنظیم ProviderConfig مشترک خوانده می‌شود.
- فایل‌های HTML/CSS/JS زیرپوشهٔ Cognitive در `pyproject.toml` برای بسته‌بندی Wheel ثبت می‌شوند.
- رابط مکالمه کنترل انتخاب تصویر/فایل متنی، Paste تصویر، Drag & Drop و پیش‌نمایش نام پیوست‌ها می‌گیرد.

## عمداً پشتیبانی نشده در این نسخه

- PDF مستقیم: API سازگار OpenAI در مسیر Chat Completions به‌تنهایی تضمین پشتیبانی PDF نمی‌دهد؛ سرویس Files API یا استخراج‌گر امن PDF لازم است.
- صوت و ویدئو: نیازمند مسیرهای جداگانهٔ دریافت/تبدیل و سرویس‌های سازگار هستند؛ دکمهٔ نمایشی اضافه نشده است.
- حافظهٔ دائمی: همچنان خاموش است.
- این بسته هیچ API Key یا حساب کاربری نمی‌سازد و هیچ Provider را فعال نمی‌کند.

## تنظیمات یک ارائه‌دهندهٔ OpenAI-compatible مجاز (فقط پس از بررسی شرایط سرویس)

```powershell
$env:FAHMYAR_LLM_ENABLED = "1"
$env:FAHMYAR_LLM_CONSENT = "1"
# Use the exact OpenAI-compatible base URL shown by the provider for your account.
$env:FAHMYAR_LLM_BASE_URL = "https://provider-host.example/v1"
$env:FAHMYAR_LLM_MODEL = "your-model-id"
$env:FAHMYAR_LLM_THINKING_ENABLED = "1"
$env:FAHMYAR_LLM_REASONING_EFFORT = "high"
# Only after independently checking the account's exact endpoint/model:
$env:FAHMYAR_LLM_VISION_ENABLED = "1"
# These four gates must be set only after checking the actual provider terms:
$env:FAHMYAR_LLM_ZERO_COST_VERIFIED = "1"
$env:FAHMYAR_LLM_REGION_VERIFIED = "1"
$env:FAHMYAR_LLM_DATA_POLICY_VERIFIED = "1"
$env:FAHMYAR_LLM_TERMS_VERIFIED = "1"
```

این‌ها فقط نمونهٔ تنظیمات‌اند؛ بسته هیچ‌کدام را به‌طور خودکار فعال نمی‌کند. متغیر `FAHMYAR_LLM_VISION_ENABLED=1` را فقط پس از موفقیت آزمون تصویر غیرحساس روی همان مدل/درگاه قرار بده. کلید فقط باید در محیط امن سمت سرور تنظیم شود؛ هرگز در مرورگر، HTML، JavaScript، ZIP یا گفت‌وگو قرار نگیرد.

**چهار قفل مستقل اتصال:** اثبات صفر بودن هزینهٔ اجباری، مجازبودن منطقهٔ پردازش، بررسی سیاست نگهداری/حذف داده، و بررسی شرایط استفاده. هر قفل تا تأیید جداگانه غیرفعال است. `FAHMYAR_LLM_CONSENT=1` فقط رضایت پیکربندی است؛ تأیید ارسال هر نوبت نیز جداگانه از رابط درخواست می‌شود.

**هشدار انتخاب ارائه‌دهنده:** بسته عمداً نام، endpoint یا روش ثبت‌نام یک سرویس خاص را پیش‌فرض نمی‌کند. پیش از هر فعال‌سازی باید شرایط سنی و قانونی حساب، مجازبودن منطقه، نبود هزینهٔ اجباری، سیاست نگهداری/استفاده از داده و سازگاری واقعی API برای همان حساب بررسی شوند. تا وقتی هر چهار شرط تأیید نشده‌اند، قفل‌های مربوط را روشن نکن. هیچ محدودیت سنی، منطقه‌ای یا هویتی را دور نزن.

## نصب

1. سرور Uvicorn را با Ctrl+C متوقف کن.
2. ZIP را استخراج کن.
3. PowerShell را در ریشهٔ پروژه باز کن.
4. مسیر پوشهٔ استخراج‌شده را جایگزین `C:\PATH\TO\FAHMYAR_MULTIMODAL_CORE_1.0-alpha1` کن و از ریشهٔ پروژه اجرا کن:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\PATH\TO\FAHMYAR_MULTIMODAL_CORE_1.0-alpha1\install_multimodal_core.ps1" -ProjectRoot "$PWD"
```

نصب‌کننده پیش از تغییر فایل‌ها backup می‌سازد، کد Python را compile می‌کند، manifest پروژه را بازسازی و با SHA-256 بررسی می‌کند و سپس تست‌های کامل پروژه را با Provider غیرفعال اجرا می‌کند. در صورت شکست نصب یا تست‌ها، rollback خودکار انجام می‌شود.

## آزمون‌های مورد انتظار

```powershell
.\.venv-verify\Scripts\python.exe -m pytest -q
```

تست شبکه‌ای واقعی در این بسته اجرا نمی‌شود، چون کلید و موافقت ارائه‌دهنده در این محیط وجود ندارد.

## بازگردانی

مسیر backup در خروجی installer چاپ می‌شود. برای بازگردانی:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\PATH\TO\FAHMYAR_MULTIMODAL_CORE_1.0-alpha1\install_multimodal_core.ps1" -ProjectRoot "$PWD" -Rollback -BackupPath "مسیر چاپ‌شده"
```
