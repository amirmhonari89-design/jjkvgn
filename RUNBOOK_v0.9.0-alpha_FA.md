# راهنمای اجرای محلی فهم‌یار 0.9.0-alpha

## پیش‌نیاز
Python 3.11 یا جدیدتر. برای آزمون‌های فرانت‌اند Node.js 24 LTS یا نسخهٔ سازگار نصب باشد.

## نصب در محیط مجازی مستقل
```powershell
py -3 -m venv .venv-verify
.\.venv-verify\Scripts\python.exe -m pip install -e ".[test]"
```

## آزمون‌ها
```powershell
.\.venv-verify\Scripts\python.exe -m pip check
.\.venv-verify\Scripts\python.exe -m pytest -q
node --check .\fahmyar_core\assets\web\app.js
node --check .\fahmyar_core\assets\web\input_import.js
node --test .\tests\js\input_import.test.cjs
```

## اجرای محلی
```powershell
.\.venv-verify\Scripts\python.exe -m uvicorn fahmyar_core.api:app --host 127.0.0.1 --port 8003
```
در مرورگر `http://127.0.0.1:8003` را باز کن. این binding فقط localhost است. برای توقف سرور در همان پنجره Ctrl+C را بزن.

## نمونه‌های مکالمه
- `یک منهای دو`
- `پنج به توان ده`
- `5 به توان 10`
- `بیست و سه منهای سه`
- `دو به علاوه سه ضربدر چهار`

این grammar محدود است. اگر متن نامطمئن یا خارج از دامنه باشد، باید abstain کند؛ آن را به‌عنوان درک عمومی فارسی تلقی نکن.
