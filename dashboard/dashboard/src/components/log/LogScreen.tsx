'use client';
import { useSearchParams } from 'next/navigation';
import { LogList } from './LogList';
import { LogRecord } from './LogRecord';

/** /log/ is the list; /log/?id=<log_id> is one record. */
export function LogScreen() {
  const id = useSearchParams().get('id');
  return id ? <LogRecord id={id} /> : <LogList />;
}
