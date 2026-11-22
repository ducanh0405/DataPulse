// Pure geometry for the charts: data in, SVG coordinates and bar fractions out. No React, no DOM.
export interface Scale {
  min: number;
  max: number;
}

export interface Box {
  width: number;
  height: number;
  left: number;
  right: number;
  top: number;
  bottom: number;
}

export type Point = [number, number];

export interface TrendInput {
  actual: Array<number | null>;
  baseline: Array<number | null> | null;
  /** The expected value of each baseline at the alert week, as the API sent it. */
  expected: Array<{ value: number; agrees: boolean }>;
  scale: Scale;
  box: Box;
  /** Size of the deviation label and how far its right edge sits from the circle centre. */
  label?: { width: number; height: number; gap: number };
}

export interface TrendGeometry {
  xs: number[];
  /** Runs of consecutive weeks that have a value; a missing week ends a run. */
  actual: Point[][];
  baseline: Point[][];
  band: { x: number; width: number; top: number; bottom: number } | null;
  agreeBand: { top: number; bottom: number } | null;
  /** `labelX` and `labelY` are the left edge and the text baseline of the deviation label, kept clear of the lines. */
  reading: { index: number; cx: number; cy: number; labelX: number; labelY: number } | null;
}

/** The one scale a metric uses on every card: lowest to highest value of all of them. */
export function sharedScale(groups: Array<Array<number | null>>): Scale {
  const all = groups.flat().filter((v): v is number => v !== null && Number.isFinite(v));
  return { min: Math.min(...all), max: Math.max(...all) };
}

/** `2026-W46` is shown as `W46`; any other category is shown as sent. */
export function weekLabel(category: string): string {
  return /^\d{4}-W\d{2}$/.test(category) ? category.slice(5) : category;
}

/** Does the line of any run pass through the rectangle? Each segment is straight, so its ends inside the box edges decide. */
function crosses(runs: Point[][], x0: number, x1: number, y0: number, y1: number): boolean {
  return runs.some((run) =>
    run.slice(1).some(([bx, by], i) => {
      const [ax, ay] = run[i];
      if (bx < x0 || ax > x1) return false;
      const at = (x: number) => ay + ((by - ay) * (x - ax)) / (bx - ax);
      const [ya, yb] = [at(Math.max(ax, x0)), at(Math.min(bx, x1))];
      return Math.max(ya, yb) >= y0 && Math.min(ya, yb) <= y1;
    }),
  );
}

export function trendGeometry({ actual, baseline, expected, scale, box, label = { width: 52, height: 11, gap: 14 } }: TrendInput): TrendGeometry {
  const plotW = box.width - box.left - box.right;
  const plotH = box.height - box.top - box.bottom;
  const step = actual.length > 1 ? plotW / (actual.length - 1) : 0;
  const xs = actual.map((_, i) => box.left + i * step);
  const span = scale.max - scale.min;
  const y = (v: number) => box.top + (span === 0 ? plotH / 2 : ((scale.max - v) / span) * plotH);

  const runs = (values: Array<number | null>): Point[][] => {
    const out: Point[][] = [];
    values.forEach((v, i) => {
      if (v === null) return;
      if (values[i - 1] === null || i === 0) out.push([]);
      out[out.length - 1].push([xs[i], y(v)]);
    });
    return out;
  };

  const last = actual.reduce<number>((found, v, i) => (v === null ? found : i), -1);
  const alertIndex = last >= 0 ? last : actual.length - 1;
  const half = Math.min(step * 0.4, box.right);
  const range = (items: typeof expected) => ({
    top: y(Math.max(...items.map((e) => e.value))),
    bottom: y(Math.min(...items.map((e) => e.value))),
  });
  const agreeing = expected.filter((e) => e.agrees);
  const cy = last >= 0 ? y(actual[last] as number) : 0;
  const before = last > 0 && actual[last - 1] !== null ? y(actual[last - 1] as number) : cy;
  const lines = [...runs(actual), ...(baseline ? runs(baseline) : [])];
  const labelX = xs[last] - label.gap - label.width;
  const [lo, hi] = [box.top + 8, box.height - box.bottom];
  // The side away from the line into the circle first, then the other side, then further out; the first spot clear of every line wins.
  const spots = (before <= cy ? [14, -6, 28, -20] : [-6, 14, -20, 28]).map((d) => cy + d);
  const clear = spots.find((yy) => yy >= lo && yy <= hi && !crosses(lines, labelX, labelX + label.width, yy - label.height - 2, yy + 4));
  const labelY = clear ?? Math.min(Math.max(spots[0], lo), hi);

  return {
    xs,
    actual: runs(actual),
    baseline: baseline ? runs(baseline) : [],
    band: expected.length ? { x: xs[alertIndex] - half, width: half * 2, ...range(expected) } : null,
    agreeBand: agreeing.length ? range(agreeing) : null,
    reading: last >= 0 ? { index: last, cx: xs[last], cy, labelX, labelY } : null,
  };
}

/** A bar as fractions of the axis, 0 at the bottom or left edge and 1 at the top or right edge. */
export interface Span {
  from: number;
  to: number;
}

/** The axis always includes zero. */
function axis(values: number[]): (v: number) => number {
  const lo = Math.min(0, ...values);
  const span = Math.max(0, ...values) - lo || 1;
  return (v) => (v - lo) / span;
}

/** Bars from zero to each value; `zero` is where the zero line sits. A missing value has no bar. */
export function barGeometry(values: Array<number | null>): { zero: number; bars: Array<Span | null> } {
  const at = axis(values.filter((v): v is number => v !== null));
  const zero = at(0);
  return { zero, bars: values.map((v) => (v === null ? null : { from: Math.min(zero, at(v)), to: Math.max(zero, at(v)) })) };
}

export interface WaterfallBar extends Span {
  kind: 'total' | 'delta';
  /** Where the running total stands after this bar, for the dotted link to the next one. */
  level: number;
}

/** `totals` stand on zero and set the running total; `deltas` float from the running total. Both line up with the categories. */
export function waterfallGeometry(totals: Array<number | null>, deltas: Array<number | null>): Array<WaterfallBar | null> {
  let run = 0;
  const steps = totals.map((total, i) => {
    const delta = deltas[i];
    if (total !== null) {
      run = total;
      return { kind: 'total' as const, a: 0, b: total, end: run };
    }
    if (delta === null || delta === undefined) return null;
    const a = run;
    run += delta;
    return { kind: 'delta' as const, a, b: run, end: run };
  });
  const at = axis(steps.flatMap((s) => (s ? [s.a, s.b] : [])));
  return steps.map((s) => (s ? { kind: s.kind, from: Math.min(at(s.a), at(s.b)), to: Math.max(at(s.a), at(s.b)), level: at(s.end) } : null));
}
