import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fill, formatDate, formatBriefDate, formatNumber, formatPercent, formatThrough, formatVnd, pluralKey } from './format.ts';

const nbsp = '\u00a0';

test('number groups digits per locale', () => {
  assert.equal(formatNumber(3115650327, 'en'), '3,115,650,327');
  assert.equal(formatNumber(3115650327, 'vi'), '3.115.650.327');
});

test('VND has no decimals and a dong sign', () => {
  assert.equal(formatVnd(1234567, 'vi'), `1.234.567${nbsp}₫`);
  assert.equal(formatVnd(1234567, 'en'), '₫1,234,567');
});

test('percent takes percent units and always shows a sign except zero', () => {
  assert.equal(formatPercent(-68.8, 'en'), '-68.8%');
  assert.equal(formatPercent(45.6, 'en'), '+45.6%');
  assert.equal(formatPercent(0, 'en'), '0%');
  assert.equal(formatPercent(-68.8, 'vi'), '-68,8%');
});

test('date is dd/mm in both locales', () => {
  assert.equal(formatDate('2026-11-16', 'en'), '16/11');
  assert.equal(formatDate('2026-11-16', 'vi'), '16/11');
});

test('brief date adds the weekday, and a Monday stays a Monday', () => {
  assert.match(formatBriefDate('2026-11-16', 'en'), /^Mon.*16\/11$/);
  assert.match(formatBriefDate('2026-11-16', 'vi'), /^Th(ứ)? 2 16\/11$/); // the spelling depends on Node's locale data
});

test('a source date is dd/mm for days and mm/yyyy for months, else as sent', () => {
  assert.equal(formatThrough('2026-11-15', 'en'), '15/11');
  assert.equal(formatThrough('2026-09', 'en'), '09/2026');
  assert.equal(formatThrough('2026-09', 'vi'), '09/2026');
  assert.equal(formatThrough('2026-W46', 'en'), '2026-W46');
});

test('a label fills its {name} slots and leaves unknown slots alone', () => {
  assert.equal(fill('{agree}/{total} agree', { agree: 2, total: 3 }), '2/3 agree');
  assert.equal(fill('{missing} stays', {}), '{missing} stays');
});

test('plural key follows the locale: one only in English, never in Vietnamese', () => {
  assert.equal(pluralKey(1, 'en'), 'One');
  assert.equal(pluralKey(0, 'en'), 'Other');
  assert.equal(pluralKey(3, 'en'), 'Other');
  assert.equal(pluralKey(1, 'vi'), 'Other');
});

test('numbers show no decimals from 1,000 up and one decimal below', () => {
  assert.equal(formatNumber(5211217873.5, 'en'), '5,211,217,874');
  assert.equal(formatNumber(62.981, 'en'), '63');
  assert.equal(formatNumber(31.24, 'vi'), '31,2');
  assert.equal(formatNumber(-0.166113, 'en'), '-0.2');
});
