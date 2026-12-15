# اعلامیهٔ وابستگی‌های ثالث — 0.6.0-alpha

وابستگی‌های مستقیم runtime در `pyproject.toml` و `requirements.txt` ثبت شده‌اند: FastAPI، Uvicorn، Pydantic، jsonschema، SymPy 1.14.0 و mpmath 1.3.0. فهرست کامل closure مشاهده‌شده و metadata مجوز در `reports/SBOM_RUNTIME_OBSERVED_v1.0.json` و `reports/DEPENDENCY_INVENTORY_0.6.0-alpha_FA.md` قرار دارد.

این سند notice فنی است، نه مجوز رسمی پروژه یا نظر حقوقی. مجوز پروژه `NOT_SET` است، audit آسیب‌پذیری `NOT_RUN` است و توزیع عمومی تا تکمیل review مسدود می‌ماند.

رندر سه‌بعدی رابط cognitive از Three.js نسخهٔ `0.187.0` با مجوز MIT استفاده می‌کند؛ متن مجوز در `THIRD_PARTY_LICENSES/Three.js/LICENSE` نگهداری شده است. ابزار build، یعنی esbuild نسخهٔ `0.28.2`، فقط وابستگی توسعه است و مجوز MIT آن در `THIRD_PARTY_LICENSES/esbuild-LICENSE.md` قرار دارد. خروجی runtime در `fahmyar_core/assets/web/cognitive/scene-engine.min.js` میزبانی می‌شود و در زمان اجرا به CDN یا سرویس خارجی درخواست نمی‌زند. `npm audit` برای درخت وابستگی frontend در این بازبینی ۰ آسیب‌پذیری گزارش کرد.
