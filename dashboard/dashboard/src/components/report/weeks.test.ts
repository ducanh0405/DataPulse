import { test } from 'node:test';
import assert from 'node:assert/strict';
import { recentWeeks } from './weeks.ts';

test('the week of a Monday and the weeks before it, newest first', () => {
  assert.deepEqual(recentWeeks('2026-11-09', 3), ['2026-W46', '2026-W45', '2026-W44']);
});

test('weeks count across a year boundary by ISO rules', () => {
  // 2026-12-28 is Monday of 2026-W53; 2026-01-05 is Monday of 2026-W02, and 2025-12-29 of 2026-W01.
  assert.deepEqual(recentWeeks('2026-01-05', 3), ['2026-W02', '2026-W01', '2025-W52']);
  assert.equal(recentWeeks('2026-12-28', 1)[0], '2026-W53');
});
