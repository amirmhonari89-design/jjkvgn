# ممیزی اولیهٔ مجوز و مالکیت فکری — 0.1.6-alpha

`PROJECT_LICENSE_STATUS = NOT_SET`

## موجودی

- کد هسته: ساخته/اصلاح‌شده در پروژه؛ author/contributor provenance باید ثبت و بازبینی شود.
- اسناد و prompts: بخشی تولیدشده با AI و بخشی مبتنی بر اسناد منبع پروژه؛ شرایط استفادهٔ منبع باید کنترل شود.
- TASK-010 Dataset/Vector: منبع داخلی پروژه؛ برای انتشار عمومی نیازمند کنترل حق استفاده و حفاظت از user-submitted records است.
- وابستگی‌های runtime: SBOM مشاهده‌شده در `SBOM_RUNTIME_OBSERVED_v1.0.json`; بیشتر اجزا license expression دارند، یک dependency در metadata license خالی دارد.
- fonts/icons/assets: هر دارایی باید provenance و مجوز جداگانه داشته باشد؛ بررسی کامل انجام نشده.

## تصمیم

هیچ license متنی به‌صورت خودکار انتخاب یا درج نمی‌شود؛ انتخاب مجوز انتشار، تصمیم حقوقی/مالکیتی است و نیاز به بررسی انسانی دارد. تا آن زمان انتشار عمومی به‌عنوان open-source یا ادعای حق استفادهٔ تجاری `REJECTED` است.

## کارهای باز

- تعیین مالکیت و contributor agreement؛
- بررسی تمام source files و external assets؛
- بررسی مجوز و شرایط استفادهٔ داده‌ها؛
- بررسی کامل transitive dependency licenses؛
- vulnerability scan و signature/provenance build؛
- سپس تصمیم انسانی دربارهٔ LICENSE/NOTICE.
