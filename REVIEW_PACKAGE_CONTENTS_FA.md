# محتوای بستهٔ ممیزی مستقل 0.9.7-alpha

این بسته شامل کد منتخب محصول، UI، schemaها، تست‌های synthetic، ابزارهای ممیزی و اسناد فنی موردنیاز برای بازبینی محدود است.

عمداً حذف شده‌اند: TASK-010 Dataset/Vector، فایل‌های source_parts، رکوردهای user-submitted، backupها، محیط‌های مجازی، credentialها و فایل‌های `.env`. همچنین پنج فایل آزمون وابسته به دادهٔ خصوصی حذف شده‌اند: `test_task010_registries.py`، `test_coverage_r6_structure.py`، `test_independent_first_error_oracle.py`، `test_independent_v12_oracle.py` و `test_source_reconstruction.py`. این موارد باید `NOT_RUN (private data excluded)` گزارش شوند.

فایل‌های جدید Batch 19 شامل worker ایزوله، verifierها، تست‌های G1، benchmark منابع و OS resource probe هستند. benchmarkها فقط ورودی synthetic دارند. اجرای Native Windows، host load و بدترین حالت تمام ورودی‌ها در این بسته تأیید نشده‌اند.

مجوز پروژه هنوز NOT_SET است؛ این بسته فقط برای بازبینی فنی محدود است و اجازهٔ انتشار عمومی یا استفادهٔ تجاری نمی‌دهد.
