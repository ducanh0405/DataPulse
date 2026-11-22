'use client';
import { useEffect, useMemo, useState } from 'react';
import { createClient, pickMockBrief } from '../api/client';
import type { AlertDetail, Brief } from '../api/types';
import { config } from '../config';
import { fill, formatBriefDate, pluralKey } from '../i18n/format';
import { briefEn } from '../i18n/brief.en';
import { briefVi } from '../i18n/brief.vi';
import { regionLabel } from '../i18n/names';
import { useScreen } from '../i18n/provider';
import { useRegion } from '../region';
import { AlertCard, CardSkeleton } from './AlertCard';
import { sharedScale, type Scale } from './chart/geometry';
import { ErrorLines } from './ErrorLines';
import { ListenButton } from './ListenButton';
import { LogIdLink } from './LogIdLink';

type Load = { status: 'loading' } | { status: 'ready'; brief: Brief } | { status: 'error'; error: unknown };
type Details = Record<string, AlertDetail | 'failed'>;

export function BriefScreen() {
  const { lang, t } = useScreen(briefEn, briefVi);
  const { region } = useRegion();
  const [load, setLoad] = useState<Load>({ status: 'loading' });
  const [details, setDetails] = useState<Details>({});
  const [attempt, setAttempt] = useState(0);

  // The brief first; then the detail of each of its alerts (at most three), which only the charts need.
  useEffect(() => {
    const api = createClient({ baseUrl: config.apiBase, mock: config.mock, lang, mockBrief: pickMockBrief(window.location.search, lang) });
    let current = true;
    setLoad({ status: 'loading' });
    setDetails({});
    api.getBrief(region ? { region } : {}).then(
      (brief) => {
        if (!current) return;
        setLoad({ status: 'ready', brief });
        brief.alerts.forEach((a) =>
          api.getAlert(a.id).then(
            (d) => current && setDetails((prev) => ({ ...prev, [a.id]: d })),
            () => current && setDetails((prev) => ({ ...prev, [a.id]: 'failed' })),
          ),
        );
      },
      (error) => current && setLoad({ status: 'error', error }),
    );
    return () => {
      current = false;
    };
  }, [lang, region, attempt]);

  const brief = load.status === 'ready' ? load.brief : null;
  // Own region first (the API already filters by region; this keeps the order right if it ever does not).
  const alerts = useMemo(
    () => (brief ? [...brief.alerts].sort((a, b) => Number(b.scope.region === region) - Number(a.scope.region === region) || 0) : []),
    [brief, region],
  );
  // One scale per metric, drawn from every alert of that metric, and only once all their details are in.
  const scales = useMemo(() => {
    const out: Record<string, Scale> = {};
    if (!alerts.every((a) => details[a.id])) return out;
    for (const key of new Set(alerts.map((a) => a.metric.key))) {
      const groups = alerts.filter((a) => a.metric.key === key).flatMap((a) => {
        const d = details[a.id];
        if (d === 'failed' || d.charts.trend.type === 'number') return [];
        return [d.charts.trend.series.flatMap((s) => s.values), d.baseline_items.map((b) => b.expected)];
      });
      if (groups.length) out[key] = sharedScale(groups);
    }
    return out;
  }, [alerts, details]);

  if (load.status === 'loading') {
    return (
      <div className="page brief" aria-busy="true">
        <h1>{t.titleBrief}</h1>
        <p className="muted">{t.loading}</p>
        <ul className="cards" aria-hidden="true">
          {[0, 1, 2].map((i) => (
            <CardSkeleton key={i} />
          ))}
        </ul>
      </div>
    );
  }

  if (load.status === 'error') {
    return (
      <div className="page brief">
        <h1>{t.titleBrief}</h1>
        <section className="notice" role="alert">
          <h2>{t.briefLoadFailed}</h2>
          <ErrorLines error={load.error} />
          <button type="button" className="btn" onClick={() => setAttempt((n) => n + 1)}>
            {t.retry}
          </button>
        </section>
      </div>
    );
  }

  const b = load.brief;
  const n = (key: 'alertCount' | 'metrics' | 'regions' | 'weakSignals', count: number) =>
    fill(t[`${key}${pluralKey(count, lang)}`], { n: count });
  // The live API leaves `checked` out until it has a source for it; the line is then not shown.
  const checked = b.checked
    ? `${fill(t.checkedLine, { metrics: n('metrics', b.checked.metrics), regions: n('regions', b.checked.regions) })}. `
    : '';
  const date = formatBriefDate(b.run_date, lang);

  if (b.state === 'data_error' && b.data_error) {
    const de = b.data_error;
    return (
      <div className="page brief">
        <h1>{t.titleBrief}</h1>
        <section className="notice">
          <span className="tag">{t.dataError}</span>
          <h2>{t.dataErrorTitle}</h2>
          <p>
            {t.fileLabel}: {de.file}
          </p>
          <p>
            {t.errorLabel}: {de.detail}
          </p>
          <p className="muted">{t.noAlertsCreated}</p>
          <details>
            <summary>{t.errorDetails}</summary>
            <dl>
              <dt>{t.fileLabel}</dt>
              <dd>{de.file}</dd>
              <dt>{t.errorTypeLabel}</dt>
              <dd>{de.error_type}</dd>
              <dt>{t.errorLabel}</dt>
              <dd>{de.detail}</dd>
              <dt>{t.logIdLabel}</dt>
              <dd>
                <LogIdLink id={b.log_id} />
              </dd>
            </dl>
          </details>
        </section>
      </div>
    );
  }

  return (
    <div className="page brief">
      <div className="brief-head">
        <div>
          <h1>{fill(t.briefHeading, { date, alerts: n('alertCount', alerts.length) })}</h1>
          <p className="muted">
            {checked}{b.data_error ? t.dataError : t.noDataErrors}.
          </p>
        </div>
        {b.speech && <ListenButton url={b.speech.audio_url} />}
      </div>

      {alerts.length === 0 ? (
        <section className="notice">
          <h2>{region ? fill(t.noAlertsInRegion, { region: regionLabel(region, lang) }) : t.quietTitle}</h2>
        </section>
      ) : (
        <ul className="cards">
          {alerts.map((a) => (
            <AlertCard key={a.id} alert={a} detail={details[a.id] ?? 'loading'} scale={scales[a.metric.key] ?? null} />
          ))}
        </ul>
      )}

      {b.data_notes && b.data_notes.length > 0 && (
        <section className="data-notes" aria-labelledby="data-notes-title">
          <h2 id="data-notes-title" className="label">
            {t.dataNotesTitle}
          </h2>
          <ul>
            {b.data_notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </section>
      )}

      {b.weak_signals > 0 && <p className="weak">{n('weakSignals', b.weak_signals)}</p>}
      {alerts.length > 0 && <p className="muted legend">{t.chartLegend}</p>}
    </div>
  );
}
