"""The shapes of every API response: the contract in code (docs/api-docs/api-contract.md).

The code that makes a response returns plain dicts; these models check them and give FastAPI
the OpenAPI document. Fields the contract marks optional are optional here. Models keep fields
they do not know ("clients ignore fields they do not know"), so a new field in the code does
not break a response. Dates are `YYYY-MM-DD` strings, as in the contract.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Model(BaseModel):
    model_config = ConfigDict(extra="allow")


Number = int | float  # keeps 1650732265 an integer in the JSON


# -- shared ------------------------------------------------------------------------------------


class Metric(Model):
    key: str
    label: str


class Series(Model):
    name: str
    values: list[Number | None]
    role: Literal["actual", "baseline", "delta", "total"]


class Chart(Model):
    type: Literal["line", "bar_h", "waterfall", "number"]
    title: str
    unit: str
    categories: list[str] | None = None
    series: list[Series] | None = None
    value: Number | None = None  # `number` only
    deviation_pct: float | None = None  # `number` only


class Source(Model):
    name: str
    label: str
    through: str
    stale: bool | None = None


class Speech(Model):
    text: str
    audio_url: str


# -- status ------------------------------------------------------------------------------------


class SourceStatus(Model):
    name: str
    label: str
    cadence: Literal["daily", "weekly", "monthly"]
    through: str  # a date, an ISO week or a month, by the cadence


class Status(Model):
    run_date: str
    sources: list[SourceStatus]


# -- brief and alerts --------------------------------------------------------------------------


class Scope(Model):
    region: str | None = None
    channel: str | None = None
    sku: str | None = None
    skus: list[str] | None = None


class Baselines(Model):
    agree: int
    total: int
    agreed: list[str] | None = None


class CauseSplit(Model):
    main: Literal["outlets", "per_outlet", "price"] | None = None
    clear: bool
    outlets_share: float
    per_outlet_share: float
    price_share: float


class Action(Model):
    text: str
    recipient: str


class AlertSummary(Model):
    id: str
    metric: Metric
    scope: Scope
    deviation_pct: float
    baselines: Baselines
    cause: str | None = None
    cause_split: CauseSplit | None = None
    action: Action | None = None
    start_week: str | None = None
    week_start: str | None = None
    gap_vnd: Number | None = None
    actual: Number | None = None
    baseline: Number | None = None
    text: str | None = None


class BaselineItem(Model):
    key: Literal["yoy", "l4w", "seasonal"]
    label: str | None = None
    expected: Number | None = None
    actual: Number
    deviation_pct: float | None = None
    agrees: bool


class AlertCharts(Model):
    trend: Chart | None = None
    breakdown: Chart | None = None


class Evidence(Model):
    columns: list[str]
    rows: list[list]
    csv_url: str | None = None


class AlertDetail(AlertSummary):
    run_at: str | None = None
    baseline_items: list[BaselineItem] = Field(default_factory=list)
    charts: AlertCharts | None = None
    evidence: Evidence | None = None


class Checked(Model):
    metrics: int
    regions: int


class Brief(Model):
    run_date: str
    lang: Literal["vi", "en"] | None = None
    state: Literal["alerts", "quiet", "data_error"]
    checked: Checked | None = None  # not built: the code has no source for it
    alerts: list[AlertSummary]
    weak_signals: int
    data_error: dict | None = None
    data_notes: list[str] | None = None
    sources: list[Source] | None = None
    speech: Speech | None = None
    log_id: str
    week_start: str | None = None
    week_end: str | None = None
    recorded: list[str] | None = None
    weak_signal_ids: list[str] | None = None


# -- ask ---------------------------------------------------------------------------------------


class Understood(Model):
    metric: Metric
    period: dict  # from, to, label
    compare: str | None = None
    filters: dict[str, str] = Field(default_factory=dict)
    changed: list[str] = Field(default_factory=list)


class AskRequest(Model):
    text: str = Field(min_length=1)
    conversation_id: str | None = None
    alert_id: str | None = None
    form: Understood | None = None  # the `understood` parameters after the user edited them


class Headline(Model):
    value: Number | None = None
    unit: str
    deviation_pct: float | None = None


class Table(Model):
    columns: list[str]
    rows: list[list]


class AnswerSource(Model):
    kind: Literal["data", "doc"]
    name: str
    detail: str | None = None


class Refusal(Model):
    reason: Literal[
        "out_of_scope", "unknown_metric", "no_data", "weak_evidence", "service_unavailable"
    ]
    kind: str | None = None
    message: str
    suggestions: list[str] = Field(default_factory=list)


class Clarify(Model):
    ask_for: list[str]


class Answer(Model):
    conversation_id: str
    lang: Literal["vi", "en"] | None = None
    status: Literal["answered", "refused", "insufficient_evidence"]
    understood: Understood | None = None
    text: str
    speech: Speech | None = None
    headline: Headline | None = None
    chart: Chart | None = None
    table: Table | None = None
    sources: list[AnswerSource] = Field(default_factory=list)
    refusal: Refusal | None = None
    clarify: Clarify | None = None
    suggestions: list[str] = Field(default_factory=list)
    log_id: str


class Transcribe(Model):
    text: str
    duration_ms: int | None = None


# -- report ------------------------------------------------------------------------------------


class ReportRequest(Model):
    region: str
    week: str


class Tile(Model):
    metric: Metric
    value: Number | None = None
    unit: str
    deviation_pct: float | None = None
    through: str


class Report(Model):
    title: str
    tiles: list[Tile]
    alerts: list[AlertSummary] = Field(default_factory=list)
    charts: list[Chart] = Field(default_factory=list)


# -- logs --------------------------------------------------------------------------------------

LogType = Literal["alert", "weak_signal", "brief", "answer", "refusal", "data_error"]


class LogRecord(Model):
    log_id: str
    time: str
    type: str
    content: str
    params: dict
    result: dict
    passed_gate: bool


class LogList(Model):
    items: list[LogRecord]


# -- errors ------------------------------------------------------------------------------------


class ErrorBody(Model):
    code: Literal["invalid_request", "not_found", "service_unavailable", "internal"]
    message: str
    log_id: str | None = None


class Error(Model):
    error: ErrorBody
