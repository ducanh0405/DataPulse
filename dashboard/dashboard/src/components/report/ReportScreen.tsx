'use client';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { createClient, pickMockBrief } from '../../api/client';
import type { AlertSummary, Report, SeriesChart } from '../../api/types';
import { config } from '../../config';
import { fill, formatPercent } from '../../i18n/format';
import { reportEn } from '../../i18n/report.en';
import { reportVi } from '../../i18n/report.vi';
import { useScreen } from '../../i18n/provider';
import { named, regionLabel, scopeLine } from '../../i18n/names';
import { useRegion } from '../../region';
import { Chart } from '../chart/Chart';
import { ErrorLines } from '../ErrorLines';
import { formatTile } from './tile';
import { recentWeeks } from './weeks';

type Load = { status: 'loading' } | { status: 'ready'; report: Report } | { status: 'error'; error: unknown };

const WEEKS = 8;
const enc = encodeURIComponent;
const none: Report = { title: '', tiles: [], alerts: [], charts: [] };

function Alert({ alert }: { alert: AlertSummary }) {
  const { lang, t } = useScreen(reportEn, reportVi);
  const down = alert.deviation_pct < 0;
  const dict = t as Record<string, string>;
  const scope = scopeLine(alert.scope, lang, (code) => named(dict, 'channel', code));
  return (
    <li className="report-alert">
      <div>
        <h3 className="report-alert-metric">{named(dict, 'metric', alert.metric.key, alert.metric.label)}</h3>
        <p className="muted">{scope}</p>
      </div>
      <div>
        <p className={down ? 'dev drop' : 'dev rise'}>
          <svg viewBox="0 0 12 12" aria-hidden="true" focusable="false">
            <path d={down ? 'M1 2h10L6 10z' : 'M1 10h10L6 2z'} />
          </svg>
          <span className="sr">{down ? t.directionDown : t.directionUp} </span>
          <span className="report-pct">{formatPercent(alert.deviation_pct, lang)}</span>
          <span className="dev-vs">{t.vsBaseline}</span>
        </p>
        <p className="muted">{fill(t.baselinesAgree, { agree: alert.baselines.agree, total: alert.baselines.total })}</p>
      </div>
      <div>
        <p className="label">{t.causeLabel}</p>
        <p>{alert.cause}</p>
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
      <Link className="btn report-noprint" href={`/alert/?id=${enc(alert.id)}`} prefetch={false}>
        {t.viewExplanation}
      </Link>
    </li>
  );
}

export function ReportScreen() {
  const { lang, t } = useScreen(reportEn, reportVi);
  const { region: topRegion } = useRegion();
  const [regions, setRegions] = useState<string[]>([]);
  const [weeks, setWeeks] = useState<string[]>([]);
  const [region, setRegion] = useState('');
  const [week, setWeek] = useState('');
  const [load, setLoad] = useState<Load>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  // The brief gives the regions with alerts (as in the top bar) and the latest complete week; the report asks for one of each.
  useEffect(() => {
    const api = createClient({ baseUrl: config.apiBase, mock: config.mock, lang, mockBrief: pickMockBrief(window.location.search, lang) });
    let current = true;
    api.getBrief().then(
      (brief) => {
        if (!current) return;
        // The mock sample is Hanoi only; with the real API the regions are those with alerts.
        const names = config.mock ? ['Hanoi'] : [...new Set(brief.alerts.map((a) => a.scope.region).filter((r): r is string => !!r))];
        const list = brief.week_start ? recentWeeks(brief.week_start, WEEKS) : [];
        setRegions(names);
        setWeeks(list);
        setRegion(names.includes(topRegion) ? topRegion : (names[0] ?? ''));
        setWeek(list[0] ?? '');
        if (!names.length || !list.length) setLoad({ status: 'ready', report: none });
      },
      (error) => current && setLoad({ status: 'error', error }),
    );
    return () => {
      current = false;
    };
    // topRegion only picks the first choice; a later change in the top bar does not reload the report.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang, attempt]);

  useEffect(() => {
    if (!region || !week) return;
    const api = createClient({ baseUrl: config.apiBase, mock: config.mock, lang });
    let current = true;
    setLoad({ status: 'loading' });
    api.createReport({ region, week }).then(
      (report) => current && setLoad({ status: 'ready', report }),
      (error) => current && setLoad({ status: 'error', error }),
    );
    return () => {
      current = false;
    };
  }, [region, week, attempt, lang]);

  const report = load.status === 'ready' ? load.report : null;
  const empty = !!report && !report.tiles.length && !report.alerts.length && !report.charts.length;
  const line = report?.charts.find((c): c is SeriesChart => c.type === 'line');
  const bars = report?.charts.find((c) => c.type === 'bar_h');

  return (
    <div className="page report-page" aria-busy={load.status === 'loading'}>
      <div className="report-head">
        <h1>{report?.title || t.titleReport}</h1>
        <div className="report-controls report-noprint">
          <label className="report-field">
            <span className="label">{t.region}</span>
            <select className="select" value={region} onChange={(e) => setRegion(e.target.value)} disabled={config.mock || !regions.length}>
              {regions.map((r) => (
                <option key={r} value={r}>
                  {regionLabel(r, lang)}
                </option>
              ))}
            </select>
            {config.mock && <span className="muted">{t.regionSampleOnly}</span>}
          </label>
          <label className="report-field">
            <span className="label">{t.weekLabel}</span>
            <select className="select" value={week} onChange={(e) => setWeek(e.target.value)} disabled={!weeks.length}>
              {weeks.map((w) => (
                <option key={w} value={w}>
                  {fill(t.weekOption, { n: Number(w.slice(6)), year: w.slice(0, 4) })}
                </option>
              ))}
            </select>
          </label>
          <button type="button" className="btn btn-solid" onClick={() => window.print()} disabled={!report || empty}>
            {t.printButton}
          </button>
        </div>
      </div>

      {load.status === 'loading' && (
        <div aria-hidden="true">
          <p className="muted">{t.loading}</p>
          <ul className="report-tiles">
            {[0, 1, 2].map((i) => (
              <li key={i} className="report-tile">
                <div className="skeleton sk-line" />
                <div className="skeleton sk-big" />
                <div className="skeleton sk-line" />
              </li>
            ))}
          </ul>
        </div>
      )}

      {load.status === 'error' && (
        <section className="notice" role="alert">
          <h2>{t.reportLoadFailed}</h2>
          <ErrorLines error={load.error} />
          <button type="button" className="btn" onClick={() => setAttempt((n) => n + 1)}>
            {t.retry}
          </button>
        </section>
      )}

      {report && empty && (
        <section className="notice">
          <h2>{regions.length ? t.reportEmpty : t.reportNoRegion}</h2>
        </section>
      )}

      {report && !empty && (
        <>
          <ul className="report-tiles">
            {report.tiles.map((tile) => {
              const v = formatTile(tile, lang);
              const dir = v.vs?.direction;
              return (
                <li key={tile.metric.key} className="report-tile">
                  <h2 className="report-tile-name">{named(t as Record<string, string>, 'metric', tile.metric.key, tile.metric.label)}</h2>
                  <p className="report-tile-value">{v.value}</p>
                  {v.vs ? (
                    <p className={dir === 'down' ? 'dev drop' : dir === 'up' ? 'dev rise' : 'dev'}>
                      {dir !== 'flat' && (
                        <>
                          <svg viewBox="0 0 12 12" aria-hidden="true" focusable="false">
                            <path d={dir === 'down' ? 'M1 2h10L6 10z' : 'M1 10h10L6 2z'} />
                          </svg>
                          <span className="sr">{dir === 'down' ? t.directionDown : t.directionUp} </span>
                        </>
                      )}
                      <span className="report-pct">{v.vs.text}</span>
                      <span className="dev-vs">{t.vsBaseline}</span>
                    </p>
                  ) : (
                    <p className="muted">{t.noBaseline}</p>
                  )}
                  <p className="muted">
                    {t.through} {v.through}
                  </p>
                </li>
              );
            })}
          </ul>

          <section className="report-panel" aria-labelledby="report-alerts-title">
            <h2 id="report-alerts-title">{t.alertsThisWeek}</h2>
            {report.alerts.length ? (
              <ul className="report-alerts">
                {report.alerts.map((a) => (
                  <Alert key={a.id} alert={a} />
                ))}
              </ul>
            ) : (
              <p className="muted">{t.noAlertsThisWeek}</p>
            )}
          </section>

          <div className="report-charts">
            <section className="report-panel">
              {line ? (
                <>
                  <h2>{line.title}</h2>
                  <Chart chart={line} />
                  <p className="muted report-legend">{t.weeklyLegend}</p>
                </>
              ) : (
                <p className="rt-note">{t.chartUnavailable}</p>
              )}
            </section>
            <section className="report-panel">
              {bars ? (
                <>
                  <h2>{bars.title}</h2>
                  <Chart chart={bars} />
                </>
              ) : (
                <p className="rt-note">{t.chartUnavailable}</p>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}
