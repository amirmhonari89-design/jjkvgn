# گزارش Batch 18 — تفکیک وضعیت gateway محلی و Cognitive provider

**نسخه:** 0.9.6-alpha  
**تاریخ:** 2026-12-11

## یافته

`provider_gateway.provider_status` وضعیت را از تنظیمات Cognitive Agent می‌خواند و در صورت آماده‌بودن config تعداد provider ثبت‌شده را 1 گزارش می‌کرد، در حالی‌که registry واقعی gateway خالی بود. این می‌توانست وضعیت مسیر grammar-chat محلی را با provider اختیاری Cognitive اشتباه نشان دهد.

## اصلاح

- `provider_status()` اکنون فقط registry واقعی gateway را گزارش می‌کند.
- تا زمانی که adapter در `_REGISTERED_PROVIDERS` ثبت نشده، gateway وضعیت disabled و `network_calls_enabled=false` دارد.
- مسیر `/api/cognitive/status` مرجع جداگانهٔ provider اختیاری Cognitive است.
- `/api/ai/provider-status` و `/api/chat/capabilities` وضعیت gateway محلی را نشان می‌دهند و دیگر provider فعال Cognitive را به آن نسبت نمی‌دهند.

## آزمون regression

با تنظیم کامل envهای Cognitive، gateway محلی باید همچنان disabled بماند و `external_data_transfer=false` گزارش شود. آزمون‌های API و conversation این رفتار را تأیید کردند.
