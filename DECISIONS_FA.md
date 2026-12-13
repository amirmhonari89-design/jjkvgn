# دفتر تصمیم‌ها — 0.6.0-alpha

| ID | تاریخ | تصمیم | دلیل/شاهد | وضعیت |
|---|---|---|---|---|
| KMX-FH-060 | 2026-12-09 | افزودن مربی تمرین stateless پنج‌مهارتی | پاسخ exact، عدم افشای جواب نادرست، oracle متن‌محور 5,000 case / 10,000 hash | `PARTIAL` تا study آموزشی |
| KMX-FH-061 | 2026-12-09 | افزودن preflight محلی | local facts از cloud attestations جدا شوند؛ خارجی‌ها UNKNOWN/NOT_RUN | `PASS_WITHIN_SCOPE` |
| KMX-FH-062 | 2026-12-09 | محدودیت body به 32 KiB و security headers | تست ASGI برای Content-Length و chunked؛ docs/OpenAPI خاموش | `PASS_WITHIN_SCOPE` |
| KMX-FH-063 | 2026-12-09 | ابزار split audit فقط برای synthetic fixture | جدایی ساختاری را می‌سنجد؛ blindness مستقل قابل اثبات نیست | `PARTIAL` |
| KMX-FH-064 | 2026-12-09 | G3 همچنان BLOCKED | Workers free 10ms CPU فقط مقایسه است؛ Python/SymPy سازگاری اثبات نشده؛ host واقعی وجود ندارد | `BLOCKED` |
| KMX-FH-065 | 2026-12-09 | حفظ 126-operation catalog v4 و جدا نگه‌داشتن skills | learning API نباید count ریاضی را به‌طور گمراه‌کننده افزایش دهد | `PASS_WITHIN_SCOPE` |
| KMX-FH-066 | 2026-12-09 | عدم تغییر D:USR-003 | اختلاف annotation نیازمند adjudication انسانی است | `BLOCKED` تا تصمیم انسانی |

سوابق تصمیم‌های v0.5 و قبل‌تر در buildهای versioned محفوظ‌اند. `MER v3.0` فقط rubric متنی است؛ هیچ reward model یا RL اجرا نشده است.
