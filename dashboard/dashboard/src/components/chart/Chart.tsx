'use client';
import './chart.css';
import type { BaselineItem, Chart as ChartData, NumberChart, SeriesChart } from '../../api/types';
import { formatNumber, formatPercent } from '../../i18n/format';
import { named } from '../../i18n/names';
import { useI18n } from '../../i18n/provider';
import { barGeometry, waterfallGeometry, type Scale } from './geometry';
import { LineChart } from './LineChart';

const pct = (n: number) => `${n * 100}%`;
const signed = (n: number, lang: 'en' | 'vi') => (n > 0 ? '+' : '') + formatNumber(n, lang);

/** Draws a chart of the API (line, horizontal bar, waterfall or single number). The extra props only matter for a line. */
export function Chart({
  chart,
  ...line
}: {
  chart: ChartData;
  items?: BaselineItem[];
  scale?: Scale;
  deviationPct?: number;
  label?: string;
}) {
  if (chart.type === 'number') return <NumberFigure chart={chart} />;
  if (chart.type === 'line') return <LineChart chart={chart} {...line} />;
  return chart.type === 'bar_h' ? <Bars chart={chart} /> : <Waterfall chart={chart} />;
}

function NumberFigure({ chart }: { chart: NumberChart }) {
  const { lang, t } = useI18n();
  const down = chart.deviation_pct < 0;
  return (
    <figure className="ch ch-number">
      <figcaption>{chart.title}</figcaption>
      <p className="ch-value">
        <span className="dev-n">{formatNumber(chart.value, lang)}</span> <span className="ch-unit">{chart.unit}</span>
      </p>
      <p className={down ? 'dev drop' : 'dev rise'}>
        <svg viewBox="0 0 12 12" aria-hidden="true" focusable="false">
          <path d={down ? 'M1 2h10L6 10z' : 'M1 10h10L6 2z'} />
        </svg>
        <span className="sr">{down ? t.directionDown : t.directionUp} </span>
        <span className="ch-pct">{formatPercent(chart.deviation_pct, lang)}</span>
        <span className="dev-vs">{t.vsBaseline}</span>
      </p>
    </figure>
  );
}

// A bar chart has one category axis and so one series; the actual one if the API marks it, else the first.
const mainSeries = (chart: SeriesChart) => chart.series.find((s) => s.role === 'actual') ?? chart.series[0];

function Bars({ chart }: { chart: SeriesChart }) {
  const { lang, t } = useI18n();
  // A category that is a channel code (TT, MT, eCommerce, OOH) is shown by its name; any other category as sent.
  const cat = (c: string) => named(t as Record<string, string>, 'channel', c);
  const values = mainSeries(chart)?.values ?? [];
  const { zero, bars } = barGeometry(values);
  const summary = `${chart.title}: ${chart.categories.map((c, i) => `${cat(c)} ${values[i] === null || values[i] === undefined ? '' : formatNumber(values[i] as number, lang)}`).join('; ')} (${chart.unit})`;
  return (
    <ol className="ch ch-bars" role="img" aria-label={summary}>
      {chart.categories.map((c, i) => (
        <li key={i}>
          <span className="ch-cat">{cat(c)}</span>
          <span className="ch-track" style={{ '--zero': pct(zero) } as React.CSSProperties}>
            {bars[i] && <span className="ch-bar" style={{ left: pct(bars[i].from), width: pct(bars[i].to - bars[i].from) }} />}
          </span>
          <span className="ch-num">{values[i] === null || values[i] === undefined ? '' : formatNumber(values[i] as number, lang)}</span>
        </li>
      ))}
    </ol>
  );
}

function Waterfall({ chart }: { chart: SeriesChart }) {
  const { lang } = useI18n();
  const total = chart.series.find((s) => s.role === 'total')?.values ?? [];
  const delta = chart.series.find((s) => s.role === 'delta')?.values ?? [];
  const pad = (v: Array<number | null>) => chart.categories.map((_, i) => v[i] ?? null);
  const [totals, deltas] = [pad(total), pad(delta)];
  const bars = waterfallGeometry(totals, deltas);
  const shown = (i: number) => (bars[i]?.kind === 'delta' ? signed(deltas[i] as number, lang) : bars[i] ? formatNumber(totals[i] as number, lang) : '');
  const summary = `${chart.title}: ${chart.categories.map((c, i) => `${c} ${shown(i)}`).join('; ')} (${chart.unit})`;
  return (
    <ol className="ch ch-wf" role="img" aria-label={summary}>
      {chart.categories.map((c, i) => {
        const b = bars[i];
        const kind = !b ? '' : b.kind === 'total' ? 'total' : (deltas[i] as number) < 0 ? 'drop' : 'rise';
        return (
          <li key={i}>
            <span className="ch-plot">
              {b && <span className={`ch-step ${kind}`} style={{ bottom: pct(b.from), height: pct(b.to - b.from) }} />}
              {b && i < chart.categories.length - 1 && <span className="ch-link" style={{ bottom: pct(b.level) }} />}
            </span>
            <span className="ch-cat">{c}</span>
            <span className="ch-num">{shown(i)}</span>
          </li>
        );
      })}
    </ol>
  );
}
