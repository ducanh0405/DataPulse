// What an API call can fail with, and the lines a screen shows for it. No English or Vietnamese words here:
// the words are in common.en.ts and common.vi.ts. A message the API itself sent is data and is passed on as sent.
import { fill } from '../i18n/format.ts';
import type { Common } from '../i18n/common.en.ts';

/** `network`: no response (offline, DNS, CORS, server down). `not_found`: HTTP 404. `http`: any other non-2xx status. */
export type ClientErrorCode = 'network' | 'http' | 'not_found';

export class ClientError extends Error {
  readonly code: ClientErrorCode;
  readonly status: number | null;
  /** `E-YYYYMMDD-NNNN` from the API's error body, or null. */
  readonly logId: string | null;
  /** `error.message` from the API's error body, or null when it sent none. */
  readonly apiMessage: string | null;

  constructor(
    code: ClientErrorCode,
    init: { status?: number; logId?: string | null; apiMessage?: string | null; cause?: unknown } = {},
  ) {
    super(code, { cause: init.cause });
    this.name = 'ClientError';
    this.code = code;
    this.status = init.status ?? null;
    this.logId = init.logId ?? null;
    this.apiMessage = init.apiMessage ?? null;
  }
}

export type ErrorLabels = Pick<Common, 'errNetwork' | 'errHttp' | 'errNotFound' | 'errUnknown'>;

/** The three parts of an error panel: the dictionary message, the API's own message and the log ID. */
export function errorLines(err: unknown, t: ErrorLabels) {
  if (!(err instanceof ClientError)) return { summary: t.errUnknown, apiMessage: null, logId: null };
  const summary =
    err.code === 'network' ? t.errNetwork : err.code === 'not_found' ? t.errNotFound : fill(t.errHttp, { status: err.status ?? '' });
  return { summary, apiMessage: err.apiMessage, logId: err.logId };
}
