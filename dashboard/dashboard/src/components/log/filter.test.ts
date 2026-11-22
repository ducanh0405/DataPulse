import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { LogItem } from '../../api/types.ts';
import { filterLogs, inDateRange, noFilter, regionsOf } from './filter.ts';

const item = (log_id: string, time: string, type: LogItem['type'], region?: string, passed_gate = true): LogItem => ({
  log_id,
  time,
  type,
  content: '',
  params: region ? { region } : {},
  result: {},
  passed_gate,
});

const items = [
  item('a', '2026-11-15T23:59:59+07:00', 'alert', 'Hà Nội'),
  item('b', '2026-11-16T00:00:00+07:00', 'weak_signal', 'Miền Tây', false),
  item('c', '2026-11-16T09:14:40+07:00', 'refusal', undefined, false),
  item('d', '2026-11-17T07:00:00+07:00', 'answer', 'Hà Nội'),
  item('e', '2026-11-17T08:00:00+07:00', 'alert', 'Hanoi'),
];
const ids = (l: LogItem[]) => l.map((i) => i.log_id);

test('with nothing chosen every row stays, refused and gated-out rows included', () => {
  assert.deepEqual(ids(filterLogs(items, noFilter)), ['a', 'b', 'c', 'd', 'e']);
});

test('type keeps only that type', () => {
  assert.deepEqual(ids(filterLogs(items, { ...noFilter, type: 'refusal' })), ['c']);
});

test('region keeps the records of that region and those with no region', () => {
  assert.deepEqual(ids(filterLogs(items, { ...noFilter, region: 'Hanoi' })), ['a', 'c', 'd', 'e']);
});

test('a refused row with no region stays in the list when a region is chosen', () => {
  const refused = filterLogs(items, { ...noFilter, region: 'Mekong' }).find((i) => i.type === 'refusal');
  assert.equal(refused?.log_id, 'c');
});

test('date range includes both edge days', () => {
  assert.deepEqual(ids(filterLogs(items, { ...noFilter, from: '2026-11-16', to: '2026-11-16' })), ['b', 'c']);
});

test('date range with only a start or only an end is open on the other side', () => {
  assert.deepEqual(ids(filterLogs(items, { ...noFilter, from: '2026-11-17' })), ['d', 'e']);
  assert.deepEqual(ids(filterLogs(items, { ...noFilter, to: '2026-11-15' })), ['a']);
});

test('a range whose start is after its end matches nothing', () => {
  assert.equal(inDateRange('2026-11-16T09:00:00+07:00', '2026-11-17', '2026-11-15'), false);
});

test('the day is the one written in the record, not the UTC day', () => {
  // 00:00 on the 16th at +07:00 is the 15th in UTC
  assert.equal(inDateRange('2026-11-16T00:00:00+07:00', '2026-11-16', '2026-11-16'), true);
  assert.equal(inDateRange('2026-11-16T00:00:00+07:00', '', '2026-11-15'), false);
});

test('all four filters together narrow the rows', () => {
  const f = { type: 'answer' as const, from: '2026-11-16', to: '2026-11-17', region: 'Hanoi' };
  assert.deepEqual(ids(filterLogs(items, f)), ['d']);
});

test('a record of another region is still dropped when a region is chosen', () => {
  assert.equal(filterLogs(items, { ...noFilter, region: 'Hanoi' }).some((i) => i.log_id === 'b'), false);
});

test('a region matches by code, whatever name the record wrote it in', () => {
  assert.deepEqual(ids(filterLogs(items, { ...noFilter, region: 'Hà Nội' })), ['a', 'c', 'd', 'e']);
  assert.deepEqual(ids(filterLogs(items, { ...noFilter, region: 'Hanoi' })), ids(filterLogs(items, { ...noFilter, region: 'Hà Nội' })));
});

test('regionsOf lists each region once as its code, sorted by name in the language, and skips records without one', () => {
  assert.deepEqual(regionsOf(items, 'en'), ['Hanoi', 'Mekong']);
  assert.deepEqual(regionsOf([item('x', '2026-11-16T00:00:00+07:00', 'alert', 'Atlantis'), ...items], 'vi'), ['Atlantis', 'Hanoi', 'Mekong']);
});
