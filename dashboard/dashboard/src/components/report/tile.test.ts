import { test } from 'node:test';
import assert from 'node:assert/strict';
import { formatTile } from './tile.ts';

const sales = { value: 1840000000, unit: 'VND', deviation_pct: -8, through: '2026-11-15' };

test('a fall shows a minus sign, direction down and the day it runs through', () => {
  const v = formatTile(sales, 'en');
  assert.equal(v.value, '1,840,000,000 VND');
  assert.deepEqual(v.vs, { text: '-8%', direction: 'down' });
  assert.equal(v.through, '15/11');
});

test('a rise shows a plus sign and direction up', () => {
  assert.deepEqual(formatTile({ ...sales, deviation_pct: 0.6 }, 'en').vs, { text: '+0.6%', direction: 'up' });
});

test('zero has no sign and no direction', () => {
  assert.deepEqual(formatTile({ ...sales, deviation_pct: 0 }, 'en').vs, { text: '0%', direction: 'flat' });
});

test('a change that rounds to zero is flat, not down', () => {
  assert.deepEqual(formatTile({ ...sales, deviation_pct: -0.04 }, 'en').vs, { text: '0%', direction: 'flat' });
});

test('a missing baseline gives no comparison, never a made-up zero', () => {
  assert.equal(formatTile({ value: 5, unit: '%', through: '2026-09' }, 'en').vs, null);
  assert.equal(formatTile({ ...sales, deviation_pct: null }, 'en').vs, null);
  assert.equal(formatTile({ ...sales, deviation_pct: Number.NaN }, 'en').vs, null);
});

test('a percent unit sits next to the number and the month reads month/year', () => {
  const v = formatTile({ value: 31.2, unit: '%', deviation_pct: 0.6, through: '2026-09' }, 'vi');
  assert.equal(v.value, '31,2%');
  assert.equal(v.through, '09/2026');
});
