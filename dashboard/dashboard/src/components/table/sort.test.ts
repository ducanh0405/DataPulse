import { test } from 'node:test';
import assert from 'node:assert/strict';
import { nextSort, sortRows, type Cell } from './sort.ts';

const rows: Cell[][] = [
  ['b', 10],
  ['a', null],
  ['c', 2],
  ['d', 30],
];
const col = (r: Cell[][], i: number) => r.map((x) => x[i]);

test('numbers sort by value, not as text', () => {
  assert.deepEqual(col(sortRows(rows, 1, 'asc'), 1), [2, 10, 30, null]);
  assert.deepEqual(col(sortRows(rows, 1, 'desc'), 1), [30, 10, 2, null]);
});

test('an empty cell goes last in both directions', () => {
  assert.equal(sortRows(rows, 1, 'asc').at(-1)?.[1], null);
  assert.equal(sortRows(rows, 1, 'desc').at(-1)?.[1], null);
});

test('text sorts by the locale rules, so Vietnamese accents do not push a word to the end', () => {
  const r: Cell[][] = [['Đà Nẵng'], ['Hà Nội'], ['An Giang'], ['Cần Thơ']];
  assert.deepEqual(col(sortRows(r, 0, 'asc', 'vi'), 0), ['An Giang', 'Cần Thơ', 'Đà Nẵng', 'Hà Nội']);
});

test('rows that tie keep their order, and the input is left as it was', () => {
  const r: Cell[][] = [['x', 1, 'first'], ['y', 1, 'second'], ['z', 0, 'third']];
  assert.deepEqual(col(sortRows(r, 1, 'asc'), 2), ['third', 'first', 'second']);
  assert.deepEqual(col(r, 2), ['first', 'second', 'third']);
});

test('a header click goes ascending, descending, then back to the given order; another column starts again', () => {
  assert.deepEqual(nextSort(null, 2), { col: 2, dir: 'asc' });
  assert.deepEqual(nextSort({ col: 2, dir: 'asc' }, 2), { col: 2, dir: 'desc' });
  assert.equal(nextSort({ col: 2, dir: 'desc' }, 2), null);
  assert.deepEqual(nextSort({ col: 2, dir: 'desc' }, 0), { col: 0, dir: 'asc' });
});
