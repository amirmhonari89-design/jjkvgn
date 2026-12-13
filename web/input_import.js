/* Safe, local-only JSON / numeric-column CSV import helpers. No network or DOM access. */
(function exposeInputImport(root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.FahmyarInputImport = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function createInputImport() {
  'use strict';

  const DEFAULT_MAX_BYTES = 24 * 1024;
  const DEFAULT_MAX_CSV_VALUES = 500;
  const DIGIT_MAP = Object.freeze({
    '۰':'0','۱':'1','۲':'2','۳':'3','۴':'4','۵':'5','۶':'6','۷':'7','۸':'8','۹':'9',
    '٠':'0','١':'1','٢':'2','٣':'3','٤':'4','٥':'5','٦':'6','٧':'7','٨':'8','٩':'9',
    '−':'-','٫':'.'
  });
  const HEADER_NAMES = new Set(['value', 'values', 'sample', 'مقدار', 'مقادیر', 'نمونه']);

  function utf8ByteLength(value) {
    if (typeof TextEncoder !== 'undefined') return new TextEncoder().encode(value).length;
    // This fallback is for older browsers; it counts UTF-8 bytes, not UTF-16 code units.
    return unescape(encodeURIComponent(value)).length;
  }

  function normalizeDigits(value) {
    return String(value).replace(/[۰-۹٠-٩−٫]/g, (char) => DIGIT_MAP[char] || char);
  }

  function assertSize(text, maxBytes) {
    if (typeof text !== 'string') throw new TypeError('ورودی فایل باید متن باشد.');
    if (!Number.isInteger(maxBytes) || maxBytes < 1) throw new TypeError('حد اندازه معتبر نیست.');
    if (utf8ByteLength(text) > maxBytes) throw new RangeError('حجم فایل از سقف ۲۴ کیبی‌بایت بیشتر است.');
  }

  function inspectJsonValue(value, depth, counters, limits) {
    if (depth > limits.maxDepth) throw new RangeError('عمق ساختار JSON بیش از حد مجاز است.');
    counters.nodes += 1;
    if (counters.nodes > limits.maxNodes) throw new RangeError('تعداد اجزای JSON بیش از حد مجاز است.');

    if (typeof value === 'number') {
      if (!Number.isFinite(value)) throw new TypeError('JSON شامل عدد نامتناهی یا نامعتبر است.');
      return;
    }
    if (value === null || typeof value === 'boolean') return;
    if (typeof value === 'string') {
      if (value.length > limits.maxStringLength) throw new RangeError('یکی از متن‌های JSON بیش از حد طولانی است.');
      return;
    }
    if (Array.isArray(value)) {
      if (value.length > limits.maxArrayLength) throw new RangeError('طول آرایهٔ JSON بیش از حد مجاز است.');
      for (const item of value) inspectJsonValue(item, depth + 1, counters, limits);
      return;
    }
    if (typeof value === 'object') {
      const proto = Object.getPrototypeOf(value);
      if (proto !== Object.prototype && proto !== null) throw new TypeError('نوع شیء JSON مجاز نیست.');
      const keys = Object.keys(value);
      if (keys.length > limits.maxObjectKeys) throw new RangeError('تعداد کلیدهای شیء JSON بیش از حد مجاز است.');
      for (const key of keys) {
        if (key === '__proto__' || key === 'prototype' || key === 'constructor') {
          throw new TypeError('کلید حساس در JSON مجاز نیست.');
        }
        if (key.length > 128) throw new RangeError('نام یکی از کلیدهای JSON بیش از حد طولانی است.');
        inspectJsonValue(value[key], depth + 1, counters, limits);
      }
      return;
    }
    throw new TypeError('نوع دادهٔ JSON پشتیبانی نمی‌شود.');
  }

  function parseJsonObject(text, options = {}) {
    const maxBytes = options.maxBytes ?? DEFAULT_MAX_BYTES;
    assertSize(text, maxBytes);
    let parsed;
    try {
      parsed = JSON.parse(text.replace(/^\uFEFF/, ''));
    } catch {
      throw new SyntaxError('ساختار JSON معتبر نیست.');
    }
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      throw new TypeError('ریشهٔ JSON باید یک شیء باشد، نه آرایه یا مقدار منفرد.');
    }
    inspectJsonValue(parsed, 0, {nodes: 0}, {
      maxDepth: options.maxDepth ?? 12,
      maxNodes: options.maxNodes ?? 5000,
      maxArrayLength: options.maxArrayLength ?? 1000,
      maxObjectKeys: options.maxObjectKeys ?? 200,
      maxStringLength: options.maxStringLength ?? 10000,
    });
    return parsed;
  }

  function parseNumericCsvColumn(text, options = {}) {
    const maxBytes = options.maxBytes ?? DEFAULT_MAX_BYTES;
    const maxValues = options.maxValues ?? DEFAULT_MAX_CSV_VALUES;
    assertSize(text, maxBytes);
    if (!Number.isInteger(maxValues) || maxValues < 1) throw new TypeError('حد تعداد داده معتبر نیست.');

    const rows = text.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n').split('\n')
      .map((row) => row.trim()).filter(Boolean);
    if (!rows.length) throw new TypeError('فایل CSV داده‌ای ندارد.');

    const values = [];
    for (let index = 0; index < rows.length; index += 1) {
      const raw = rows[index];
      if (index === 0 && HEADER_NAMES.has(raw.toLocaleLowerCase())) continue;
      if (/[,;\t"\n]/.test(raw)) throw new TypeError('CSV باید دقیقاً یک ستون عددی داشته باشد؛ جداکننده یا نقل‌قول اضافی پیدا شد.');
      const normalized = normalizeDigits(raw).trim();
      if (!/^[+-]?(?:(?:\d+(?:\.\d*)?)|(?:\.\d+))(?:[eE][+-]?\d+)?$/.test(normalized)) {
        throw new TypeError(`مقدار سطر ${index + 1} عدد معتبر نیست.`);
      }
      const number = Number(normalized);
      if (!Number.isFinite(number) || Math.abs(number) > 1e15) {
        throw new RangeError(`مقدار سطر ${index + 1} خارج از محدودهٔ عددی امن است.`);
      }
      values.push(number);
      if (values.length > maxValues) throw new RangeError(`CSV بیش از ${maxValues} مقدار دارد.`);
    }
    if (!values.length) throw new TypeError('CSV هیچ مقدار عددی برای تحلیل ندارد.');
    return {values};
  }

  function parseImport(text, format, options = {}) {
    if (format === 'json') return {format, operation: null, data: parseJsonObject(text, options)};
    if (format === 'csv') return {format, operation: 'statistics.describe', data: parseNumericCsvColumn(text, options)};
    throw new TypeError('قالب فایل باید JSON یا CSV باشد.');
  }

  return Object.freeze({
    DEFAULT_MAX_BYTES,
    DEFAULT_MAX_CSV_VALUES,
    normalizeDigits,
    parseJsonObject,
    parseNumericCsvColumn,
    parseImport,
  });
});
