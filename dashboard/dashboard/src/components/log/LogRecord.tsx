'use client';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { createClient } from '../../api/client';
import type { LogItem } from '../../api/types';
import { config } from '../../config';
import { logEn } from '../../i18n/log.en';
import { logVi } from '../../i18n/log.vi';
import { useScreen } from '../../i18n/provider';
import { ErrorLines } from '../ErrorLines';
import { entryNames, formatEntries, formatTime } from './format';

type Load = { status: 'loading' } | { status: 'ready'; item: LogItem } | { status: 'error'; error: unknown };

/** One record, from GET /logs/{log_id}. */
export function LogRecord({ id }: { id: string }) {
  const { lang, t } = useScreen(logEn, logVi);
  const [load, setLoad] = useState<Load>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const api = createClient({ baseUrl: config.apiBase, mock: config.mock });
    let current = true;
    setLoad({ status: 'loading' });
    api.getLog(id).then(
      (item) => current && setLoad({ status: 'ready', item }),
      (error) => current && setLoad({ status: 'error', error }),
    );
    return () => {
      current = false;
    };
  }, [id, attempt]);

  const back = (
    <Link href="/log/" className="log-back">
      {t.backToLog}
    </Link>
  );

  if (load.status === 'loading') {
    return (
      <div className="page log" aria-busy="true">
        {back}
        <h1>{t.recordTitle}</h1>
        <p className="muted">{t.loading}</p>
      </div>
    );
  }

  if (load.status === 'error') {
    return (
      <div className="page log">
        {back}
        <h1>{t.recordTitle}</h1>
        <section className="notice" role="alert">
          <h2>{t.recordLoadFailed}</h2>
          <ErrorLines error={load.error} />
          <button type="button" className="btn" onClick={() => setAttempt((n) => n + 1)}>
            {t.retry}
          </button>
        </section>
      </div>
    );
  }

  const i = load.item;
  const names = entryNames(t as Record<string, string>, lang);
  return (
    <div className="page log">
      {back}
      <h1>{t.recordTitle}</h1>
      <dl className="log-record">
        <dt>{t.logIdLabel}</dt>
        <dd>{i.log_id}</dd>
        <dt>{t.colTime}</dt>
        <dd>{formatTime(i.time, lang)}</dd>
        <dt>{t.colType}</dt>
        <dd>{t[`type_${i.type}`]}</dd>
        <dt>{t.colContent}</dt>
        <dd>{i.content}</dd>
        <dt>{t.colParams}</dt>
        <dd>{formatEntries(i.params, lang, names) || '—'}</dd>
        <dt>{t.colResult}</dt>
        <dd>{formatEntries(i.result, lang, names) || '—'}</dd>
        <dt>{t.colGate}</dt>
        <dd>{i.passed_gate ? t.gateYes : t.gateNo}</dd>
      </dl>
    </div>
  );
}
