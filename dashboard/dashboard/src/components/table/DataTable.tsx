'use client';
import './table.css';
import { useMemo, useState, type ReactNode } from 'react';
import { formatNumber } from '../../i18n/format';
import { useI18n } from '../../i18n/provider';
import { nextSort, sortRows, type Cell, type Sort } from './sort';

/** A table of the API's `columns` and `rows`. Click a header to sort; the first column stays in place when the table scrolls sideways. */
export function DataTable({
  columns,
  rows,
  caption,
  renderCell,
}: {
  columns: string[];
  rows: Cell[][];
  /** Names the table for screen readers; not drawn. */
  caption?: string;
  /** Draws a cell its own way, for example as a link; the default shows numbers in the locale format and an empty cell as a dash. */
  renderCell?: (cell: Cell, col: number, row: Cell[]) => ReactNode;
}) {
  const { lang } = useI18n();
  const [sort, setSort] = useState<Sort | null>(null);
  const shown = useMemo(() => (sort ? sortRows(rows, sort.col, sort.dir, lang) : rows), [rows, sort, lang]);
  const numeric = columns.map((_, c) => rows.some((r) => r[c] !== null) && rows.every((r) => r[c] === null || typeof r[c] === 'number'));
  const draw = (cell: Cell, c: number, row: Cell[]) =>
    renderCell ? renderCell(cell, c, row) : cell === null ? '—' : typeof cell === 'number' ? formatNumber(cell, lang) : cell;

  return (
    <div className="tbl-wrap" role={caption ? 'region' : undefined} aria-label={caption} tabIndex={caption ? 0 : undefined}>
      <table className="tbl">
        <thead>
          <tr>
            {columns.map((name, c) => (
              <th
                key={c}
                scope="col"
                className={numeric[c] ? 'num' : undefined}
                aria-sort={sort?.col === c ? (sort.dir === 'asc' ? 'ascending' : 'descending') : undefined}
              >
                <button type="button" className="tbl-sort" onClick={() => setSort(nextSort(sort, c))}>
                  {name}
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {shown.map((row, r) => (
            <tr key={r}>
              {row.map((cell, c) =>
                c === 0 ? (
                  <th key={c} scope="row">
                    {draw(cell, c, row)}
                  </th>
                ) : (
                  <td key={c} className={numeric[c] ? 'num' : undefined}>
                    {draw(cell, c, row)}
                  </td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
