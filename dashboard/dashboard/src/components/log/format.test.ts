import { test } from 'node:test';
import assert from 'node:assert/strict';
import { entryNames, formatEntries, formatTime } from './format.ts';

test('shows key and value pairs and leaves out null values', () => {
  assert.equal(formatEntries({ metric: 'sales', region: 'Hà Nội', sku: null }, 'en'), 'metric: sales · region: Hà Nội');
});

test('numbers use the locale, lists are joined, booleans are words', () => {
  assert.equal(formatEntries({ n: 1234.5 }, 'en'), 'n: 1,234.5');
  assert.equal(formatEntries({ n: 1234.5 }, 'vi'), 'n: 1.234,5');
  assert.equal(formatEntries({ clarify: ['region', 'sku'] }, 'en'), 'clarify: region, sku');
  assert.equal(formatEntries({ ok: true }, 'en'), 'ok: true');
});

test('an empty object gives an empty string', () => {
  assert.equal(formatEntries({}, 'en'), '');
});

test('time shows the day and the minute as written in the record', () => {
  assert.equal(formatTime('2026-11-16T07:00:12+07:00', 'en'), '16/11/2026 07:00');
  assert.equal(formatTime('2026-11-16T23:59:59+07:00', 'vi'), '16/11/2026 23:59');
});

const dict = {
  logKey_metric: 'Metric',
  logKey_region: 'Region',
  logKey_channel: 'Channel',
  logKey_status: 'Status',
  logKey_lang: 'Language',
  metric_sales: 'Sales value',
  channel_TT: 'Traditional trade',
  logStatus_answered: 'Answered',
  logLang_vi: 'Vietnamese',
};

test('entryNames: keys and the code values of metric, channel, region, status and lang are translated', () => {
  const params = { metric: 'sales', region: 'Đông Nam Bộ', channel: 'TT', lang: 'vi' };
  assert.equal(
    formatEntries(params, 'en', entryNames(dict, 'en')),
    'Metric: Sales value · Region: Southeast · Channel: Traditional trade · Language: Vietnamese',
  );
  assert.equal(formatEntries({ status: 'answered' }, 'en', entryNames(dict, 'en')), 'Status: Answered');
});

test('entryNames: a key or value the dictionary does not know is shown as sent; other values are left alone', () => {
  assert.equal(formatEntries({ metric: 'volume', extra: 'x', sku: 'PWD-BAG285' }, 'en', entryNames(dict, 'en')), 'Metric: volume · extra: x · sku: PWD-BAG285');
  assert.equal(formatEntries({ region: 'Atlantis' }, 'en', entryNames(dict, 'en')), 'Region: Atlantis');
});

test('entryNames: refusal reasons and the items of "Asked for" are translated, an unknown code is shown as sent', () => {
  const t = {
    ...dict,
    logKey_reason: 'Reason',
    logKey_clarify: 'Asked for',
    logReason_out_of_scope: 'Out of scope',
    logReason_weak_evidence: 'Weak evidence',
    logDim_region: 'Region',
    logDim_sku: 'Product',
    logDim_period: 'Period',
  };
  const names = entryNames(t, 'en');
  assert.equal(formatEntries({ reason: 'out_of_scope' }, 'en', names), 'Reason: Out of scope');
  assert.equal(formatEntries({ reason: 'weak_evidence' }, 'en', names), 'Reason: Weak evidence');
  assert.equal(formatEntries({ reason: 'new_reason' }, 'en', names), 'Reason: new_reason');
  assert.equal(formatEntries({ clarify: ['region', 'sku', 'period'] }, 'en', names), 'Asked for: Region, Product, Period');
  assert.equal(formatEntries({ clarify: ['region', 'colour'] }, 'en', names), 'Asked for: Region, colour');
});

test('entryNames: lists of codes are shown item by item, numbers keep the locale format', () => {
  assert.equal(formatEntries({ metric: ['sales'], n: 1234.5 }, 'vi', entryNames({ ...dict, metric_sales: 'Doanh số' }, 'vi')), 'Metric: Doanh số · n: 1.234,5');
});
