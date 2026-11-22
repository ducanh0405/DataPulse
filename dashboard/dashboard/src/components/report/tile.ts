// What a report tile shows, as text. Pure, so the sign and zero rules are tested. The numbers are the API's; this only formats them.
import type { Lang } from '../../api/types';
import { formatNumber, formatPercent, formatThrough } from '../../i18n/format.ts';

export interface TileInput {
  value: number;
  unit: string;
  /** Left out, null or not a number when the API has no baseline for the tile. */
  deviation_pct?: number | null;
  through: string;
}

export type Direction = 'down' | 'up' | 'flat';

export interface TileView {
  value: string;
  /** `null` when there is no baseline to compare with. */
  vs: { text: string; direction: Direction } | null;
  through: string;
}

export function formatTile(tile: TileInput, lang: Lang): TileView {
  const n = formatNumber(tile.value, lang);
  const pct = tile.deviation_pct;
  const known = typeof pct === 'number' && Number.isFinite(pct);
  // Shown at one decimal, so -0.04 reads "0%" and is flat, not down.
  const direction: Direction = !known || Math.round(pct * 10) === 0 ? 'flat' : pct < 0 ? 'down' : 'up';
  return {
    value: tile.unit === '%' ? `${n}%` : `${n} ${tile.unit}`,
    vs: known ? { text: formatPercent(pct, lang), direction } : null,
    through: formatThrough(tile.through, lang),
  };
}
