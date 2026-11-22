import { test } from 'node:test';
import assert from 'node:assert/strict';
import type { Understood } from '../../api/types.ts';
import { chipsOf, editUnderstood } from './understood.ts';

const u: Understood = {
  metric: { key: 'sales', label: 'Doanh số' },
  period: { from: '2026-11-09', to: '2026-11-15', label: 'Tuần 46/2026' },
  compare: 'Tuần 46/2025',
  filters: { region: 'Miền Tây' },
  changed: ['region'],
};

test('the chips are the metric, each filter, the period and the comparison, in that order', () => {
  assert.deepEqual(
    chipsOf(u).map((c) => [c.field, c.text]),
    [
      ['metric', 'Doanh số'],
      ['region', 'Miền Tây'],
      ['period', 'Tuần 46/2026'],
      ['compare', 'Tuần 46/2025'],
    ],
  );
});

test('only the chips the API lists as changed are marked changed', () => {
  assert.deepEqual(
    chipsOf(u).filter((c) => c.changed).map((c) => c.field),
    ['region'],
  );
});

test('editing a filter replaces its text and marks it changed, and leaves the original alone', () => {
  const edited = editUnderstood({ ...u, changed: [] }, 'region', 'Hà Nội');
  assert.equal(edited.filters.region, 'Hà Nội');
  assert.deepEqual(edited.changed, ['region']);
  assert.equal(u.filters.region, 'Miền Tây');
});

test('editing the period or comparison replaces the shown text only', () => {
  const edited = editUnderstood(editUnderstood(u, 'period', 'Tuần 45/2026'), 'compare', 'Tuần 45/2025');
  assert.equal(edited.period.label, 'Tuần 45/2026');
  assert.equal(edited.period.from, u.period.from);
  assert.equal(edited.compare, 'Tuần 45/2025');
});

test('an empty or unchanged value is not an edit', () => {
  assert.deepEqual(editUnderstood(u, 'compare', '   '), u);
  assert.deepEqual(editUnderstood(u, 'compare', ' Tuần 46/2025 '), u);
});

test('a field is listed as changed once', () => {
  const twice = editUnderstood(editUnderstood(u, 'region', 'Hà Nội'), 'region', 'Đà Nẵng');
  assert.deepEqual(twice.changed, ['region']);
  assert.equal(twice.filters.region, 'Đà Nẵng');
});
