> **یادداشت:** این فایل گزارش تاریخی build نسخهٔ 0.8.0-alpha است. وضعیت جاری 0.8.2-alpha در `BUILD_STATUS_v0.8.2-alpha_FA.md` و `reports/PROJECT_PROGRESS_v0.8.2-alpha_FA.md` آمده است.

# وضعیت ساخت فهم‌یار — 0.8.0-alpha

**تاریخ اجرا:** 2026-12-09  
**وضعیت کلی:** `PARTIAL_INTERNAL_ALPHA`  
**نسخهٔ محصول:** `0.8.0-alpha`  
**نسخهٔ هستهٔ محاسباتی:** `0.5.0-alpha` (کد solverها در این delta تغییر نکرده است)  
**دامنه:** ۱۲۶ عملیات محاسباتی محدود، ۵ مهارت تمرینی مصنوعی.

## تغییرات واقعی این build

1. Planner به `0.2.0` و Math IR Preview به `1.1` ارتقا یافت.
2. رجیستری `operation_contracts_v1.json` برای تمام ۱۲۶ عملیات اضافه شد. ۱۲۵ قرارداد از guardهای `_keys` با probe قبل از دسترسی به داده استخراج شدند؛ قرارداد یک عملیات visualization از precondition inline منبع ثبت شده است.
3. planner اکنون فیلدهای required/optional را به‌صورت نام‌فیلد بررسی می‌کند؛ فیلد اجباری مفقود یا فیلد ناشناخته را fail-closed رد می‌کند.
4. مقدار `FIELD_SET_PASS` فقط به معنی تطبیق نام فیلدهاست؛ نوع JSON، محدوده، قیود معنایی و اعتبار کامل مسئله هنوز `NOT_RUN` هستند.
5. hash فایل‌های منبع استخراج قرارداد هنگام load شدن registry بررسی می‌شود؛ drift یا mismatch باعث توقف fail-closed می‌شود.
6. پیش‌نمایش رابطه و لیست عبارت‌ها با parser محدود allowlist اضافه شد؛ محاسبه و verifier در این endpoint اجرا نمی‌شوند.
7. preflight اکنون کف نسخه‌های امنیتی FastAPI/Pydantic را در runtime می‌سنجد و در صورت پایین بودن `FAIL` می‌دهد.
8. حداقل نسخهٔ metadata به FastAPI `>=0.163.2` و Pydantic `>=2.14.2` افزایش یافت.
9. ممیزی planner قراردادمحور با ۲۶۲ کنترل ایجاد شد.
10. endpoint سلامت نسخهٔ محصول را جدا از نسخهٔ موتور و Planner اعلام می‌کند؛ ۱۴ بررسی API و ۶ بررسی smoke روی Wheel اجرا شد.

## شواهد اجرای محلی

| بررسی | نتیجه | وضعیت و محدوده |
|---|---:|---|
| pytest از سورس | ۴۶۲ passed، صفر failed | `PASS` در interpreter فعلی |
| Python compileall | بدون خطا | `PASS` |
| JavaScript syntax | بدون خطا | `PASS` |
| استخراج قراردادها | ۱۲۶/۱۲۶، hash source match | `PASS` |
| Planner contract audit | ۲۶۲/۲۶۲، صفر شکست | `PASS` ساختاری |
| API smoke | ۱۴/۱۴ | `PASS` با TestClient محلی |
| Wheel smoke | ۶/۶ از target خارج از سورس با `--no-deps` | `PASS` در runtime مشاهده‌شده؛ نه clean-room dependency compatibility |
| Oracle فاز B/C | ۲٬۰۸۰، صفر اختلاف | `PASS_WITHIN_AUDITED_SCOPE` |
| Oracle فاز D | ۱۰٬۰۰۰، صفر اختلاف | `PASS_WITHIN_AUDITED_SCOPE` |
| Oracle فاز E | ۱٬۶۹۰، صفر اختلاف | `PASS_WITHIN_AUDITED_SCOPE`؛ اجرای تازه |
| Oracle مربی تمرین F | ۵٬۰۰۰ ورودی، ۱۰٬۰۰۰ fingerprint، صفر اختلاف | `PASS_WITHIN_AUDITED_SCOPE` |
| TASK-010 | ۱۸۱ رکورد، ۲٬۶۳۴ مقایسه، صفر mismatch | `PASS` در corpus منجمد |
| V12 solution oracle | ۱۸۱/۱۸۱ | `PASS` |
| V12 first-error oracle | ۱۸۱/۱۸۱؛ ۳۷ خطای قطعی بازتولید شد | `PASS` |
| R6 structural | ۷۰/۷۰ | `PASS` |
| evidence coverage | ۱۱۰/۱۱۱، یک اختلاف شناخته‌شده | `PARTIAL` |

این شواهد برای دامنهٔ مشخص‌شده‌اند؛ آزمون کور، نمایندگی نمونه، اثر آموزشی، اثبات ریاضی عمومی یا ممیزی مستقل شخص ثالث نیستند. `annotation_changes=0`؛ برچسب‌ها تغییر نکردند.

## امنیت وابستگی‌ها — blocker انتشار

نسخه‌های مشاهده‌شده در interpreter توسعه: FastAPI `0.128.2` و Pydantic `2.13.5`؛ هر دو زیر کف اصلاح‌شدهٔ ثبت‌شده‌اند. preflight محلی به همین دلیل `security_dependency_minimums=FAIL` می‌دهد. DNS/PyPI در این محیط قابل دسترسی نبود، پس نصب FastAPI `>=0.163.2` و Pydantic `>=2.14.2` و اجرای regression روی stack اصلاح‌شده `NOT_RUN` است.

اسکن پایگاه آسیب‌پذیری (`pip-audit`/OSV): `NOT_RUN`. Lockfile hash-locked، clean-room dependency resolution، signature و provenance attestation: `NOT_RUN`. metadata با کف نسخهٔ اصلاح‌شده به‌روزرسانی شده، اما این به‌تنهایی به معنی رفع عملی محیط توسعه یا تأیید انتشار نیست.

## مسائل انسانی و بیرونی

- مقررات تخصصی رسمی جشنواره: `PARTIAL/UNKNOWN`؛ منبع رسمی جاری احراز نشده است.
- `D:USR-003` و `OPEN-INCONSISTENCY-01`: منتظر adjudication انسانی؛ هیچ برچسبی اصلاح نشده است.
- مجوز پروژه: `NOT_SET`؛ انتشار عمومی/IP review `BLOCKED`.
- Cloud-only runtime، region، retention، TLS/HSTS edge، auth، rate-limit توزیع‌شده، abuse controls، rollback و هزینهٔ واقعی: `BLOCKED`.
- blind holdout با custodian مستقل، مطالعهٔ آموزشی، و دفاع عملی دانش‌آموز: `NOT_RUN`.

## Gateها

| Gate | وضعیت | دلیل |
|---|---|---|
| G0 — scope/rules | `PARTIAL/UNKNOWN` | شیوه‌نامهٔ تخصصی رسمی و مسیر هزینهٔ صفر احراز نشده |
| G1 — correctness | `PARTIAL` | آزمون‌های متعدد؛ value/semantic contracts و oracle مستقل برای همهٔ عملیات کامل نیست |
| G2 — generalization/education | `NOT_RUN` | blind custody و مطالعهٔ اثر آموزشی انجام نشده |
| G3 — cloud/privacy/operations | `BLOCKED` | dependency floor در interpreter FAIL؛ نصب اصلاح‌شده و host audit انجام نشده |
| G4 — independent readiness | `NOT_RUN` | license، دو ممیزی مستقل و دفاع دانش‌آموز کامل نیست |

**تصمیم:** `PARTIAL_INTERNAL_ALPHA` فقط. این نسخه نهایی، عمومی، مستقر، universal mathematics، AGI یا تأییدشدهٔ جشنواره نیست.

## افزودهٔ وضعیت — Batch 12 / 0.9.1-alpha (2026-12-11)
- اصلاح مسیر نگهداری/بازارسال `reasoning_content` داخلی در Cognitive Agent؛ فقط محتوای قابل‌نمایش در history نشست باقی می‌ماند.
- آزمون‌های مسیر tool-call، provider stream، agent stream و session store اضافه شدند.
- شواهد: 765 passed، 10 subtests passed؛ compileall موفق؛ پوشش verifier برابر 126/126؛ parity رابط 4/4؛ manifest با 423 فایل و صفر خطا.
- استقرار عمومی همچنان BLOCKED تا تکمیل آزمون dependency floor، vulnerability scan، host/Cloud controls، privacy و مجوز انتشار.

## افزودهٔ وضعیت — Batch 14 / 0.9.2-alpha (2026-12-11)
- خروجی نهایی Cognitive Agent برای عملیات ریاضی verified از payload ساختاریافتهٔ ابزار ساخته می‌شود؛ متن provider دیگر نمی‌تواند عدد نهایی را با مقدار متناقض جایگزین کند.
- هر وضعیت غیر از verified، از جمله unknown و ترکیب چند وضعیت، fail-closed است.
- regression tests برای پاسخ متناقض provider، stream و وضعیت‌های ناشناخته اضافه شدند.
- شواهد جاری: 769 passed، 10 subtests passed؛ پوشش verifier 126/126؛ UI parity 4/4.
- G1 همچنان PARTIAL و G3 همچنان BLOCKED است؛ ماتریس جدید: `GATE_EVIDENCE_MATRIX_v0.9.2_FA.md`.

## افزودهٔ وضعیت — Batch 15 / 0.9.3-alpha (2026-12-11)
- verifier ریشهٔ دوم با نمایش دقیق solver همسان شد؛ ریشهٔ دوم گنگ اکنون pass و مقدار دست‌کاری‌شده fail می‌شود.
- برای 126 عملیات، fixture معتبر و benchmark solver/verifier ثبت شد: 120 pass، 6 unknown، صفر fail.
- شواهد benchmark فقط از میزبان ممیزی است؛ هیچ ادعای performance برای Cloud صادر نمی‌کند.
- ماتریس gate جاری: `GATE_EVIDENCE_MATRIX_v0.9.3_FA.md`.

## افزودهٔ وضعیت زنجیرهٔ تأمین — 2026-12-11
- SBOM محیط مشاهده‌شده: 26 component؛ وابستگی مستقیم گمشده ندارد، اما FastAPI نصب‌شده 0.128.2 در برابر کف 0.163.2 و Pydantic نصب‌شده 2.13.5 در برابر کف 2.14.2 پایین‌تر است.
- pytest در محیط پایین‌تر از کف اجرا شده؛ این نتیجه سازگاری با کف نسخه‌های محصول را اثبات نمی‌کند.
- `pip-audit` در دسترس نیست و vulnerability scan اجرا نشده؛ lockfile/hash و signature/provenance کامل نیز موجود نیست.
- جزئیات: `DEPENDENCY_ENVIRONMENT_GAP_2026-12-11_FA.md` و `reports/DEPENDENCY_AUDIT_v1.0.json`.

- بررسی PyPI تأیید کرد کف‌های FastAPI 0.163.2 و Pydantic 2.14.2 منتشر شده‌اند؛ فایل‌های FastAPI در PyPI بدون provenance ثبت شده‌اند، در حالی‌که Pydantic 2.14.2 دارای provenance است. vulnerability scan همچنان NOT_RUN است.


## افزودهٔ وضعیت — Batch 16 / 0.9.4-alpha (2026-12-11)
- Basic Auth اختیاری برای preview ابری اضافه شد؛ در حالت require-auth و نبود/ناقص بودن secrets، سرویس fail-closed است.
- احراز هویت پیش از buffer کردن request body انجام می‌شود؛ health endpoint عمومی و سایر مسیرها محافظت‌شده‌اند.
- شواهد: 777 passed، 10 subtests passed؛ regressionهای auth و body-read guard موفق.
- rate limiting توزیع‌شده، WAF، MFA، vulnerability scan، dependency floor و host verification هنوز باز هستند؛ G3 همچنان BLOCKED است.

## افزودهٔ وضعیت — Batch 17/18 / 0.9.6-alpha (2026-12-11)
- متن رضایت ارسال بیرونی با رفتار واقعی reasoning retention هماهنگ شد؛ retention سمت provider نیز خارج از کنترل فهم‌یار اعلام می‌شود.
- وضعیت gateway محلی از Cognitive provider اختیاری تفکیک شد؛ gateway تا ثبت adapter واقعی disabled می‌ماند.
- تست‌های API/conversation برای جلوگیری از گزارش اشتباه وضعیت provider اضافه/به‌روزرسانی شدند.
- ماتریس جاری: `GATE_EVIDENCE_MATRIX_v0.9.6_FA.md`؛ G2/G4 هنوز نیازمند بازبین/دادهٔ مستقل و G3 همچنان BLOCKED است.

## وضعیت Release Candidate — 0.9.6-alpha

- Software RC آمادهٔ بازبینی محدود است، نه production-ready.
- گزارش متمرکز شواهد و blockers: `RELEASE_CANDIDATE_STATUS_v0.9.6_FA.md`.
- G0/G1 هنوز PARTIAL؛ G2/G4 هنوز NOT_RUN؛ G3 هنوز BLOCKED.


## افزودهٔ وضعیت — Batch 19 / 0.9.7-alpha (2026-12-11)
- شش نمونهٔ قبلی `unknown` در catalog benchmark با گسترش دامنهٔ verifier به `pass` رسیده‌اند؛ benchmark فعلی یک fixture مصنوعی برای هر ۱۲۶ عملیات دارد: ۱۲۶ pass، صفر unknown و صفر fail. این نتیجه معادل اثبات همهٔ ورودی‌ها نیست.
- verifierهای چندجمله‌ای اکنون ریشه‌های گنگ/مختلط در درجهٔ ۱ و ۲ را کنترل می‌کنند؛ verifier مشتق تا order 8 و توابع متعالی allowlist را پوشش می‌دهد؛ انتگرال نامعین `erf` و انتگرال معین چندجمله‌ای نیز به دامنهٔ مشخص verification اضافه شدند. `school.solve_equation` برای برخی مجموعه‌های نامتناهی فقط canonical class/string comparison را پوشش می‌دهد.
- parser برای ساده‌سازی/کسر کردن، شرط‌های nonzero مخرج را پیش از ساده‌سازی ثبت می‌کند؛ `x/x` نتیجهٔ ۱ را فقط روی دامنهٔ اصلی `x != 0` تأیید می‌کند.
- process isolation به مسیرهای API و chat وصل شد؛ حدود worker: CPU ۸ ثانیه، ۷۶۸ MiB، timeout ۱۲ ثانیه و دو worker هم‌زمان در هر process؛ درخواست اضافه بدون صف نامحدود رد می‌شود.
- شواهد پس از Batch 19: full pytest برابر ۸۰۵ passed و ۱۰ subtests؛ verifier coverage برابر ۱۲۶/۱۲۶؛ catalog fixture benchmark برابر ۱۲۶ pass؛ compileall موفق؛ parity رابط وب ۴/۴. benchmark منابع ۶ workload مصنوعی را با solver=solved و verifier=pass، بیشینهٔ RSS حدود ۱۳۶٫۳ MB و concurrency واقعی دو worker با interval هم‌پوشان ثبت کرد. probe جداگانهٔ child process نیز enforcement پایهٔ RLIMIT_AS/RLIMIT_CPU را با بودجه‌های آزمایشی پایین‌تر تأیید کرد؛ این آزمون جایگزین Windows Job Object یا host worst-case نیست.
- G1 از نظر پیاده‌سازی و آزمون روی محیط POSIX ممیزی به‌طور قابل‌توجهی تکمیل شده، اما وضعیت Gate همچنان `PARTIAL` باقی می‌ماند تا Windows Job Object native، load-test روی میزبان هدف، و ورودی‌های worst-case مستقل بررسی شوند.
- G0 همچنان PARTIAL، G2 و G4 همچنان NOT_RUN و G3 همچنان BLOCKED هستند؛ بنابراین نسخه 0.9.7-alpha software RC است و production-ready نیست.
