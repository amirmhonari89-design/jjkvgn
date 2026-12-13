# موجودی وابستگی‌های runtime — Fahmyar 0.3.0-alpha

**تاریخ مشاهده:** 2026-12-09  
**مبنا:** محیط Python فعلی هنگام ساخت 0.3.0-alpha؛ این فایل lock قابل‌حمل یا تضمین نصب مستقل نیست.  
**تعداد مؤلفه‌ها:** 26  
**مجوز محصول:** NOT_SET  

| بسته | نسخه | مجوز مشاهده‌شده | مستقیم؟ | شواهد مجوز |
|---|---:|---|---:|---|
| `annotated-doc` | `0.0.4` | `MIT` | خیر | `core_metadata_license_expression` |
| `annotated-types` | `0.8.0` | `MIT` | خیر | `core_metadata_license_expression` |
| `anyio` | `4.13.0` | `MIT` | خیر | `core_metadata_license_expression` |
| `attrs` | `26.1.0` | `MIT` | خیر | `core_metadata_license_expression` |
| `click` | `8.1.8` | `BSD-3-Clause` | خیر | `bundled_license_file:click-8.1.8.dist-info/LICENSE.txt` |
| `fastapi` | `0.128.2` | `MIT` | بله | `core_metadata_license_expression` |
| `h11` | `0.16.0` | `MIT` | خیر | `core_metadata_license_name` |
| `httptools` | `0.8.0` | `MIT` | خیر | `core_metadata_license_expression` |
| `idna` | `3.17` | `BSD-3-Clause` | خیر | `core_metadata_license_expression` |
| `jsonschema` | `4.26.0` | `MIT` | بله | `core_metadata_license_expression` |
| `jsonschema-specifications` | `2025.9.1` | `MIT` | خیر | `core_metadata_license_expression` |
| `mpmath` | `1.3.0` | `BSD-3-Clause` | خیر | `bundled_license_file:mpmath-1.3.0.dist-info/LICENSE` |
| `pydantic` | `2.13.5` | `MIT` | بله | `core_metadata_license_expression` |
| `pydantic-core` | `2.46.5` | `MIT` | خیر | `core_metadata_license_expression` |
| `python-dotenv` | `1.2.2` | `BSD-3-Clause` | خیر | `core_metadata_license_name` |
| `pyyaml` | `6.0.3` | `MIT` | خیر | `core_metadata_license_name` |
| `referencing` | `0.37.0` | `MIT` | خیر | `core_metadata_license_expression` |
| `rpds-py` | `2026.5.1` | `MIT` | خیر | `core_metadata_license_expression` |
| `starlette` | `0.50.0` | `BSD-3-Clause` | خیر | `core_metadata_license_expression` |
| `sympy` | `1.14.0` | `BSD-3-Clause` | بله | `bundled_license_file:sympy-1.14.0.dist-info/licenses/LICENSE` |
| `typing-extensions` | `4.16.0` | `PSF-2.0` | خیر | `core_metadata_license_expression` |
| `typing-inspection` | `0.4.4` | `MIT` | خیر | `core_metadata_license_expression` |
| `uvicorn` | `0.48.0` | `BSD-3-Clause` | بله | `core_metadata_license_expression` |
| `uvloop` | `0.22.1` | `MIT License` | خیر | `core_metadata_license_name` |
| `watchfiles` | `1.2.0` | `MIT` | خیر | `core_metadata_license_name` |
| `websockets` | `16.0` | `BSD-3-Clause` | خیر | `core_metadata_license_expression` |

## محدودیت‌ها

- این فهرست فقط dependency closure نصب‌شده در محیط build را ثبت می‌کند.
- برای ۲۶ مؤلفه، metadata یا فایل مجوز در سطح distribution شناسایی شد؛ فایل‌های مجوز زیرماژول به‌اشتباه به کل بسته نسبت داده نمی‌شوند.
- شناسایی ماشینی مجوز، legal review تمام source، patchها یا کاربرد نیست.
- `pip-audit` در محیط موجود نبود؛ ممیزی آسیب‌پذیری مبتنی بر دیتابیس اجرا نشده است.
- `pip check` در محیط عمومی یک ناسازگاری unrelated نشان داد: `moviepy 2.2.1` نیاز به `pillow<12` دارد ولی محیط `pillow 12.3.0` دارد. MoviePy وابستگی مستقیم/انتقالی ثبت‌شدهٔ فهم‌یار نیست.
- هیچ وابستگی جدیدی از اینترنت نصب نشد و هیچ پرداخت یا کارت استفاده نشد.
