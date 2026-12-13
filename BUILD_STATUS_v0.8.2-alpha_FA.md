# گزارش وضعیت ساخت فهم‌یار — 0.8.2-alpha

**تاریخ:** 2026-12-10  
**وضعیت:** `PARTIAL_INTERNAL_ALPHA`  
**نسخهٔ محصول:** `0.8.2-alpha`  
**نسخهٔ موتور ریاضی:** `0.5.0-alpha` (عملیات قبلی تغییر نکردند)  
**والد:** `FAHMYAR_CORE_MVP_v0.8.1-alpha`  
**والد SHA-256:** `19d4e203fc64d58da5da0e5d3ca1ab3d142ba779e9dfa0369330cd1851401b65`

## تغییرات افزوده‌شده

1. Typed Math IR v1 با dataclassها، JSON Schema و validation ساختاری/ارجاعی.
2. گفت‌وگوی فارسی محدود و stateless: parse → proposal → preview → explicit confirmation.
3. API: `GET /api/chat/capabilities`, `POST /api/chat/propose`, `POST /api/chat/execute`, `GET /api/ai/provider-status`.
4. اتصال proposal به قرارداد planner موجود و solver قطعی قدیمی؛ revalidation پیش از اجرا.
5. verifierهای محدود برای حل معادلهٔ تک‌متغیره، عملیات نمادین منتخب، مشتق و انتگرال نامعین؛ پاسخ فقط در verifier `PASS` منتشر می‌شود.
6. Result Envelope v1 و provenance حداقلی نسخه‌دار.
7. رابط محاوره‌ای فارسی RTL با preview داده/IR، تأیید اجرا و پاک‌سازی؛ DOM safe APIs و بدون browser storage.
8. Provider governance fail-closed؛ provider registry خالی و هر network call غیرفعال.
9. حفظ ۱۲۶ عملیات قبلی، planner و پنج مهارت مربی.

## شواهد build و آزمون

| بررسی | نتیجه | تفسیر |
|---|---:|---|
| `pytest -q` | 488 passed / 0 failed | `PASS` در interpreter سازنده |
| operation contracts | 126/126 | `PASS` |
| Planner audit | 262/262 | `PASS` ساختاری/قراردادی |
| API smoke | 18/18 | `PASS` با TestClient |
| B/C oracle | 2,080 / 0 mismatch | `PASS` در scope ممیزی |
| Phase D oracle | 10,000 / 0 mismatch | `PASS_WITHIN_AUDITED_SCOPE`؛ 10 خانواده از 19 عملیات |
| Phase E oracle | 1,690 / 0 mismatch | `PASS_WITHIN_AUDITED_SCOPE` |
| Learning oracle | 5,000 checks / 10,000 fingerprints / 0 mismatch | `PASS_WITHIN_AUDITED_SCOPE` |
| TASK-010 corpus | 181 records / 2,634 field comparisons / 0 mismatch | frozen corpus only |
| V12 independent oracles | 181/181 solution + 181/181 first-error | `PASS` در frozen corpus؛ 37 definite errors reproduced |
| R6 structure | 70 non-atomization / 0 mismatch | `PASS` ساختاری |
| blind-split fixture | 2+2 / no overlap | `PASS_STRUCTURE_ONLY`; blindness unverifiable; custodian NOT_RUN |
| Python compileall | no error | `PASS` |
| `node --check` | no error | `PASS` |
| root/package assets | 3/3 byte-identical | `PASS` |
| wheel target smoke | 8/8؛ 16 API routes; chat propose/execute verified | `PASS` در target جداگانه با `--no-deps`؛ نه clean-room |

## محدودیت‌های آزمون

- FastAPI مشاهده‌شده `0.128.2` و Pydantic `2.13.5` هستند؛ کف metadata به‌ترتیب `0.163.2` و `2.14.2` است. preflight به‌درستی `FAIL` می‌دهد. آزمون روی dependency stack واجد شرایط `NOT_RUN` است.
- wheel با `--no-deps` ساخته و در target جداگانه تست شده؛ وابستگی‌های runtime از محیط موجود تأمین شده‌اند. این نصب clean-room نیست.
- تمام verifierهای chat بر پایهٔ SymPy هستند؛ محاسبهٔ مجدد مستقل در مسیر کد انجام می‌شود، اما استقلال کتابخانه‌ای/سازمانی کامل یا oracle خارجی نیست.
- parser فارسی template-based و محدود است؛ مدل زبانی، top-k classifier، NLP آزاد و پرسش رفع ابهام هدفمند نداریم.
- browser E2E، PowerShell واقعی روی Windows، mobile/screen reader، fuzz گسترده و penetration test شخص ثالث `NOT_RUN` هستند.
- Chat verifier فقط هفت عملیات منتخب را پوشش می‌دهد؛ سایر عملیات فقط از میزکار ساختاریافته اجرا می‌شوند و chat برای آن‌ها جواب verified صادر نمی‌کند.
- OCR، دست‌خط، PDF import، صوت، پایگاه‌داده، حساب کاربری، حافظهٔ پایدار، collaboration و React/assistant-ui هنوز اجرا نشده‌اند.

## امنیت و Gateها

- Provider خارجی: `disabled`; network calls `false`; data transfer `false`.
- Cloud runtime: `BLOCKED`; هیچ deployment انجام نشده است.
- License: `NOT_SET`; pip-audit/OSV، full hash lock و signing: `NOT_RUN`.
- G0=`PARTIAL/UNKNOWN`; G1=`PARTIAL`; G2=`NOT_RUN`; G3=`BLOCKED`; G4=`NOT_RUN`.
- `D:USR-003` و `OPEN-INCONSISTENCY-01` همچنان `BLOCKED`؛ برچسب یا داوری انسانی تغییر نکرده است.

## موضع دربارهٔ درصد کل پروژه

این release یک vertical slice محاوره‌ای قابل اجرا را به محصول اضافه می‌کند؛ اما **۵۰٪ تکمیل کل پروژه را اثبات نمی‌کند**. Master Plan دارای ۲٬۸۲۸ ردیف نیازمندی اتمی است. وزن‌گذاری و قاعدهٔ تجمیع مصوب برای تبدیل وضعیت ردیف‌ها به درصد واحد وجود ندارد و بخش بزرگی از نیازمندی‌های cloud، input modalities، UI/accessibility، آموزش، license، security و festival readiness هنوز شواهد کافی ندارند. برای همین درصد کلی ساختگی درج نشده است. Delta کاتالوگ v2.4 فقط ردیف‌های دارای شواهد مستقیم این build را به‌روزرسانی می‌کند.

**تصمیم انتشار:** فقط `PARTIAL_INTERNAL_ALPHA`; این build final، public، deployed، cloud-ready یا festival-approved نیست.
