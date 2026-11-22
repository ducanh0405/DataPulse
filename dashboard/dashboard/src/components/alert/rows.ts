// Pure helpers of the alert screen: API data in, table cells and text parts out. No React, no DOM.
import type { BaselineItem, Lang } from '../../api/types.ts';
import { formatDate } from '../../i18n/format.ts';

/** The rows of the three-baselines table: baseline (named from its key, not the API's label), expected, actual, deviation (percent units), agrees. */
export const baselineRows = (items: BaselineItem[], label: { yes: string; no: string }, name: (key: string) => string) =>
  items.map((i) => [name(i.key), i.expected, i.actual, i.deviation_pct, i.agrees ? label.yes : label.no]);

/** The source rows with the region and channel cells named; done here, not in the cell, so sorting follows what is shown. */
export const evidenceRows = (
  columns: string[],
  rows: Array<Array<string | number | null>>,
  names: { region: (code: string) => string; channel: (code: string) => string },
) =>
  rows.map((row) =>
    row.map((cell, c) => {
      const col = columns[c];
      return typeof cell === 'string' && (col === 'region' || col === 'channel') ? names[col](cell) : cell;
    }),
  );

/** The header of each source column: its label `col_<name>` when the screen has one, else the API's name. */
export const evidenceColumns = (columns: string[], labels: Record<string, string>) =>
  columns.map((c) => labels[`col_${c}`] ?? c);

/** Run date (dd/mm/yyyy) and time (hh:mm) as the API wrote them; the offset is not applied, so the clock reads as in the run. */
export const runTime = (iso: string, lang: Lang) => ({
  date: `${formatDate(iso, lang)}/${iso.slice(0, 4)}`,
  time: iso.slice(11, 16),
});
