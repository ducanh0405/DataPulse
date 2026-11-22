// Names for codes the API sends. Pure, no React. Region names come from app/metrics.yaml (dimensions.region).
import type { Lang, Scope } from '../api/types.ts';

export const regions: Record<string, Record<Lang, string>> = {
  HCMC: { vi: 'TP.HCM', en: 'Ho Chi Minh City' },
  Southeast: { vi: 'Đông Nam Bộ', en: 'Southeast' },
  Mekong: { vi: 'Miền Tây', en: 'Mekong Delta' },
  Central: { vi: 'Miền Trung', en: 'Central' },
  Hanoi: { vi: 'Hà Nội', en: 'Hanoi' },
  North: { vi: 'Miền Bắc (ngoài Hà Nội)', en: 'North (excluding Hanoi)' },
};

const same = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

/** The region a code, a Vietnamese name or an English name stands for, or null when the table does not know it. */
export const regionCode = (name: string): string | null =>
  Object.keys(regions).find((code) => same(code, name) || same(regions[code].vi, name) || same(regions[code].en, name)) ?? null;

/** A region in the language asked; a name the table does not know is shown as sent. */
export function regionLabel(name: string, lang: Lang): string {
  const code = regionCode(name);
  return code ? regions[code][lang] : name;
}

/** A dictionary entry named `<prefix>_<code>`; without one, the fallback (default: the code itself). */
export const named = (t: Record<string, string>, prefix: string, code: string, fallback = code): string => t[`${prefix}_${code}`] ?? fallback;

/** Where an alert is, as one line: region, channel, then the SKU (or the list of SKUs when it covers several). */
export const scopeLine = (s: Scope, lang: Lang, channel: (code: string) => string): string =>
  [s.region && regionLabel(s.region, lang), s.channel && channel(s.channel), s.sku ?? s.skus?.join(', ')].filter(Boolean).join(' · ');
