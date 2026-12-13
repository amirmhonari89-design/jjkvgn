# موجودی وابستگی‌های runtime — فهم‌یار 0.6.0-alpha

**مبنای گزارش:** dependency closure نصب‌شده در محیط build؛ CycloneDX 1.5.
**تعداد component مشاهده‌شده:** 26
**وضعیت:** metadata/license inventory `PASS_WITHIN_SCOPE`؛ vulnerability audit `NOT_RUN`.

| Package | Version | License metadata | Direct |
|---|---|---|---|
| annotated-doc | 0.0.4 | MIT | no |
| annotated-types | 0.8.0 | MIT | no |
| anyio | 4.13.0 | MIT | no |
| attrs | 26.1.0 | MIT | no |
| click | 8.1.8 | BSD-3-Clause | no |
| fastapi | 0.128.2 | MIT | yes |
| h11 | 0.16.0 | MIT | no |
| httptools | 0.8.0 | MIT | no |
| idna | 3.17 | BSD-3-Clause | no |
| jsonschema | 4.26.0 | MIT | yes |
| jsonschema-specifications | 2025.9.1 | MIT | no |
| mpmath | 1.3.0 | BSD-3-Clause | yes |
| pydantic | 2.13.5 | MIT | yes |
| pydantic-core | 2.46.5 | MIT | no |
| python-dotenv | 1.2.2 | BSD-3-Clause | no |
| pyyaml | 6.0.3 | MIT | no |
| referencing | 0.37.0 | MIT | no |
| rpds-py | 2026.5.1 | MIT | no |
| starlette | 0.50.0 | BSD-3-Clause | no |
| sympy | 1.14.0 | BSD-3-Clause | yes |
| typing-extensions | 4.16.0 | PSF-2.0 | no |
| typing-inspection | 0.4.4 | MIT | no |
| uvicorn | 0.48.0 | BSD-3-Clause | yes |
| uvloop | 0.22.1 | MIT License | no |
| watchfiles | 1.2.0 | MIT | no |
| websockets | 16.0 | BSD-3-Clause | no |

محدودیت‌ها:
- این فهرست lockfile hash-locked کامل نیست و تنها محیط build جاری را نشان می‌دهد.
- امضای بسته و provenance مخزن بررسی نشده است.
- `pip-audit` در محیط موجود نبود؛ vulnerability database scan برابر `NOT_RUN` است.
- metadata مجوز جایگزین بررسی حقوقی متن dependency، داده، dataset، مستندات و assetها نیست.
- مجوز خود پروژه همچنان `NOT_SET` است.
