// Pure filters for the audit log list. No React, no DOM.
import type { Lang, LogItem, LogType } from '../../api/types.ts';
import { regionCode, regionLabel } from '../../i18n/names.ts';

/** An empty string means "all" (or, for a date, no limit on that side). Dates are `YYYY-MM-DD`. */
export interface LogFilter {
  type: LogType | '';
  from: string;
  to: string;
  region: string;
}

export const noFilter: LogFilter = { type: '', from: '', to: '', region: '' };

/** True when the record's day, as written in its `time`, lies between `from` and `to`, both days included. */
export function inDateRange(time: string, from: string, to: string): boolean {
  const day = time.slice(0, 10);
  return (!from || day >= from) && (!to || day <= to);
}

// A region is compared by its code, so "Hà Nội" and "Hanoi" are one; a name the table does not know stands for itself.
const regionOf = (i: LogItem) => (typeof i.params.region === 'string' ? (regionCode(i.params.region) ?? i.params.region) : null);

/** The rows that match every chosen filter, in their order. A row is never dropped for its result or its gate, and a row with no region (a refusal, the brief) is never hidden by a region. */
export function filterLogs(items: LogItem[], f: LogFilter): LogItem[] {
  return items.filter((i) => {
    const region = regionOf(i);
    return (!f.type || i.type === f.type) && inDateRange(i.time, f.from, f.to) && (!f.region || region === null || region === (regionCode(f.region) ?? f.region));
  });
}

/** The regions that appear in the records, each once as its code (or its own name when unknown), sorted by their name in `lang`. */
export function regionsOf(items: LogItem[], lang: Lang): string[] {
  return [...new Set(items.map(regionOf).filter((r): r is string => r !== null))].sort((a, b) =>
    regionLabel(a, lang).localeCompare(regionLabel(b, lang)),
  );
}
