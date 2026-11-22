'use client';
import './chart.css';
import type { BaselineItem, SeriesChart } from '../../api/types';
import { fill, formatNumber, formatPercent } from '../../i18n/format';
import { useI18n } from '../../i18n/provider';
import { sharedScale, trendGeometry, weekLabel, type Box, type Point, type Scale } from './geometry';

// The viewBox is fixed so every card draws the same box; the SVG scales to the card width.
const W = 320;
const H = 150;
const box: Box = { width: W, height: H, left: 8, right: 16, top: 14, bottom: 24 };
const R = 8; // radius of the circle round the alert-week reading

const path = (run: Point[]) => run.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join('');

/** A line chart in plain SVG: the weeks of a metric, the baseline, the expected range and the circled alert week. Draws only what the data gives. */
export function LineChart({
  chart,
  items = [],
  scale,
  deviationPct,
  label,
}: {
  chart: SeriesChart;
  /** The baselines of the alert; they draw the expected range. */
  items?: BaselineItem[];
  /** The scale of the metric, shared by every card that shows it. Default: this chart's own values. */
  scale?: Scale;
  /** Left out, the chart shows no deviation label. */
  deviationPct?: number;
  /** What the chart is about, for the text summary. Default: the chart title. */
  label?: string;
}) {
  const { lang, t } = useI18n();
  const actual = chart.series.find((s) => s.role === 'actual');
  if (!actual) return <p className="rt-note">{t.chartUnavailable}</p>;
  const baseline = chart.series.find((s) => s.role === 'baseline');
  const expected = items.flatMap((i) => (i.expected === null ? [] : [{ value: i.expected, agrees: i.agrees }]));
  const g = trendGeometry({
    actual: actual.values,
    baseline: baseline?.values ?? null,
    expected,
    scale: scale ?? sharedScale([actual.values, baseline?.values ?? []]),
    box,
  });

  const down = (deviationPct ?? 0) < 0;
  const reading = g.reading;
  const unit = chart.unit;
  const values = { metric: label ?? chart.title, weeks: chart.categories.length, unit, deviation: deviationPct === undefined ? '' : formatPercent(deviationPct, lang) };
  const last = reading ? formatNumber(actual.values[reading.index] as number, lang) : '';
  const summary =
    deviationPct === undefined
      ? fill(t.chartSummaryPlain, { ...values, value: last })
      : expected.length
        ? fill(t.chartSummary, {
            ...values,
            value: last,
            min: formatNumber(Math.min(...expected.map((e) => e.value)), lang),
            max: formatNumber(Math.max(...expected.map((e) => e.value)), lang),
          })
        : fill(t.chartSummaryNoRange, { ...values, value: last });

  const labelIdx = [0, chart.categories.length - 1];

  return (
    <svg className="rt" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={summary}>
      {g.xs.map((x, i) => (
        <line key={i} className="rt-grid" x1={x} x2={x} y1={box.top} y2={H - box.bottom + 4} />
      ))}
      {g.band && (
        <>
          <rect className="rt-band" x={g.band.x} width={g.band.width} y={g.band.top} height={g.band.bottom - g.band.top} />
          {g.agreeBand && (
            <rect className="rt-band rt-agree" x={g.band.x} width={g.band.width} y={g.agreeBand.top} height={g.agreeBand.bottom - g.agreeBand.top} />
          )}
        </>
      )}
      {g.baseline.map((run, i) => (
        <path key={i} className="rt-baseline" d={path(run)} />
      ))}
      {g.actual.map((run, i) => (
        <path key={i} className="rt-actual" d={path(run)} />
      ))}
      {reading && (
        <>
          <circle className="rt-circle" cx={reading.cx} cy={reading.cy} r={R} pathLength={1} />
          {deviationPct !== undefined && (
            <g className={down ? 'rt-dev drop' : 'rt-dev rise'}>
              <path d={down ? `M${reading.labelX} ${reading.labelY - 7}h8l-4 7z` : `M${reading.labelX} ${reading.labelY}h8l-4 -7z`} />
              <text x={reading.labelX + 12} y={reading.labelY}>
                {formatPercent(deviationPct, lang)}
              </text>
            </g>
          )}
        </>
      )}
      {labelIdx.map((i) => (
        <text key={i} className="rt-axis" x={g.xs[i]} y={H - 6} textAnchor={i === 0 ? 'start' : 'end'}>
          {weekLabel(chart.categories[i])}
        </text>
      ))}
    </svg>
  );
}
