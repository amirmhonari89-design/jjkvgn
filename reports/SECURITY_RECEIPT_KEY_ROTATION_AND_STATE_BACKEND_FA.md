# امنیت رسید، چرخش کلید و قرارداد backend ذخیره‌گاه

## رسیدهای HMAC

- قالب v1 و توابع قبلی برای backward compatibility حفظ شده‌اند.
- قالب v2 شامل key-id است و با ReceiptKeyRing امضا می‌شود.
- زمان صدور با active key انجام می‌شود؛ verifier می‌تواند چند کلید را در دورهٔ چرخش بپذیرد.
- کلید قبلی باید دست‌کم تا پایان TTL مجاز رسیدها به‌علاوهٔ حاشیهٔ اختلاف ساعت باقی بماند. حذف زودهنگام، رسیدهای همان کلید را فوراً نامعتبر می‌کند.
- پس از پایان پنجرهٔ هم‌پوشانی، کلید قدیمی از key ring حذف می‌شود. کلید گم‌شده یا ناشناخته fail-closed است.
- کد، KMS، secret manager، provisioning یا rotation خودکار را پیاده‌سازی نمی‌کند؛ host باید key ring را از منبع امن سمت سرور تحویل دهد.
- repr شیء key ring مواد کلید را نمایش نمی‌دهد. کلیدها نباید در فایل پیکربندی عمومی، لاگ، گزارش یا پاسخ API قرار بگیرند.

## قرارداد ذخیره‌گاه اتمیک

AtomicStateBackend دو تضمین را برای جریان فعلی تعریف می‌کند: مصرف یک‌بارهٔ nonce و admission اتمیک worker lease. SQLiteAtomicStateStore با دامنهٔ single_host_sqlite پیاده‌سازی همین قرارداد است؛ چند process روی یک میزبان و فایل مشترک را هماهنگ می‌کند، نه چند میزبان مستقل.

برای backend توزیع‌شده، پذیرش به شواهد زیر وابسته است:

1. درج یکتای nonce با تضمین linearizable میان همهٔ replicaها.
2. شمارش و رزرو ظرفیت worker به‌صورت اتمیک و سراسری.
3. انقضای lease پس از مرگ process و آزادسازی امن.
4. رفتار fail-closed در timeout، partition و از دسترس خارج‌شدن storage.
5. آزمون race و failure injection روی چند replica واقعی.

در این نسخه، backend توزیع‌شده انتخاب یا پیاده‌سازی نشده است و cross_replica_global_limit_enforced باید false باقی بماند.

## هویت و provider

ReceiptContext همچنان باید در میزبان واقعی از principal و session احراز‌شده سمت سرور ساخته شود. این repository هنوز منبع هویت production یا session store متصل به consent را فراهم نکرده است. Provider خارجی نیز غیرفعال باقی می‌ماند؛ اضافه‌شدن key ring به‌تنهایی مجوز ارسال داده یا فعال‌سازی provider نیست.
