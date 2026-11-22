'use client';
import Link from 'next/link';
import type { AlertDetail, AlertSummary } from '../api/types';
import { fill, formatPercent } from '../i18n/format';
import { briefEn } from '../i18n/brief.en';
import { briefVi } from '../i18n/brief.vi';
import { named, scopeLine } from '../i18n/names';
import { useScreen } from '../i18n/provider';
import { Chart } from './chart/Chart';
import type { Scale } from './chart/geometry';

const enc = encodeURIComponent;

/** Fixed slots, top to bottom: metric and scope, deviation, baselines, chart, cause, action, buttons. */
export function AlertCard({
  alert,
  detail,
  scale,
}: {
  alert: AlertSummary;
  /** `loading` until the detail arrives, `failed` when it could not be loaded. */
  detail: AlertDetail | 'loading' | 'failed';
  scale: Scale | null;
}) {
  const { lang, t } = useScreen(briefEn, briefVi);
  const down = alert.deviation_pct < 0;
  const dict = t as Record<string, string>;
  const metric = named(dict, 'metric', alert.metric.key, alert.metric.label);
  const scope = scopeLine(alert.scope, lang, (code) => named(dict, 'channel', code));
  const { agree, total } = alert.baselines;
  const trend = detail !== 'loading' && detail !== 'failed' ? detail.charts.trend : null;

  return (
    <li className="card">
      <div>
        <h2 className="card-metric">{metric}</h2>
        <p className="card-scope">{scope}</p>
      </div>
      <p className={down ? 'dev drop' : 'dev rise'}>
        <svg viewBox="0 0 12 12" aria-hidden="true" focusable="false">
          <path d={down ? 'M1 2h10L6 10z' : 'M1 10h10L6 2z'} />
        </svg>
        <span className="sr">{down ? t.directionDown : t.directionUp} </span>
        <span className="dev-n">{formatPercent(alert.deviation_pct, lang)}</span>
        <span className="dev-vs">{t.vsBaseline}</span>
      </p>
      <p className="agree">
        <span className="marks" aria-hidden="true">
          {Array.from({ length: total }, (_, i) => (
            <svg key={i} viewBox="0 0 12 12" focusable="false" className={i < agree ? 'on' : 'off'}>
              <circle cx="6" cy="6" r="4.5" />
            </svg>
          ))}
        </span>
        {fill(t.baselinesAgree, { agree, total })}
      </p>
      <div className="chart">
        {trend && scale && trend.type !== 'number' ? (
          <Chart
            chart={trend}
            items={(detail as AlertDetail).baseline_items}
            scale={scale}
            deviationPct={alert.deviation_pct}
            label={metric}
          />
        ) : detail === 'failed' || trend?.type === 'number' ? (
          <p className="rt-note">{t.chartUnavailable}</p>
        ) : (
          <div className="skeleton rt-skeleton" role="status" aria-label={t.chartLoading} />
        )}
      </div>
      <div>
        <p className="label">{t.causeLabel}</p>
        <p>{alert.cause ?? <span className="muted">{t.causeNone}</span>}</p>
      </div>
      <div>
        <p className="label">{t.actionLabel}</p>
        {alert.action ? (
          <>
            <p>{alert.action.text}</p>
            <p className="muted">{fill(t.actionRecipient, { recipient: alert.action.recipient })}</p>
          </>
        ) : (
          <p className="muted">{t.actionNone}</p>
        )}
      </div>
      <div className="card-actions">
        <Link className="btn btn-solid" href={`/alert/?id=${enc(alert.id)}`} prefetch={false}>
          {t.viewExplanation}
        </Link>
        <Link className="btn" href={`/ask/?alert_id=${enc(alert.id)}`} prefetch={false}>
          {t.askFollowUp}
        </Link>
      </div>
    </li>
  );
}

export function CardSkeleton() {
  return (
    <li className="card" aria-hidden="true">
      <div className="skeleton sk-line" />
      <div className="skeleton sk-big" />
      <div className="skeleton sk-line" />
      <div className="skeleton rt-skeleton" />
      <div className="skeleton sk-line" />
      <div />
      <div className="skeleton sk-line" />
    </li>
  );
}
