'use client';
import { useEffect, useMemo, useState } from 'react';
import { createClient } from '../../api/client';
import type { LogItem, LogType } from '../../api/types';
import { config } from '../../config';
import { fill } from '../../i18n/format';
import { logEn } from '../../i18n/log.en';
import { logVi } from '../../i18n/log.vi';
import { regionLabel } from '../../i18n/names';
import { useScreen } from '../../i18n/provider';
import { ErrorLines } from '../ErrorLines';
import { LogIdLink } from '../LogIdLink';
import { DataTable } from '../table/DataTable';
import type { Cell } from '../table/sort';
import { filterLogs, noFilter, regionsOf, type LogFilter } from './filter';
import { entryNames, formatEntries, formatTime } from './format';

const types: LogType[] = ['alert', 'weak_signal', 'brief', 'answer', 'refusal', 'data_error'];

type Load = { status: 'loading' } | { status: 'ready'; items: LogItem[] } | { status: 'error'; error: unknown };

export function LogList() {
  const { lang, t } = useScreen(logEn, logVi);
  const [load, setLoad] = useState<Load>({ status: 'loading' });
  const [filter, setFilter] = useState<LogFilter>(noFilter);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const api = createClient({ baseUrl: config.apiBase, mock: config.mock });
    let current = true;
    setLoad({ status: 'loading' });
    // The filters run in the browser over the whole list; 500 is well above the 50 the API returns by default.
    api.getLogs({ limit: 500 }).then(
      (list) => current && setLoad({ status: 'ready', items: list.items }),
      (error) => current && setLoad({ status: 'error', error }),
    );
    return () => {
      current = false;
    };
  }, [attempt]);

  const items = load.status === 'ready' ? load.items : null;
  const regions = useMemo(() => (items ? regionsOf(items, lang) : []), [items, lang]);
  const shown = useMemo(() => (items ? filterLogs(items, filter) : []), [items, filter]);
  // Each row array is kept with its record, so a cell can show the log ID of its row.
  const { rows, byRow } = useMemo(() => {
    const byRow = new Map<Cell[], LogItem>();
    const names = entryNames(t as Record<string, string>, lang);
    const rows = shown.map((i) => {
      const row: Cell[] = [
        i.time,
        t[`type_${i.type}`],
        i.content,
        formatEntries(i.params, lang, names),
        formatEntries(i.result, lang, names),
        i.passed_gate ? t.gateYes : t.gateNo,
      ];
      byRow.set(row, i);
      return row;
    });
    return { rows, byRow };
  }, [shown, t, lang]);

  if (load.status === 'loading') {
    return (
      <div className="page log" aria-busy="true">
        <h1>{t.titleLog}</h1>
        <p className="muted">{t.loading}</p>
      </div>
    );
  }

  if (load.status === 'error') {
    return (
      <div className="page log">
        <h1>{t.titleLog}</h1>
        <section className="notice" role="alert">
          <h2>{t.logLoadFailed}</h2>
          <ErrorLines error={load.error} />
          <button type="button" className="btn" onClick={() => setAttempt((n) => n + 1)}>
            {t.retry}
          </button>
        </section>
      </div>
    );
  }

  const total = load.items.length;
  const set = (patch: Partial<LogFilter>) => setFilter((f) => ({ ...f, ...patch }));
  const filtered = Boolean(filter.type || filter.from || filter.to || filter.region);

  return (
    <div className="page log">
      <h1>{t.titleLog}</h1>
      <p className="muted">{t.logIntro}</p>

      <div className="log-filters" role="group" aria-label={t.filters}>
        <label className="log-field">
          <span>{t.filterType}</span>
          <select className="select" value={filter.type} onChange={(e) => set({ type: e.target.value as LogType | '' })}>
            <option value="">{t.typeAll}</option>
            {types.map((ty) => (
              <option key={ty} value={ty}>
                {t[`type_${ty}`]}
              </option>
            ))}
          </select>
        </label>
        <label className="log-field">
          <span>{t.filterFrom}</span>
          <input className="select" type="date" value={filter.from} max={filter.to || undefined} onChange={(e) => set({ from: e.target.value })} />
        </label>
        <label className="log-field">
          <span>{t.filterTo}</span>
          <input className="select" type="date" value={filter.to} min={filter.from || undefined} onChange={(e) => set({ to: e.target.value })} />
        </label>
        <label className="log-field">
          <span>{t.filterRegion}</span>
          <select className="select" value={filter.region} onChange={(e) => set({ region: e.target.value })}>
            <option value="">{t.allRegions}</option>
            {regions.map((r) => (
              <option key={r} value={r}>
                {regionLabel(r, lang)}
              </option>
            ))}
          </select>
        </label>
        {filtered && (
          <button type="button" className="btn" onClick={() => setFilter(noFilter)}>
            {t.clearFilters}
          </button>
        )}
      </div>

      {total === 0 ? (
        <section className="notice">
          <h2>{t.logEmpty}</h2>
        </section>
      ) : rows.length === 0 ? (
        <section className="notice" role="status">
          <h2>{t.logNoMatch}</h2>
        </section>
      ) : (
        <>
          <p className="muted" role="status">
            {fill(t.logCount, { n: rows.length, total })}
          </p>
          <div className="log-table">
            <DataTable
              caption={t.logTable}
              columns={[t.colTime, t.colType, t.colContent, t.colParams, t.colResult, t.colGate]}
              rows={rows}
              renderCell={(cell, c, row) =>
                c === 0 ? (
                  <>
                    {formatTime(String(cell), lang)}
                    <br />
                    <LogIdLink id={byRow.get(row)?.log_id ?? ''} />
                  </>
                ) : (
                  (cell ?? '—')
                )
              }
            />
          </div>
          <p className="muted log-note">{t.gateNote}</p>
        </>
      )}
    </div>
  );
}
