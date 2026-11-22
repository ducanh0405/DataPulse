'use client';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { useEffect, useMemo, useState } from 'react';
import { createClient } from '../../api/client';
import type { AlertDetail } from '../../api/types';
import { config } from '../../config';
import { alertEn } from '../../i18n/alert.en';
import { alertVi } from '../../i18n/alert.vi';
import { fill, formatNumber, formatPercent } from '../../i18n/format';
import { named, regionLabel, scopeLine } from '../../i18n/names';
import { useScreen } from '../../i18n/provider';
import { Chart } from '../chart/Chart';
import { DataTable } from '../table/DataTable';
import { ErrorLines } from '../ErrorLines';
import { LogIdLink } from '../LogIdLink';
import { baselineRows, evidenceColumns, evidenceRows, runTime } from './rows';

type Load = { status: 'loading' } | { status: 'ready'; alert: AlertDetail } | { status: 'error'; error: unknown };

export function AlertScreen() {
  const { lang, t } = useScreen(alertEn, alertVi);
  // The sample alert comes in the interface language; a language change loads it again.
  const api = useMemo(() => createClient({ baseUrl: config.apiBase, mock: config.mock, lang }), [lang]);
  const id = useSearchParams().get('id');
  const [load, setLoad] = useState<Load>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!id) return;
    let current = true;
    setLoad({ status: 'loading' });
    api.getAlert(id).then(
      (alert) => current && setLoad({ status: 'ready', alert }),
      (error) => current && setLoad({ status: 'error', error }),
    );
    return () => {
      current = false;
    };
  }, [api, id, attempt]);

  const head = <h1>{t.titleAlert}</h1>;

  if (!id) {
    return (
      <div className="page alert-screen">
        {head}
        <section className="notice">
          <h2>{t.alertNoId}</h2>
          <Link className="btn" href="/" prefetch={false}>
            {t.alertCrumb}
          </Link>
        </section>
      </div>
    );
  }

  if (load.status === 'loading') {
    return (
      <div className="page alert-screen" aria-busy="true">
        {head}
        <p className="muted">{t.loading}</p>
        <div className="skeleton alert-sk-head" aria-hidden="true" />
        <div className="alert-grid" aria-hidden="true">
          <div className="skeleton alert-sk-panel" />
          <div className="skeleton alert-sk-panel" />
        </div>
      </div>
    );
  }

  if (load.status === 'error') {
    return (
      <div className="page alert-screen">
        {head}
        <section className="notice" role="alert">
          <h2>{t.alertLoadFailed}</h2>
          <ErrorLines error={load.error} />
          <button type="button" className="btn" onClick={() => setAttempt((n) => n + 1)}>
            {t.retry}
          </button>
        </section>
      </div>
    );
  }

  const a = load.alert;
  const dict = t as Record<string, string>;
  const channel = (code: string) => named(dict, 'channel', code);
  const metric = named(dict, 'metric', a.metric.key, a.metric.label);
  const down = a.deviation_pct < 0;
  const run = runTime(a.run_at, lang);
  const { trend, breakdown } = a.charts;
  const weeks = trend.type === 'number' ? 0 : trend.categories.length;
  const unit = trend.unit;
  const evidence = evidenceRows(a.evidence.columns, a.evidence.rows, { region: (c) => regionLabel(c, lang), channel });
  const cell = (c: string | number | null, col: number) =>
    c === null ? '—' : typeof c === 'number' ? (col === 3 ? formatPercent(c, lang) : formatNumber(c, lang)) : c;

  return (
    <div className="page alert-screen">
      <nav className="muted alert-crumb" aria-label={t.alertCrumb}>
        <Link href="/" prefetch={false}>
          {t.alertCrumb}
        </Link>{' '}
        / {metric}
      </nav>
      {head}

      <section className="alert-head" aria-label={metric}>
        <div>
          <h2>{metric}</h2>
          <p className="muted">{scopeLine(a.scope, lang, channel)}</p>
        </div>
        <p className={down ? 'dev drop' : 'dev rise'}>
          <svg viewBox="0 0 12 12" aria-hidden="true" focusable="false">
            <path d={down ? 'M1 2h10L6 10z' : 'M1 10h10L6 2z'} />
          </svg>
          <span className="sr">{down ? t.directionDown : t.directionUp} </span>
          <span className="dev-n">{formatPercent(a.deviation_pct, lang)}</span>
          <span className="dev-vs">{t.vsBaseline}</span>
        </p>
        <p>{fill(t.alertBaselinesAgree, { agree: a.baselines.agree, total: a.baselines.total })}</p>
        <p className="muted">{fill(t.alertRunAt, run)}</p>
      </section>

      <div className="alert-grid">
        <section className="alert-panel" aria-labelledby="alert-trend">
          <h2 id="alert-trend">{fill(t.alertTrendTitle, { weeks })}</h2>
          <Chart chart={trend} items={a.baseline_items} deviationPct={a.deviation_pct} label={metric} />
          <p className="muted alert-legend">{t.alertChartLegend}</p>
        </section>
        <section className="alert-panel" aria-labelledby="alert-baselines">
          <h2 id="alert-baselines">{t.alertBaselinesTitle}</h2>
          <DataTable
            caption={t.alertBaselinesTitle}
            columns={[t.alertColBaseline, t.alertColExpected, t.alertColActual, t.alertColDeviation, t.alertColAgrees]}
            rows={baselineRows(a.baseline_items, { yes: t.alertYes, no: t.alertNo }, (key) => named(dict, 'baseline', key, key))}
            renderCell={cell}
          />
          <p className="muted">{fill(t.alertBaselinesUnit, { unit })}</p>
        </section>
      </div>

      <section className="alert-panel" aria-labelledby="alert-drop">
        <h2 id="alert-drop">{down ? t.alertDropTitle : t.alertRiseTitle}</h2>
        {breakdown ? <Chart chart={breakdown} /> : <p className="muted">{t.alertNoBreakdown}</p>}
      </section>

      <section className="alert-panel" aria-labelledby="alert-source">
        <div className="alert-panel-head">
          <h2 id="alert-source">{t.alertSourceTitle}</h2>
          <a className="btn" href={api.alertCsvUrl(a.id)} download>
            <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
              <path d="M12 4v11m0 0l-4-4m4 4l4-4M5 20h14" />
            </svg>
            {t.alertDownloadCsv}
          </a>
        </div>
        {evidence.length ? (
          <DataTable caption={t.alertSourceTitle} columns={evidenceColumns(a.evidence.columns, t)} rows={evidence} />
        ) : (
          <p className="muted">{t.alertNoRows}</p>
        )}
      </section>

      <section className="alert-panel alert-action" aria-labelledby="alert-action">
        <h2 id="alert-action">{t.alertActionLabel}</h2>
        {a.action ? (
          <>
            <p className="alert-action-text">{a.action.text}</p>
            <p className="muted">{fill(t.alertActionRecipient, { recipient: a.action.recipient })}</p>
          </>
        ) : (
          <p className="muted">{t.alertActionNone}</p>
        )}
      </section>

      <div className="alert-foot">
        <p className="muted">
          {t.logIdLabel}: <LogIdLink id={a.id} />
        </p>
        <Link className="btn btn-solid" href={`/ask/?alert_id=${encodeURIComponent(a.id)}`} prefetch={false}>
          {t.alertAskFollowUp}
        </Link>
      </div>
    </div>
  );
}
