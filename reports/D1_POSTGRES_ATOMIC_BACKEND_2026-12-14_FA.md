# D1 — optional PostgreSQL atomic backend

**شاخه:** `mre-09-d1-postgres-backend`

- پیاده‌سازی `PostgreSQLAtomicStateStore` مطابق `AtomicStateBackend`.
- یکتایی nonce با PRIMARY KEY و `INSERT ... ON CONFLICT DO NOTHING RETURNING`.
- admission سراسری worker با `pg_advisory_xact_lock` در همان تراکنشِ پاک‌سازی lease منقضی، شمارش و درج.
- فعال‌سازی فقط با `FAHMYAR_GLOBAL_STATE_DSN`; پیکربندی هم‌زمان DSN و SQLite path خطاست.
- خطای backend موجب fail-closed می‌شود و به semaphore محلی downgrade نمی‌کند.
- درایور psycopg یک extra اختیاری است؛ dependency اجباری یا سرویس ابری خریداری‌شده اضافه نشده است.

آزمون‌ها از fake DB driver برای بررسی قرارداد و SQL استفاده می‌کنند. این **اثبات رفتار واقعی PostgreSQL یا چند replica نیست**. قبل از production باید با PostgreSQL واقعی، چند worker/replica، race، قطع اتصال، failover، pool exhaustion و secrets manager میزبان آزموده شود. این کد دیتابیس یا میزبان رایگان فراهم نمی‌کند و به صورت پیش‌فرض فعال نیست.
