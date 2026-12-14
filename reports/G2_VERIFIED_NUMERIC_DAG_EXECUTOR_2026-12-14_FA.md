# G2 — نخستین اجرای واقعی DAG با value binding تأییدشده

**شاخه:** `mre-08-g2-verified-executor`

## محدودهٔ فعال
- حداکثر ۸ گره و فقط `arithmetic.evaluate` با lowerer lossless.
- هر گره یا expression عددی مستقیم دارد یا دقیقاً یک binding.
- binding فقط از `source.result.exact` به `target.expression` و از نوع `exact_number` است.
- dependency edges باید دقیقاً با bindingها برابر باشند.
- مقدار فقط پس از `solver=SOLVED` و `verifier=PASS` در حافظهٔ همان درخواست به گره بعد منتقل می‌شود.
- هر گره با worker ایزوله اجرا می‌شود؛ confirmation صریح برای API الزامی است.
- داده در persistence ذخیره نمی‌شود و provider خارجی فراخوانی نمی‌شود.

## محدودیت‌ها
این executor هنوز اجرای عمومی همهٔ ۱۲۶ عملیات نیست، از متن طبیعی DAG نمی‌سازد، از واحد/متغیر/solver خروجی‌های غیرعددی پشتیبانی نمی‌کند و cancellation واقعی ASGI ندارد. سقف زمان کلی در مرز بین گره‌ها بررسی می‌شود؛ خود هر worker همچنان به timeout ایزولهٔ فعلی متکی است.
