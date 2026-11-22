// Types for /api/v1 as written in docs/api-docs/api-contract.md. No runtime code here.

export type Lang = 'vi' | 'en'; // contract: Rules (language), Brief `lang`, Answer `lang` (ADR 0008)
export type Cadence = 'daily' | 'weekly' | 'monthly'; // contract: Status table
export type BriefState = 'alerts' | 'quiet' | 'data_error'; // contract: Brief `state` table
export type BaselineKey = 'yoy' | 'l4w' | 'seasonal'; // contract: AlertDetail `baseline_items[].key`
export type ChartType = 'line' | 'bar_h' | 'waterfall' | 'number'; // contract: Chart
export type SeriesRole = 'actual' | 'baseline' | 'delta' | 'total'; // contract: Chart `series`
export type AnswerStatus = 'answered' | 'refused' | 'insufficient_evidence'; // contract: Answer `status`
export type RefusalReason =
  | 'out_of_scope'
  | 'unknown_metric'
  | 'no_data'
  | 'weak_evidence'
  | 'service_unavailable'; // contract: Answer `refusal.reason`
export type LogType = 'alert' | 'weak_signal' | 'brief' | 'answer' | 'refusal' | 'data_error'; // contract: Log list `type`
export type ApiErrorCode = 'invalid_request' | 'not_found' | 'service_unavailable' | 'internal'; // contract: Errors

// contract: Brief, AlertSummary
export interface MetricRef {
  key: string;
  label: string;
}

// contract: AlertSummary `scope`
export interface Scope {
  region: string | null;
  channel: string | null;
  sku: string | null;
  skus?: string[];
}

// contract: AlertSummary `action`
export interface Action {
  text: string;
  recipient: string;
}

// contract: AlertSummary `cause_split` (ADR 0010 item 1); shares are fractions of 1
export interface CauseSplit {
  main: 'outlets' | 'per_outlet' | 'price' | null;
  clear: boolean;
  outlets_share: number;
  per_outlet_share: number;
  price_share: number;
}

// contract: AlertSummary `baselines`
export interface Baselines {
  agree: number;
  total: number;
  agreed?: BaselineKey[];
}

// contract: AlertSummary and the issue-file fields below it
export interface AlertSummary {
  id: string;
  metric: MetricRef;
  scope: Scope;
  deviation_pct: number;
  baselines: Baselines;
  cause: string | null;
  cause_split?: CauseSplit | null;
  action: Action | null;
  start_week?: string;
  week_start?: string;
  gap_vnd?: number;
  actual?: number;
  baseline?: number;
  text?: string;
}

// contract: Status
export interface StatusSource {
  name: string;
  label: string;
  cadence: Cadence;
  through: string;
}

// contract: Status
export interface Status {
  run_date: string;
  sources: StatusSource[];
}

// contract: Brief `sources`
export interface BriefSource {
  name: string;
  label: string;
  through: string;
  stale: boolean;
}

// contract: Brief `data_error`
export interface DataError {
  file: string;
  error_type: string;
  detail: string;
}

// contract: Brief `speech`, Answer `speech`
export interface Speech {
  text: string;
  audio_url: string;
}

// contract: Brief
export interface Brief {
  run_date: string;
  lang?: Lang;
  state: BriefState;
  /** Left out by the live API until the code has a source for it. */
  checked?: { metrics: number; regions: number };
  alerts: AlertSummary[];
  week_start?: string;
  week_end?: string;
  recorded?: string[];
  weak_signal_ids?: string[];
  weak_signals: number;
  data_error: DataError | null;
  data_notes?: string[];
  sources: BriefSource[];
  /** Left out by the live API: the brief is not read aloud yet. */
  speech?: Speech;
  log_id: string;
}

// contract: Chart, series chart (line, bar_h, waterfall)
export interface SeriesChart {
  type: 'line' | 'bar_h' | 'waterfall';
  title: string;
  unit: string;
  categories: string[];
  series: Array<{ name: string; values: Array<number | null>; role: SeriesRole }>;
}

// contract: Chart, `number` has `value` and no `series`
export interface NumberChart {
  type: 'number';
  title: string;
  unit: string;
  value: number;
  deviation_pct: number;
}

// contract: Chart
export type Chart = SeriesChart | NumberChart;

// contract: AlertDetail `baseline_items`
export interface BaselineItem {
  key: BaselineKey;
  label: string;
  expected: number | null;
  actual: number;
  deviation_pct: number | null;
  agrees: boolean;
}

// contract: AlertDetail `evidence`
export interface Evidence {
  columns: string[];
  rows: Array<Array<string | number | null>>;
  csv_url: string;
}

// contract: AlertDetail
export interface AlertDetail extends AlertSummary {
  run_at: string;
  baseline_items: BaselineItem[];
  charts: { trend: Chart; breakdown: Chart | null };
  evidence: Evidence;
}

// contract: AskRequest
export interface AskRequest {
  text: string;
  conversation_id: string | null;
  alert_id?: string;
  form?: Understood;
}

// contract: Answer `understood`
export interface Understood {
  metric: MetricRef;
  period: { from: string; to: string; label: string };
  compare: string;
  filters: Record<string, string>;
  changed: string[];
}

// contract: Answer `table`
export interface Table {
  columns: string[];
  rows: Array<Array<string | number | null>>;
}

// contract: Answer `sources`
export interface AnswerSource {
  kind: 'data' | 'doc';
  name: string;
  detail: string;
}

// contract: Answer `refusal`; `kind` is a value from config/refusals.yaml (ADR 0007 item 1)
export interface Refusal {
  reason: RefusalReason;
  kind?: string;
  message: string;
  suggestions: string[];
}

// contract: Answer `headline` (ADR 0010 item 4)
export interface Headline {
  value: number;
  unit: string;
  deviation_pct: number;
}

// contract: Answer
export interface Answer {
  conversation_id: string;
  lang?: Lang;
  status: AnswerStatus;
  understood: Understood | null;
  text: string;
  speech: Speech;
  headline?: Headline;
  chart: Chart | null;
  table: Table | null;
  sources: AnswerSource[];
  refusal: Refusal | null;
  clarify?: { ask_for: string[] }; // ADR 0007 item 7
  suggestions: string[];
  log_id: string;
}

// contract: Transcribe
export interface TranscribeResponse {
  text: string;
  duration_ms: number;
}

// contract: Report, request
export interface ReportRequest {
  region: string;
  week: string;
}

// contract: Report `tiles`
export interface ReportTile {
  metric: MetricRef;
  value: number;
  unit: string;
  deviation_pct: number;
  through: string;
}

// contract: Report, response
export interface Report {
  title: string;
  tiles: ReportTile[];
  alerts: AlertSummary[];
  charts: Chart[];
}

// contract: Log list
export interface LogItem {
  log_id: string;
  time: string;
  type: LogType;
  content: string;
  params: Record<string, unknown>;
  result: Record<string, unknown>;
  passed_gate: boolean;
}

// contract: Log list
export interface LogList {
  items: LogItem[];
}

// contract: Log list, query parameters of GET /logs
export interface LogQuery {
  type?: LogType;
  date?: string;
  region?: string;
  limit?: number;
}

// contract: Brief, query parameters of GET /brief
export interface BriefQuery {
  date?: string;
  region?: string;
}

// contract: Errors
export interface ApiErrorBody {
  error: { code: ApiErrorCode; message: string; log_id?: string };
}
