'use client';
import { errorLines } from '../api/error';
import { useI18n } from '../i18n/provider';
import { LogIdLink } from './LogIdLink';

/** Inside an error panel: the message for the kind of failure, the API's own message if it sent one, and the log ID link. */
export function ErrorLines({ error }: { error: unknown }) {
  const { t } = useI18n();
  const { summary, apiMessage, logId } = errorLines(error, t);
  return (
    <>
      <p>{summary}</p>
      {apiMessage && <p className="muted">{apiMessage}</p>}
      {logId && (
        <p className="muted">
          {t.logIdLabel}: <LogIdLink id={logId} />
        </p>
      )}
    </>
  );
}
