# وضعیت مجوز و مالکیت فکری — 0.6.0-alpha

- مجوز پروژه: `NOT_SET`؛ توزیع عمومی تا انتخاب مجوز و review انسانی `BLOCKED` است.
- وابستگی‌های مستقیم runtime: FastAPI، jsonschema، mpmath، Pydantic، SymPy و Uvicorn؛ نسخه‌ها در `pyproject.toml`/`requirements.txt` ثبت‌اند.
- SBOM نسخهٔ جاری فقط closure وابستگی مشاهده‌شده در محیط build را می‌بیند و جایگزین lockfile یا امضای بسته نیست.
- metadata/license inventory جایگزین review متن مجوزها، داده‌ها، corpus، مستندات، assetها یا نظر حقوقی نیست.
- vulnerability database scan: `NOT_RUN`؛ pip-audit در محیط حاضر موجود نیست.
- lockfile جامع با hash برای تمام transitive dependencyها، signature و provenance attestation: `NOT_RUN`.
- انتشار عمومی و ادعای انطباق کامل حقوقی: `BLOCKED` تا تکمیل license/IP و supply-chain review.
- داده‌ها و corpus قدیمی باید provenance و محدودیت استفاده خود را حفظ کنند؛ `D:USR-003` بدون adjudication انسانی تغییر نمی‌کند.

## بازبینی زنجیرهٔ تأمین — 2026-12-11
- SBOM مشاهده‌شده 26 component دارد و جایگزین lockfile نیست.
- محیط ممیزی FastAPI 0.128.2 و Pydantic 2.13.5 دارد که پایین‌تر از کف اعلام‌شدهٔ پروژه‌اند؛ تست‌های این محیط کف نسخه‌ها را تأیید نمی‌کنند.
- `pip-audit` در دسترس نیست؛ vulnerability scan و lockfile/hash/provenance کامل هنوز NOT_RUN هستند.
- جزئیات در `DEPENDENCY_ENVIRONMENT_GAP_2026-12-11_FA.md` و `reports/DEPENDENCY_AUDIT_v1.0.json` آمده است.
