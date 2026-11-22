// Pure sorting for the data table. No React, no DOM.
export type Cell = string | number | null;
export type Dir = 'asc' | 'desc';
export interface Sort {
  col: number;
  dir: Dir;
}

/** A header click: ascending, then descending, then back to the order the API sent. Another column starts again. */
export function nextSort(current: Sort | null, col: number): Sort | null {
  if (current?.col !== col) return { col, dir: 'asc' };
  return current.dir === 'asc' ? { col, dir: 'desc' } : null;
}

/** A sorted copy. Numbers by value, text by the locale's rules, empty cells last whichever way it runs, ties in their order. */
export function sortRows(rows: Cell[][], col: number, dir: Dir, locale = 'en'): Cell[][] {
  const sign = dir === 'asc' ? 1 : -1;
  const collator = new Intl.Collator(locale, { numeric: true });
  return rows
    .map((row, i) => ({ row, i }))
    .sort((a, b) => {
      const [x, y] = [a.row[col], b.row[col]];
      if (x === null || y === null) return Number(x === null) - Number(y === null) || a.i - b.i;
      const c = typeof x === 'number' && typeof y === 'number' ? x - y : collator.compare(String(x), String(y));
      return c * sign || a.i - b.i;
    })
    .map((e) => e.row);
}
