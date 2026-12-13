# یادداشت پژوهش فنی Phase B/C — 2026-12-09

## منابع رسمی بررسی‌شده

1. SymPy 1.14.0 — Solve Equations: https://docs.sympy.org/latest/guides/solving/index.html
2. SymPy 1.14.0 — Calculus: https://docs.sympy.org/latest/tutorials/intro-tutorial/calculus.html
3. SymPy 1.14.0 — ODE: https://docs.sympy.org/latest/modules/solvers/ode.html
4. SymPy 1.14.0 — Matrices: https://docs.sympy.org/latest/tutorial/matrices.html
5. SymPy parsing reference: https://docs.sympy.org/latest/modules/parsing.html
6. MSC2020: https://mathscinet.ams.org/msc/msc2020.html

## نکات طراحی و محدودیت

- SymPy معادلات، دستگاه‌ها، نامعادله، ODE و عملیات ماتریسی/حسابان را در دامنه‌های الگوریتمی مختلف پوشش می‌دهد؛ اما solve operation واحدی برای همهٔ معادلات وجود ندارد و خروجی ممکن است finite set، interval، ImageSet یا نتیجهٔ ارزیابی‌نشده باشد.
- برای انتگرال نامعین، SymPy خودِ پادمشتق را بدون ثابت انتگرال‌گیری می‌دهد؛ API فهم‌یار `C` را جداگانه و قابل‌نمایش اضافه می‌کند.
- `parse_expr` در مستند رسمی هشدار اجرای `eval` دارد و برای ورودی sanitizeنشده توصیه نمی‌شود؛ بنابراین موتور از parser اختصاصی allowlist استفاده می‌کند.
- روش‌های matrix rank/rref/nullspace/eigen ممکن است به zero-testing و تصمیم‌پذیری نمادها حساس باشند؛ ابعاد و دامنه محدود نگه داشته شده‌اند.
- MSC2020 نقشهٔ طبقه‌بندی ادبیات ریاضی است، نه برنامهٔ درسی و نه آزمون جامع بودن محصول.

## تصمیم

SymPy به‌عنوان موتور محاسباتی محدود و نسخه‌پین‌شده پذیرفته شده است؛ نه به‌عنوان اثبات‌گر عمومی یا تضمین‌کنندهٔ درستی بی‌قید. خروجی هر عملیات با دامنه و limitation مشخص می‌شود و بعضی عملیات‌ها در صورت عدم‌قطعیت abstain/unsupported می‌دهند.
