// Locale formatting with Intl only. Percent input is in percent units (-68.8 means -68.8%),
// as the API sends deviation_pct. Dates are ISO strings read as UTC so the day never shifts.
import type { Lang } from '../api/types';

const locales: Record<Lang, string> = { en: 'en-GB', vi: 'vi-VN' };

// The audit log shows a value exactly as recorded.
export const formatExact = (n: number, lang: Lang) => new Intl.NumberFormat(locales[lang], { maximumFractionDigits: 20 }).format(n);

// Screens: no decimals from 1,000 up (VND), one decimal below (percent, ratios).
export const formatNumber = (n: number, lang: Lang) =>
  new Intl.NumberFormat(locales[lang], { maximumFractionDigits: Math.abs(n) >= 1000 ? 0 : 1 }).format(n);

export const formatVnd = (n: number, lang: Lang) =>
  new Intl.NumberFormat(locales[lang], { style: 'currency', currency: 'VND', maximumFractionDigits: 0 }).format(n);

export const formatPercent = (pct: number, lang: Lang) =>
  new Intl.NumberFormat(locales[lang], { style: 'percent', maximumFractionDigits: 1, signDisplay: 'exceptZero' }).format(pct / 100);

const utc = (iso: string) => new Date(`${iso.slice(0, 10)}T00:00:00Z`);

// vi-VN writes a 2-digit day and month as 16-11, so the parts are joined with "/" here.
const parts = (iso: string, lang: Lang, opts: Intl.DateTimeFormatOptions) =>
  Object.fromEntries(
    new Intl.DateTimeFormat(locales[lang], { ...opts, timeZone: 'UTC' }).formatToParts(utc(iso)).map((p) => [p.type, p.value]),
  );

export function formatDate(iso: string, lang: Lang): string {
  const p = parts(iso, lang, { day: '2-digit', month: '2-digit' });
  return `${p.day}/${p.month}`;
}

export function formatBriefDate(iso: string, lang: Lang): string {
  const { weekday } = parts(iso, lang, { weekday: 'short' });
  return `${weekday} ${formatDate(iso, lang)}`;
}

// A source's `through` is a day, a month (monthly sources) or something else, which is shown as sent.
export function formatThrough(through: string, lang: Lang): string {
  if (/^\d{4}-\d{2}-\d{2}$/.test(through)) return formatDate(through, lang);
  if (/^\d{4}-\d{2}$/.test(through)) {
    const p = parts(`${through}-01`, lang, { month: '2-digit', year: 'numeric' });
    return `${p.month}/${p.year}`;
  }
  return through;
}

// Fills {name} slots in a label. A slot with no value is left as written, so a typo shows up on screen.
export const fill = (template: string, values: Record<string, string | number>) =>
  template.replace(/\{(\w+)\}/g, (slot, name: string) => (name in values ? String(values[name]) : slot));

// Labels with a plural come as `<name>One` and `<name>Other`; this picks the suffix.
export const pluralKey = (n: number, lang: Lang): 'One' | 'Other' =>
  new Intl.PluralRules(locales[lang]).select(n) === 'one' ? 'One' : 'Other';
