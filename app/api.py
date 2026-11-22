"""The HTTP API (docs/api-docs/api-contract.md, ADR 0003, ADR 0010): base path /api/v1.

This file only maps requests to the code that already exists and the results to the shapes in
`schemas.py`; it calculates nothing. One process holds one Store, one long-lived Assistant
(conversation context lives in memory, ADR 0004) and the morning brief of each language, built
once because building writes audit records. The built dashboard (ADR 0005) is served from
"/", after the API routes.
"""

from __future__ import annotations

import logging
import tempfile
import threading
from dataclasses import replace
from datetime import date
from functools import cached_property
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, FastAPI, File, Form, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import schemas
from app.ask import language
from app.ask.assistant import Assistant, form_from_alert, form_from_understood, question_text
from app.share import audit, settings, speech
from app.share.store import Store
from app.share.tools import make_report, metric_list
from app.share.wording import label, use
from app.watch.brief import Brief, build_brief
from app.watch.detail import alert_detail, evidence_csv
from app.watch.issues import issue_file

log = logging.getLogger(__name__)
STATIC_DIR = settings.ROOT / "dashboard" / "dashboard" / "out"
# The source tables, the metric of metrics.yaml that names each, and the column that says how
# far it is loaded (for the monthly tables, the column that is a date or a "YYYY-MM").
SOURCES = (
    ("sales_daily", "sales", "date"),
    ("sellin_daily", "sell_in", "date"),
    ("penetration_monthly", "penetration", "period_end"),
    ("share_monthly", "value_share", "period"),
)
# The fields of an alert that belong to the alert detail, not to the brief.
DETAIL_FIELDS = ("baseline_items", "charts")
MAX_AUDIO = 10 * 1024 * 1024  # bytes of a recording POST /speech/transcribe accepts


class State:
    """What one process holds. Built on first use; tests build their own."""

    def __init__(
        self, store=None, log_dir: Path = audit.LOG_DIR, fill_form=None, write_down=None, speak=None
    ) -> None:
        self.log_dir = log_dir
        self._fill_form = fill_form
        self.write_down, self.speak = write_down, speak  # fakes of the speech services, in tests
        if store is not None:
            self.store = store
        self.briefs: dict[str, Brief] = {}  # language -> the brief built for the run date
        # One thread at a time reads the store, builds a brief or asks: the DuckDB connection
        # and the day's log counter are shared.
        self.lock = threading.RLock()

    @cached_property
    def store(self) -> Store:
        return Store()

    @cached_property
    def assistant(self) -> Assistant:
        return Assistant(self.store, self.log_dir, self._fill_form)

    @property
    def cfg(self) -> dict:
        return settings.config()["watch"]

    @property
    def run_date(self) -> date:
        # shortcut: the demo run date of config/demo.toml, not the last day loaded (a Sunday,
        # 2026-11-15): the brief is about the week before its run date; upgrade with a scheduler
        return self.cfg["run_date"]

    def brief(self, lang: str) -> Brief:
        with self.lock:
            if lang not in self.briefs:
                first = settings.default_language()
                if lang == first:
                    self.briefs[lang] = self._build(lang, self.log_dir)
                else:
                    self.briefs[lang] = self._same_ids(self.brief(first), lang)
            return self.briefs[lang]

    def _build(self, lang: str, log_dir: Path) -> Brief:
        return build_brief(self.store, self.run_date, self.cfg, log_dir, lang)

    def _same_ids(self, first: Brief, lang: str) -> Brief:
        """The brief in `lang` with the ids of `first`: an alert has one id in every language,
        and the audit log holds one set of records. It is built in a folder thrown away after,
        so it writes none; if its alerts are not those of `first` it is built again for real."""
        with tempfile.TemporaryDirectory() as tmp:
            other = self._build(lang, Path(tmp))
        same = [(i.region, i.channel, i.metric, i.skus) for i in first.incidents] == [
            (i.region, i.channel, i.metric, i.skus) for i in other.incidents
        ] and len(first.weak_signal_ids) == len(other.weak_signal_ids)
        if not same:
            log.warning(
                "brief in %s does not match %s: its alert ids stay its own", lang, first.lang
            )
            return self._build(lang, self.log_dir)
        return replace(
            other,
            log_id=first.log_id,
            weak_signal_ids=first.weak_signal_ids,
            incidents=tuple(
                replace(o, log_id=f.log_id)
                for f, o in zip(first.incidents, other.incidents, strict=True)
            ),
        )


state = State()


def get_brief(lang: str | None = None) -> Brief:
    """The brief of the run date in `lang` (the default language when None), built once."""
    return state.brief(lang or settings.default_language())


def find_alert(alert_id: str) -> dict | None:
    """The alert (issue-file shape, with its detail) in any brief built so far, or None."""
    for brief in list(state.briefs.values()):
        for alert in issue_file(brief)["alerts"]:
            if alert["id"] == alert_id:
                return alert
    return None


# -- errors ------------------------------------------------------------------------------------


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        self.status, self.code, self.message = status, code, message


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


async def _api_error(_: Request, e: ApiError) -> JSONResponse:
    return _error(e.status, e.code, e.message)


async def _bad_request(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    where = ".".join(str(p) for p in first["loc"][1:])
    return _error(400, "invalid_request", f"{where}: {first['msg']}" if where else first["msg"])


async def _http_error(request: Request, e: StarletteHTTPException) -> JSONResponse:
    if e.status_code == 404:
        return _error(404, "not_found", f"Not found: {request.url.path}")
    code = "invalid_request" if e.status_code < 500 else "internal"
    return _error(e.status_code, code, str(e.detail))


async def _internal(_: Request, __: Exception) -> JSONResponse:
    return _error(500, "internal", "Internal error")  # the detail goes to the server log only


# -- helpers -----------------------------------------------------------------------------------


def _region_code(name: str) -> str:
    """The region code for a code or a label in either language, any case; 400 if unknown."""
    for code, node in metric_list()["dimensions"]["region"]["members"].items():
        if name.casefold() in {code.casefold(), *(v.casefold() for v in node["label"].values())}:
            return code
    raise ApiError(400, "invalid_request", f"region: unknown region {name!r}")


def _iso_date(text: str, field: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ApiError(400, "invalid_request", f"{field}: use YYYY-MM-DD") from None


def _brief_payload(brief: Brief, region: str | None) -> dict:
    data = issue_file(brief)
    alerts = [{k: v for k, v in a.items() if k not in DETAIL_FIELDS} for a in data["alerts"]]
    notes = data["data_notes"]
    if region:
        code = _region_code(region)
        node = metric_list()["dimensions"]["region"]["members"][code]
        names = {code, *node["label"].values()}
        alerts = [a for a in alerts if a["scope"]["region"] == code]
        notes = [n for n in notes if any(x in n for x in names)]
    # `weak_signals` and its ids stay whole: a weak signal is logged by key, not by region
    return {
        **data,
        "state": "alerts" if alerts else "quiet",  # data_error is not built (ADR 0010)
        "alerts": alerts,
        "data_notes": notes,
        "data_error": None,
    }


def _regions_of(params: dict) -> set[str]:
    """The region codes a log record is about: an alert, a weak signal or an answer's form."""
    out = {params["region"]} if isinstance(params.get("region"), str) else set()
    key = params.get("key")
    if isinstance(key, list) and key:
        out.add(key[0])
    said = ((params.get("form") or {}).get("filters") or {}).get("region")
    return out | ({said} if isinstance(said, str) else set(said or []))


# -- routes ------------------------------------------------------------------------------------

router = APIRouter(prefix="/api/v1")
Language = Annotated[Literal["vi", "en"] | None, Query()]
# Every response keeps exactly the fields the code gave it: no defaults are added to them.
SHAPED = {"response_model_exclude_unset": True}


@router.get("/status", response_model=schemas.Status, **SHAPED)
def get_status() -> dict:
    sources = []
    with state.lock, use(settings.default_language()):
        for table, key, column in SOURCES:
            spec = metric_list()["metrics"][key]
            last = state.store.latest(table, column)
            through = last.isoformat() if spec["cadence"] == "daily" else str(last)[:7]
            sources.append(
                {
                    "name": table,
                    "label": label(spec),
                    "cadence": spec["cadence"],
                    "through": through,
                }
            )
    return {"run_date": state.run_date.isoformat(), "sources": sources}


@router.get("/brief", response_model=schemas.Brief, **SHAPED)
def read_brief(
    on: Annotated[str | None, Query(alias="date")] = None,
    region: str | None = None,
    lang: Language = None,  # proposal: lang query param, pending contract owner
) -> dict:
    if on is not None and _iso_date(on, "date") != state.run_date:
        raise ApiError(404, "not_found", f"No brief for {on}: the run date is {state.run_date}")
    if region:
        _region_code(region)  # a wrong name is a bad request before the brief is built
    return _brief_payload(get_brief(lang), region)


@router.post("/ask", response_model=schemas.Answer, **SHAPED)
def ask(body: schemas.AskRequest) -> dict:
    if not body.text.strip() and not body.form:  # a form is written out as the question
        raise ApiError(400, "invalid_request", "text: is empty")
    after = None
    if body.alert_id:
        alert = find_alert(body.alert_id)
        if alert is None:
            raise ApiError(404, "not_found", f"No alert {body.alert_id}")
        after = form_from_alert(alert)
    form, text = None, body.text
    if body.form:
        form = form_from_understood(body.form.model_dump())
        # The old text may name what the user just edited out, and the filter check would ask
        # back: the question is the form, written in the language the old text would be answered in.
        known = state.assistant.languages.get(body.conversation_id or "")
        with use(language.language_of(body.text, known)):
            text = question_text(form)
    # A model that is down comes back as a normal 200 refusal (reason service_unavailable), as
    # the Assistant returns it and the contract's rule on refusals says. The Errors table also
    # lists 503 for "language model down": the two conflict; the contract owner decides.
    with state.lock:
        return state.assistant.ask(text, body.conversation_id, form, after)


# proposal: lang query param, pending contract owner
@router.get("/alerts/{alert_id}", response_model=schemas.AlertDetail, **SHAPED)
def read_alert(alert_id: str, lang: Language = None) -> dict:
    lang = lang or settings.default_language()
    with state.lock:
        detail = alert_detail(get_brief(lang), alert_id, state.store, lang)
    if detail is None:
        raise ApiError(404, "not_found", f"No alert {alert_id}")
    return detail


@router.get("/alerts/{alert_id}/evidence.csv")
def read_evidence(alert_id: str) -> Response:
    lang = settings.default_language()
    with state.lock:
        detail = alert_detail(get_brief(lang), alert_id, state.store, lang)
    if detail is None:
        raise ApiError(404, "not_found", f"No alert {alert_id}")
    return Response(
        evidence_csv(detail),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{alert_id}.csv"'},
    )


# proposal: lang query param, pending contract owner
@router.post("/reports", response_model=schemas.Report, **SHAPED)
def create_report(body: schemas.ReportRequest, lang: Language = None) -> dict:
    lang = lang or settings.default_language()
    with state.lock:
        alerts = _brief_payload(get_brief(lang), None)["alerts"]
        try:
            return make_report(state.store, body.region, body.week, lang, alerts)
        except ValueError as e:
            raise ApiError(400, "invalid_request", str(e)) from e


@router.post("/speech/transcribe", response_model=schemas.Transcribe, **SHAPED)
def transcribe(
    audio: Annotated[UploadFile, File()], lang: Annotated[Literal["vi", "en"] | None, Form()] = None
) -> dict:
    data = audio.file.read(MAX_AUDIO + 1)
    if not data or len(data) > MAX_AUDIO:
        raise ApiError(400, "invalid_request", f"audio: send 1 byte to {MAX_AUDIO // 2**20} MB")
    mime_type = (audio.content_type or "application/octet-stream").split(";")[0]  # no codecs
    try:
        return speech.transcribe(data, mime_type, state.write_down)  # `lang`: not needed
    except ValueError as e:  # not a WAV, or longer than the limit
        raise ApiError(400, "invalid_request", f"audio: {e}") from e
    except speech.SpeechUnavailable as e:
        log.warning("transcribe: %s", e)  # the reason goes to the server log only
        raise ApiError(503, "service_unavailable", "Speech to text is not available") from e


@router.get("/speech/{log_id}")
async def read_speech(log_id: str) -> Response:
    try:  # reads only the speech text logged for `log_id`; the MP3 is kept in logs/speech/
        audio = await speech.audio_for(log_id, state.log_dir, state.speak)
    except speech.NoSpeech:
        raise ApiError(404, "not_found", f"No speech text for {log_id}") from None
    except speech.SpeechUnavailable as e:
        log.warning("speech %s: %s", log_id, e)
        raise ApiError(503, "service_unavailable", "Text to speech is not available") from e
    return Response(audio, media_type="audio/mpeg")


@router.get("/logs", response_model=schemas.LogList, **SHAPED)
def list_logs(
    kind: Annotated[schemas.LogType | None, Query(alias="type")] = None,
    on: Annotated[str | None, Query(alias="date")] = None,
    region: str | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
) -> dict:
    day = _iso_date(on, "date").isoformat() if on else None
    code = _region_code(region) if region else None
    items = [
        r
        for r in audit.read(state.log_dir)
        if (kind is None or r["type"] == kind)
        and (day is None or r["time"].startswith(day))
        and (code is None or code in _regions_of(r.get("params") or {}))
    ]
    return {"items": items[-limit:]}  # the latest `limit`, oldest first


@router.get("/logs/{log_id}", response_model=schemas.LogRecord, **SHAPED)
def read_log(log_id: str) -> dict:
    for record in audit.read(state.log_dir):
        if record["log_id"] == log_id:
            return record
    raise ApiError(404, "not_found", f"No log record {log_id}")


# -- the app -----------------------------------------------------------------------------------


class Dashboard(StaticFiles):
    """The built dashboard. A path under api/ that no route took is a contract 404, not a page."""

    async def get_response(self, path, scope):
        if scope["path"].startswith("/api/"):  # (`path` has the OS separators)
            raise StarletteHTTPException(404)
        return await super().get_response(path, scope)


def create_app(static_dir: Path | None = STATIC_DIR) -> FastAPI:
    app = FastAPI(title="DataPulse API", version="1")
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(RequestValidationError, _bad_request)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(Exception, _internal)
    app.include_router(router)
    voice_page = settings.ROOT / "dashboard" / "voice"  # main's stand-alone voice page
    if voice_page.is_dir():
        app.mount("/voice", StaticFiles(directory=voice_page, html=True), name="voice")
    # After the routes, so the API wins. The export uses trailing slashes (/alert/).
    if static_dir is not None and static_dir.is_dir():
        app.mount("/", Dashboard(directory=static_dir, html=True), name="dashboard")
    return app


app = create_app()
