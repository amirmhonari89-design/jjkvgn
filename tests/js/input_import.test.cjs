'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const importer = require('../../web/input_import.js');

test('JSON object import returns parsed structured data', () => {
  assert.deepEqual(importer.parseJsonObject('{"expression":"x^2","order":2}'), {expression:'x^2', order:2});
});

test('JSON import rejects arrays, scalars, and malformed JSON', () => {
  assert.throws(() => importer.parseJsonObject('[1,2]'), /ریشهٔ JSON/);
  assert.throws(() => importer.parseJsonObject('null'), /ریشهٔ JSON/);
  assert.throws(() => importer.parseJsonObject('{bad}'), /JSON معتبر/);
});

test('JSON import rejects prototype-sensitive keys and excessive nesting', () => {
  assert.throws(() => importer.parseJsonObject('{"__proto__":{"polluted":true}}'), /کلید حساس/);
  assert.throws(() => importer.parseJsonObject('{"a":{"b":{"c":1}}}', {maxDepth:1}), /عمق/);
});

test('JSON import rejects non-finite and oversized structures', () => {
  assert.throws(() => importer.parseJsonObject('{"n":1e999}'), /نامتناهی/);
  assert.throws(() => importer.parseJsonObject('{"x":"123456"}', {maxStringLength:5}), /طولانی/);
  assert.throws(() => importer.parseJsonObject(' '.repeat(20), {maxBytes:10}), /حجم فایل/);
});

test('CSV numeric column supports Persian digits, optional header, and CRLF', () => {
  assert.deepEqual(importer.parseNumericCsvColumn('مقدار\r\n۱\r\n۲٫۵\r\n−۳'), {values:[1,2.5,-3]});
});

test('CSV rejects multiple columns, invalid cells, and empty data', () => {
  assert.throws(() => importer.parseNumericCsvColumn('1,2\n3,4'), /یک ستون/);
  assert.throws(() => importer.parseNumericCsvColumn('1\nNaN'), /عدد معتبر/);
  assert.throws(() => importer.parseNumericCsvColumn('value'), /هیچ مقدار/);
});

test('CSV enforces row and numeric magnitude bounds', () => {
  assert.throws(() => importer.parseNumericCsvColumn('1\n2\n3', {maxValues:2}), /بیش از 2/);
  assert.throws(() => importer.parseNumericCsvColumn('1e99'), /محدودهٔ عددی/);
});

test('format routing keeps CSV mapped to descriptive statistics', () => {
  assert.deepEqual(importer.parseImport('۱\n۲', 'csv'), {
    format:'csv', operation:'statistics.describe', data:{values:[1,2]},
  });
  assert.throws(() => importer.parseImport('{}', 'xml'), /JSON یا CSV/);
});
