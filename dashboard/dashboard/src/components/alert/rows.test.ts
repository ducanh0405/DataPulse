import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { BaselineItem } from '../../api/types.ts';
import { baselineRows, evidenceColumns, evidenceRows, runTime } from './rows.ts';

const items: BaselineItem[] = [
  { key: 'yoy', label: 'Cùng kỳ năm trước', expected: 4912300000, actual: 1502602400, deviation_pct: -69.4, agrees: true },
  { key: 'seasonal', label: 'Mùa vụ', expected: null, actual: 1502602400, deviation_pct: null, agrees: false },
];

test('baselineRows: one row per baseline, named from its key, in the order of the columns of the table', () => {
  const name = (key: string) => ({ yoy: 'Same period last year', seasonal: 'Seasonal' })[key] ?? key;
  assert.deepEqual(baselineRows(items, { yes: 'Yes', no: 'No' }, name), [
    ['Same period last year', 4912300000, 1502602400, -69.4, 'Yes'],
    ['Seasonal', null, 1502602400, null, 'No'],
  ]);
});

test('evidenceRows: region and channel cells are named, other cells and non-text cells are left alone', () => {
  const names = { region: (c: string) => `R:${c}`, channel: (c: string) => `C:${c}` };
  assert.deepEqual(
    evidenceRows(['date', 'region', 'channel', 'units', 'sku'], [['2026-11-09', 'Southeast', 'TT', 192, null]], names),
    [['2026-11-09', 'R:Southeast', 'C:TT', 192, null]],
  );
  assert.deepEqual(evidenceRows(['region'], [[null]], names), [[null]]);
});

test('evidenceColumns: a known column gets its label, an unknown one keeps its name', () => {
  assert.deepEqual(evidenceColumns(['date', 'extra'], { col_date: 'Date' }), ['Date', 'extra']);
});

test('runTime: date and time as the API wrote them, the offset is not applied', () => {
  assert.deepEqual(runTime('2026-11-16T07:00:12+07:00', 'en'), { date: '16/11/2026', time: '07:00' });
  assert.deepEqual(runTime('2026-11-16T07:00:12+07:00', 'vi'), { date: '16/11/2026', time: '07:00' });
});
