// Fetch client for /api/v1 (docs/api-docs/api-contract.md). No dependencies, no framework.
import { ClientError } from './error.ts';
import type {
  AlertDetail, Answer, ApiErrorBody, AskRequest, Brief, BriefQuery, Lang, LogItem,
  LogList, LogQuery, Report, ReportRequest, Status, TranscribeResponse,
} from './types';

// Mock mode only: which static fixture stands in for the API.
export type MockBrief = 'vi' | 'en' | 'quiet' | 'data_error';
export type MockAnswer = 'answered' | 'refused' | 'insufficient_evidence' | 'clarify';

// `?mock=quiet` or `?mock=data_error` in the page address picks that fixture; otherwise the interface language does.
export function pickMockBrief(search: string, lang: Lang): MockBrief {
  const v = new URLSearchParams(search).get('mock');
  return v === 'quiet' || v === 'data_error' ? v : lang;
}

export interface ClientOptions {
  /** `/api/v1` (or a full URL), or `/mock/api/v1` in mock mode. */
  baseUrl: string;
  /** Read static fixtures under baseUrl instead of calling the API. */
  mock?: boolean;
  /** Mock only: the interface language. In English the alert, report, transcription and quiet or data-error brief fixtures take `.en.json`. Default `vi`. */
  lang?: Lang;
  /** Mock only: which `brief.<variant>.json` GET /brief returns. Default `vi`. */
  mockBrief?: MockBrief;
  /** Mock only: force the fixture for POST /ask. Default: chosen from the question text. */
  mockAnswer?: MockAnswer;
}

// The server answered with a non-2xx status. The message and log ID of its error body, when it has one, are kept as data.
async function toClientError(res: Response): Promise<ClientError> {
  const body = (await res.json().catch(() => null)) as Partial<ApiErrorBody> | null;
  const e = body?.error;
  const sent = e && typeof e.message === 'string';
  return new ClientError(res.status === 404 ? 'not_found' : 'http', {
    status: res.status,
    logId: sent ? (e.log_id ?? null) : null,
    apiMessage: sent ? e.message : null,
  });
}

// Mock mode only. `/alerts/W-1` is `/alerts/W-1.json` for Vietnamese and `/alerts/W-1.en.json` for English.
const mockFileFor = (path: string, lang: Lang) => (lang === 'en' ? `${path}.en.json` : `${path}.json`);

// Mock mode only. Letters typical of Vietnamese (the Latin Extended Additional block, which holds every tone-marked letter, and ă đ ơ ư; not â ê ô alone, which French and Portuguese also use), or a few common words typed without accents. Otherwise English.
const VIETNAMESE_LETTER = /[\u1EA0-\u1EF9ăđơư]/i;
const VIETNAMESE_WORD = /\b(doanh so|thi phan|ton kho|bao nhieu|vi sao|the nao|tuan nay|thang nay|cung ky)\b/i;
export function questionLang(text: string): Lang {
  const t = text.normalize('NFC');
  return VIETNAMESE_LETTER.test(t) || VIETNAMESE_WORD.test(t) ? 'vi' : 'en';
}

function queryString(query: object | undefined): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(query ?? {})) if (v !== undefined) p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : '';
}

// Mock mode only. Question text decides the fixture: forecast or share price -> refused; "why" about share ->
// insufficient_evidence; days of cover -> clarify; anything else -> answered. `forced` wins.
export function pickMockAnswer(text: string, forced?: MockAnswer): MockAnswer {
  if (forced) return forced;
  const t = text.toLowerCase();
  if (/cổ phiếu|share price|stock price|dự báo|forecast|predict/.test(t)) return 'refused';
  if (/tồn kho|days of cover|days of stock|stock days|stock cover/.test(t)) return 'clarify';
  if (/(vì sao|tại sao|why).*(thị phần|share)/.test(t)) return 'insufficient_evidence';
  return 'answered';
}

// Mock mode only: the static log file has no query, so filter it here.
function filterLogs(list: LogList, q: LogQuery): LogList {
  const items = list.items
    .filter((i) => !q.type || i.type === q.type)
    .filter((i) => !q.date || i.time.startsWith(q.date))
    .filter((i) => !q.region || i.params.region === q.region)
    .slice(0, q.limit ?? 50);
  return { items };
}

export function createClient({ baseUrl, mock = false, lang = 'vi', mockBrief = 'vi', mockAnswer }: ClientOptions) {
  const base = baseUrl.replace(/\/+$/, '');
  const enc = encodeURIComponent;

  interface Call {
    method: 'GET' | 'POST';
    path: string;
    query?: object;
    json?: unknown;
    form?: FormData;
    /** Fixture file under baseUrl, used instead of the above in mock mode. */
    mockFile: string;
  }

  async function send<T>(c: Call): Promise<T> {
    let url = `${base}${c.path}${queryString(c.query)}`;
    const init: RequestInit = { method: c.method };
    if (c.json !== undefined) {
      init.headers = { 'content-type': 'application/json' };
      init.body = JSON.stringify(c.json);
    } else if (c.form) {
      init.body = c.form; // no content-type: the browser adds the multipart boundary
    }
    if (mock) {
      url =`${base}${c.mockFile}`; // a static server takes GET only, and ignores the query
      delete init.body;
      delete init.headers;
      init.method = 'GET';
    }
    let res: Response;
    try {
      res = await fetch(url, init);
    } catch (e) {
      throw new ClientError('network', { cause: e });
    }
    if (!res.ok) throw await toClientError(res);
    return (await res.json()) as T;
  }

  const mockLogs = () => send<LogList>({ method: 'GET', path: '/logs', mockFile: '/logs.json' });

  return {
    getStatus: () => send<Status>({ method: 'GET', path: '/status', mockFile: '/status.json' }),

    getBrief: async (q: BriefQuery = {}) => {
      // The two language fixtures are the language; quiet and data_error follow the interface language.
      const mockFile = mockBrief === 'vi' || mockBrief === 'en' ? `/brief.${mockBrief}.json` : mockFileFor(`/brief.${mockBrief}`, lang);
      const brief = await send<Brief>({ method: 'GET', path: '/brief', query: { ...q, lang }, mockFile });
      // Mock mode only: the one static brief holds every region.
      if (mock && q.region) return { ...brief, alerts: brief.alerts.filter((a) => a.scope.region === q.region) };
      return brief;
    },

    getAlert: (id: string) =>
      send<AlertDetail>({ method: 'GET', path: `/alerts/${enc(id)}`, query: { lang }, mockFile: mockFileFor(`/alerts/${enc(id)}`, lang) }),

    /** Same path in real and mock mode; the mock fixtures hold the CSV files. */
    alertCsvUrl: (id: string) => `${base}/alerts/${enc(id)}/evidence.csv`,

    ask: (req: AskRequest) =>
      send<Answer>({
        method: 'POST',
        path: '/ask',
        json: req,
        // The answer follows the language of the question (ADR 0008), so not `lang`.
        mockFile: mockFileFor(`/answers/${pickMockAnswer(req.text, mockAnswer)}`, questionLang(req.text)),
      }),

    transcribe: (audio: Blob) => {
      const form = new FormData();
      form.append('audio', audio, 'speech.wav'); // the caller converts to WAV first (components/ask/wav.ts)
      form.append('lang', lang);
      return send<TranscribeResponse>({
        method: 'POST', path: '/speech/transcribe', form, mockFile: mockFileFor('/speech/transcribe', lang),
      });
    },

    /** In mock mode this URL has no audio behind it (404); the UI must cope. */
    getSpeechUrl: (logId: string) => `${base}/speech/${enc(logId)}`,

    createReport: (req: ReportRequest) =>
      send<Report>({ method: 'POST', path: '/reports', query: { lang }, json: req, mockFile: mockFileFor('/report', lang) }),

    getLogs: async (q: LogQuery = {}) => {
      if (mock) return filterLogs(await mockLogs(), q);
      return send<LogList>({ method: 'GET', path: '/logs', query: q, mockFile: '/logs.json' });
    },

    getLog: async (logId: string) => {
      if (mock) {
        // Mock mode only: the record is one item of the static log file.
        const item = (await mockLogs()).items.find((i) => i.log_id === logId);
        if (!item) throw new ClientError('not_found', { status: 404 });
        return item;
      }
      return send<LogItem>({ method: 'GET', path: `/logs/${enc(logId)}`, mockFile: '' });
    },
  };
}

export type Client = ReturnType<typeof createClient>;
