// Turns the `params` and `result` objects of a log record into one line of text. No React, no DOM.
import type { Lang } from '../../api/types.ts';
import { formatDate, formatNumber } from '../../i18n/format.ts';
import { named, regionLabel } from '../../i18n/names.ts';

/** How a record's keys and code values are shown. Without it, everything is shown as the API sent it. */
export interface EntryNames {
  key: (key: string) => string;
  value: (key: string, value: string) => string;
}

const asSent: EntryNames = { key: (k) => k, value: (_, v) => v };

/** Names for the keys of `params` and `result`, and for the code values of metric, channel, region, status, lang, refusal reason and the dimensions asked for. Text of the record itself is not touched. */
export const entryNames = (t: Record<string, string>, lang: Lang): EntryNames => ({
  key: (k) => named(t, 'logKey', k),
  value: (k, v) =>
    k === 'metric' ? named(t, 'metric', v)
    : k === 'channel' ? named(t, 'channel', v)
    : k === 'region' ? regionLabel(v, lang)
    : k === 'status' ? named(t, 'logStatus', v)
    : k === 'lang' ? named(t, 'logLang', v)
    : k === 'reason' ? named(t, 'logReason', v)
    : k === 'clarify' ? named(t, 'logDim', v)
    : v,
});

const show = (v: unknown, lang: Lang, name: (s: string) => string): string =>
  typeof v === 'number'
    ? formatNumber(v, lang)
    : Array.isArray(v)
      ? v.map((x) => show(x, lang, name)).join(', ')
      : typeof v === 'object'
        ? JSON.stringify(v)
        : typeof v === 'string'
          ? name(v)
          : String(v);

/** `key: value` pairs joined with " · ". Null values are left out. Keys and text values are shown as the API sent them unless `names` says otherwise. */
export function formatEntries(obj: Record<string, unknown>, lang: Lang, names: EntryNames = asSent): string {
  return Object.entries(obj)
    .filter(([, v]) => v !== null && v !== undefined)
    .map(([k, v]) => `${names.key(k)}: ${show(v, lang, (s) => names.value(k, s))}`)
    .join(' · ');
}

/** `dd/mm/yyyy hh:mm` from the day and clock time written in the record's `time`; no time-zone shift. */
export const formatTime = (iso: string, lang: Lang): string => `${formatDate(iso, lang)}/${iso.slice(0, 4)} ${iso.slice(11, 16)}`;
