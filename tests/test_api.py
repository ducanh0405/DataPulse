"""The HTTP API (docs/api-docs/api-contract.md): routes, error shape, the dashboard mount.

No network and no key: the model is a fake `fill_form`. Logs go to a temporary folder. The
data is the synthetic data in data/raw, so the demo run date 2026-11-16 gives the brief of
the contract.
"""

from __future__ import annotations

import logging
import shutil
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app import api, schemas
from app.share import audit, llm, speech
from tests.test_tools import RAW

pytestmark = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/gendata.py",
)

ASKED: list[str] = []  # the questions the fake model was given


def fake_fill(instructions, question, schema):
    ASKED.append(question)
    return {"kind": "answer", "metric": "sales", "period": "last_week"}


def down(*_):
    raise llm.LLMUnavailable("no model in the tests")


def never(*_):
    raise AssertionError("the model must not be called")


@pytest.fixture(scope="module")
def log_dir(tmp_path_factory):
    return tmp_path_factory.mktemp("logs")


@pytest.fixture(scope="module")
def client(log_dir):
    from app.share.store import Store

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(api, "state", api.State(Store(), log_dir, fake_fill))
        yield TestClient(api.app)


def error_of(r, status: int, code: str) -> dict:
    assert r.status_code == status
    body = r.json()
    assert set(body) == {"error"} and body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]
    return body["error"]


# -- status ---------------------------------------------------------------------------------


def test_status_lists_each_source_with_its_cadence_and_last_period(client):
    r = client.get("/api/v1/status")
    assert r.status_code == 200
    body = schemas.Status.model_validate(r.json())
    assert body.run_date == "2026-11-16"
    by_name = {s.name: s for s in body.sources}
    assert set(by_name) == {"sales_daily", "sellin_daily", "penetration_monthly", "share_monthly"}
    assert (by_name["sales_daily"].cadence, by_name["sales_daily"].through) == (
        "daily",
        "2026-11-15",
    )
    assert (by_name["share_monthly"].cadence, by_name["share_monthly"].through) == (
        "monthly",
        "2026-09",
    )
    assert by_name["penetration_monthly"].through == "2026-09"


# -- brief ----------------------------------------------------------------------------------


def test_brief_has_the_contract_shape_in_the_default_language(client):
    r = client.get("/api/v1/brief")
    assert r.status_code == 200
    body = r.json()
    schemas.Brief.model_validate(body)
    assert body["run_date"] == "2026-11-16" and body["lang"] == "vi"
    assert body["state"] == "alerts" and len(body["alerts"]) == 3
    assert body["log_id"].startswith("B-") and body["data_error"] is None
    alert = body["alerts"][0]
    assert alert["id"].startswith("W-") and alert["metric"]["label"] == "Doanh số"
    assert {"scope", "deviation_pct", "baselines", "cause", "action"} <= set(alert)
    assert "charts" not in alert and "baseline_items" not in alert  # those are the detail


def test_brief_in_english_changes_only_the_words(client):
    vi = client.get("/api/v1/brief", params={"lang": "vi"}).json()
    en = client.get("/api/v1/brief", params={"lang": "en"}).json()
    assert en["lang"] == "en" and en["alerts"][0]["metric"]["label"] == "Sales value"
    assert [a["deviation_pct"] for a in en["alerts"]] == [a["deviation_pct"] for a in vi["alerts"]]


def test_brief_is_built_once_per_language_and_process(client, log_dir):
    first = client.get("/api/v1/brief", params={"lang": "en"}).json()
    written = len(audit.read(log_dir))
    again = client.get("/api/v1/brief", params={"lang": "en"}).json()
    assert again["log_id"] == first["log_id"] and len(audit.read(log_dir)) == written
    assert api.get_brief("en") is api.get_brief("en")


def test_brief_region_filter_keeps_that_regions_alerts(client):
    body = client.get("/api/v1/brief", params={"region": "hanoi"}).json()
    assert [a["scope"]["region"] for a in body["alerts"]] == ["Hanoi"]
    assert body["state"] == "alerts"
    by_label = client.get("/api/v1/brief", params={"region": "Hà Nội"}).json()
    assert [a["id"] for a in by_label["alerts"]] == [a["id"] for a in body["alerts"]]


def test_brief_region_with_no_alert_is_quiet(client):
    body = client.get("/api/v1/brief", params={"region": "Central"}).json()
    assert body["alerts"] == [] and body["state"] == "quiet"


def test_brief_refuses_what_it_cannot_serve(client):
    error_of(client.get("/api/v1/brief", params={"lang": "de"}), 400, "invalid_request")
    error_of(client.get("/api/v1/brief", params={"date": "16/11"}), 400, "invalid_request")
    error_of(client.get("/api/v1/brief", params={"region": "Atlantis"}), 400, "invalid_request")
    error_of(client.get("/api/v1/brief", params={"date": "2026-11-01"}), 404, "not_found")
    assert client.get("/api/v1/brief", params={"date": "2026-11-16"}).status_code == 200


@pytest.fixture
def fresh(tmp_path, monkeypatch):
    """A State of its own, with its own log folder, so the audit log can be counted."""
    from app.share.store import Store

    monkeypatch.setattr(api, "state", api.State(Store(), tmp_path, fake_fill))
    return tmp_path


def ids_of(brief: dict) -> list[str]:
    return [a["id"] for a in brief["alerts"]]


def test_an_alert_has_the_same_id_in_both_languages_and_the_log_holds_one_set(fresh):
    web = TestClient(api.app)
    en = web.get("/api/v1/brief", params={"lang": "en"}).json()  # the other language, first
    vi = web.get("/api/v1/brief", params={"lang": "vi"}).json()
    assert len(ids_of(vi)) == 3 and ids_of(en) == ids_of(vi)
    assert en["log_id"] == vi["log_id"] and en["weak_signal_ids"] == vi["weak_signal_ids"]
    assert en["alerts"][0]["metric"]["label"] != vi["alerts"][0]["metric"]["label"]
    kinds = [r["type"] for r in audit.read(fresh)]
    assert kinds.count("brief") == 1 and kinds.count("alert") == 3
    assert kinds.count("weak_signal") == vi["weak_signals"]
    assert {r["log_id"] for r in audit.read(fresh)} >= {*ids_of(vi), *vi["weak_signal_ids"]}


def test_ids_stay_apart_and_a_warning_is_logged_when_the_languages_disagree(
    fresh, monkeypatch, caplog
):
    real = api.build_brief

    def other_is_short(store, run_date, cfg, log_dir, lang):
        brief = real(store, run_date, cfg, log_dir, lang)
        return replace(brief, incidents=brief.incidents[:2]) if lang == "en" else brief

    monkeypatch.setattr(api, "build_brief", other_is_short)
    web = TestClient(api.app)
    vi = web.get("/api/v1/brief", params={"lang": "vi"}).json()
    with caplog.at_level(logging.WARNING, logger="app.api"):
        en = web.get("/api/v1/brief", params={"lang": "en"}).json()
    assert "alert ids" in caplog.text
    assert set(ids_of(en)).isdisjoint(ids_of(vi))
    assert set(ids_of(en)) <= {r["log_id"] for r in audit.read(fresh)}  # each is in the log


# -- ask ------------------------------------------------------------------------------------


def test_ask_answers_and_keeps_the_conversation(client):
    r = client.post("/api/v1/ask", json={"text": "doanh số tuần rồi", "conversation_id": None})
    assert r.status_code == 200
    first = r.json()
    schemas.Answer.model_validate(first)
    assert first["status"] == "answered" and first["log_id"].startswith("A-")
    assert first["headline"]["value"] == first["chart"]["value"]  # computed from the chart
    again = client.post(
        "/api/v1/ask",
        json={"text": "còn tuần trước nữa?", "conversation_id": first["conversation_id"]},
    ).json()
    assert again["conversation_id"] == first["conversation_id"]


def test_ask_when_the_model_is_down_is_a_normal_refusal(client, monkeypatch):
    monkeypatch.setattr(api.state.assistant, "fill_form", down)
    r = client.post("/api/v1/ask", json={"text": "doanh số tuần rồi"})
    assert r.status_code == 200  # not 503: see the conflict noted in api.py
    body = r.json()
    assert body["status"] == "refused" and body["refusal"]["reason"] == "service_unavailable"
    schemas.Answer.model_validate(body)


def test_ask_needs_text(client):
    error_of(client.post("/api/v1/ask", json={}), 400, "invalid_request")
    error_of(client.post("/api/v1/ask", json={"text": ""}), 400, "invalid_request")


def test_ask_from_an_alert_starts_with_that_alerts_scope(client, monkeypatch):
    alert = client.get("/api/v1/brief").json()["alerts"][2]  # Hanoi MT, one SKU
    ASKED.clear()
    monkeypatch.setattr(api.state.assistant, "fill_form", fake_fill)
    r = client.post("/api/v1/ask", json={"text": "vì sao?", "alert_id": alert["id"]})
    assert r.status_code == 200
    previous = ASKED[-1]
    assert "Lượt trước" in previous and "Hanoi" in previous and "2026-11-09" in previous
    assert alert["scope"]["sku"] in previous


def test_ask_from_an_unknown_alert_is_not_found(client):
    error_of(
        client.post("/api/v1/ask", json={"text": "vì sao?", "alert_id": "W-20200101-0001"}),
        404,
        "not_found",
    )


def test_ask_with_an_edited_form_skips_the_model(client, monkeypatch):
    first = client.post("/api/v1/ask", json={"text": "doanh số tuần rồi"}).json()
    form = {**first["understood"], "filters": {"region": "Hà Nội"}}
    monkeypatch.setattr(api.state.assistant, "fill_form", never)
    r = client.post("/api/v1/ask", json={"text": "doanh số", "form": form})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "answered"
    assert body["understood"]["filters"] == {"region": "Hà Nội"}
    assert body["understood"]["period"]["from"] == first["understood"]["period"]["from"]


def test_ask_with_an_edited_form_asks_the_form_not_the_old_text(client, monkeypatch):
    """The old text names a channel the user's edit left out: it must not ask back."""
    first = client.post("/api/v1/ask", json={"text": "doanh số tuần rồi"}).json()
    form = {**first["understood"], "filters": {"region": "Hà Nội"}}
    monkeypatch.setattr(api.state.assistant, "fill_form", never)
    r = client.post(
        "/api/v1/ask",
        json={
            "text": "doanh số kênh hiện đại tuần rồi",
            "form": form,
            "conversation_id": first["conversation_id"],
        },
    )
    body = r.json()
    assert body["status"] == "answered" and not body.get("clarify")
    assert body["understood"]["filters"] == {"region": "Hà Nội"}


# -- logs -----------------------------------------------------------------------------------


def test_logs_list_has_the_contract_fields(client):
    client.get("/api/v1/brief")
    r = client.get("/api/v1/logs")
    assert r.status_code == 200
    items = schemas.LogList.model_validate(r.json()).items
    assert 0 < len(items) <= 50
    assert {"log_id", "time", "type", "content", "params", "result", "passed_gate"} <= set(
        r.json()["items"][0]
    )


def test_logs_filter_by_type_date_region_and_limit(client):
    only = client.get("/api/v1/logs", params={"type": "brief"}).json()["items"]
    assert only and {i["type"] for i in only} == {"brief"}
    assert len(client.get("/api/v1/logs", params={"limit": 1}).json()["items"]) == 1
    today = audit.now().date().isoformat()
    on_day = client.get("/api/v1/logs", params={"date": today, "limit": 500}).json()["items"]
    assert on_day and all(i["time"].startswith(today) for i in on_day)
    assert client.get("/api/v1/logs", params={"date": "2020-01-01"}).json() == {"items": []}
    hanoi = client.get("/api/v1/logs", params={"type": "alert", "region": "Hanoi"}).json()["items"]
    assert hanoi and all(i["params"]["region"] == "Hanoi" for i in hanoi)
    error_of(client.get("/api/v1/logs", params={"type": "gossip"}), 400, "invalid_request")
    error_of(client.get("/api/v1/logs", params={"date": "yesterday"}), 400, "invalid_request")
    error_of(client.get("/api/v1/logs", params={"limit": 0}), 400, "invalid_request")


def test_one_log_record_is_the_same_item_as_in_the_list(client):
    item = client.get("/api/v1/logs", params={"type": "brief", "limit": 1}).json()["items"][0]
    r = client.get(f"/api/v1/logs/{item['log_id']}")
    assert r.status_code == 200 and r.json() == item


def test_unknown_log_is_the_contract_error(client):
    error = error_of(client.get("/api/v1/logs/A-20200101-0001"), 404, "not_found")
    assert "A-20200101-0001" in error["message"]


# -- alert detail and evidence --------------------------------------------------------------


def first_alert_id(client) -> str:
    return client.get("/api/v1/brief").json()["alerts"][0]["id"]


def test_alert_detail_has_the_contract_shape(client):
    alert_id = first_alert_id(client)
    r = client.get(f"/api/v1/alerts/{alert_id}")
    assert r.status_code == 200
    body = r.json()
    schemas.AlertDetail.model_validate(body)
    assert body["id"] == alert_id and body["metric"]["label"] == "Doanh số"
    assert body["run_at"].startswith("2026-11-16T")
    assert body["baseline_items"] and body["charts"]["trend"]["type"] == "line"
    assert body["evidence"]["columns"][0] == "date" and body["evidence"]["rows"]
    assert body["evidence"]["csv_url"] == f"/api/v1/alerts/{alert_id}/evidence.csv"


def test_alert_detail_in_english_is_the_same_alert(client):
    alert_id = first_alert_id(client)  # the id from the default language
    en = client.get(f"/api/v1/alerts/{alert_id}", params={"lang": "en"}).json()
    assert en["id"] == alert_id and en["metric"]["label"] == "Sales value"
    error_of(
        client.get(f"/api/v1/alerts/{alert_id}", params={"lang": "de"}), 400, "invalid_request"
    )


def test_unknown_alert_detail_is_not_found(client):
    error_of(client.get("/api/v1/alerts/W-20200101-0001"), 404, "not_found")
    error_of(client.get("/api/v1/alerts/W-20200101-0001/evidence.csv"), 404, "not_found")


def test_evidence_is_downloaded_as_csv(client):
    alert_id = first_alert_id(client)
    detail = client.get(f"/api/v1/alerts/{alert_id}").json()
    r = client.get(f"/api/v1/alerts/{alert_id}/evidence.csv")
    assert r.status_code == 200
    assert r.headers["content-type"] == "text/csv; charset=utf-8"
    assert r.headers["content-disposition"] == f'attachment; filename="{alert_id}.csv"'
    lines = r.text.splitlines()
    assert lines[0] == ",".join(detail["evidence"]["columns"])
    assert len(lines) == 1 + len(detail["evidence"]["rows"])


# -- report ---------------------------------------------------------------------------------


def test_report_is_made_for_a_region_and_week(client):
    brief = client.get("/api/v1/brief").json()
    r = client.post("/api/v1/reports", json={"region": "Hà Nội", "week": "2026-W46"})
    assert r.status_code == 200
    body = schemas.Report.model_validate(r.json())
    assert "Hà Nội" in body.title and body.tiles and body.charts
    ids = [a.id for a in body.alerts]
    assert ids and set(ids) <= {a["id"] for a in brief["alerts"]}  # the brief's own alerts
    en = client.post(
        "/api/v1/reports", params={"lang": "en"}, json={"region": "Hanoi", "week": "2026-W46"}
    )
    assert en.status_code == 200 and "Hanoi" in en.json()["title"]


def test_report_refuses_what_it_cannot_make(client):
    def post(body, **params):
        return client.post("/api/v1/reports", params=params, json=body)

    week = "2026-W46"
    error_of(post({"region": "Atlantis", "week": week}), 400, "invalid_request")
    error_of(post({"region": "Hà Nội", "week": "46"}), 400, "invalid_request")
    error_of(post({"region": "Hà Nội"}), 400, "invalid_request")
    error_of(post({"region": "Hà Nội", "week": week}, lang="de"), 400, "invalid_request")


# -- speech ---------------------------------------------------------------------------------


def upload(client, data: bytes, content_type="audio/webm;codecs=opus", **form):
    return client.post(
        "/api/v1/speech/transcribe", files={"audio": ("a.webm", data, content_type)}, data=form
    )


def test_transcribe_hands_the_audio_to_the_speech_service(client, monkeypatch):
    seen = {}

    def fake(audio, mime_type, write_down):
        seen.update(audio=audio, mime_type=mime_type)
        return {"text": "Doanh số miền Tây tuần này thế nào", "duration_ms": None}

    monkeypatch.setattr(speech, "transcribe", fake)
    r = upload(client, b"RIFFxx", lang="vi")
    assert r.status_code == 200
    assert schemas.Transcribe.model_validate(r.json()).text.startswith("Doanh số")
    assert seen == {"audio": b"RIFFxx", "mime_type": "audio/webm"}


def test_transcribe_refuses_bad_audio_before_calling_the_service(client, monkeypatch):
    monkeypatch.setattr(speech, "transcribe", never)
    error_of(upload(client, b""), 400, "invalid_request")
    error_of(upload(client, b"x" * (api.MAX_AUDIO + 1)), 400, "invalid_request")
    error_of(client.post("/api/v1/speech/transcribe"), 400, "invalid_request")
    error_of(upload(client, b"x", lang="de"), 400, "invalid_request")


def test_transcribe_a_recording_that_is_not_a_wav_is_a_400(client):
    error_of(upload(client, b"junk", "audio/wav"), 400, "invalid_request")


def test_transcribe_when_the_service_is_down_is_a_503(client, monkeypatch):
    def unavailable(*_):
        raise speech.SpeechUnavailable("GEMINI_API_KEY is not set")

    monkeypatch.setattr(speech, "transcribe", unavailable)
    error_of(upload(client, b"x"), 503, "service_unavailable")


def test_an_answer_is_read_aloud_in_its_language_and_kept(client, monkeypatch):
    spoken = []

    async def fake(text, lang):
        spoken.append((text, lang))
        return b"MP3-" + lang.encode()

    monkeypatch.setattr(speech, "synthesize", fake)
    answer = client.post("/api/v1/ask", json={"text": "doanh số tuần rồi"}).json()
    url = answer["speech"]["audio_url"]
    r = client.get(url)
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg"
    assert r.content == b"MP3-vi" and spoken == [(answer["speech"]["text"], "vi")]
    assert client.get(url).content == b"MP3-vi" and len(spoken) == 1  # made once

    en = client.post("/api/v1/ask", json={"text": "How were sales last week?"}).json()
    assert en["lang"] == "en" and client.get(en["speech"]["audio_url"]).content == b"MP3-en"
    assert spoken[-1] == (en["speech"]["text"], "en")


def test_speech_only_reads_text_the_system_logged(client, monkeypatch):
    monkeypatch.setattr(speech, "synthesize", never)
    error_of(client.get("/api/v1/speech/A-20200101-0001"), 404, "not_found")
    brief_id = client.get("/api/v1/brief").json()["log_id"]  # a record with no speech text
    error_of(client.get(f"/api/v1/speech/{brief_id}"), 404, "not_found")


def test_speech_when_the_service_is_down_is_a_503(client, log_dir, monkeypatch):
    shutil.rmtree(log_dir / "speech", ignore_errors=True)  # audio kept by an earlier test

    async def unavailable(*_):
        raise speech.SpeechUnavailable("no connection")

    monkeypatch.setattr(speech, "synthesize", unavailable)
    answer = client.post("/api/v1/ask", json={"text": "doanh số tuần rồi"}).json()
    error_of(client.get(answer["speech"]["audio_url"]), 503, "service_unavailable")


# -- errors ---------------------------------------------------------------------------------


def test_unknown_path_is_the_contract_not_found(client):
    error_of(client.get("/api/v1/nothing"), 404, "not_found")


def test_a_failure_is_the_contract_internal_error_without_detail(client, monkeypatch):
    def boom(lang):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(api.state, "brief", boom)
    r = TestClient(api.app, raise_server_exceptions=False).get("/api/v1/brief")
    error = error_of(r, 500, "internal")
    assert "secret detail" not in error["message"]


# -- the dashboard files --------------------------------------------------------------------


def test_without_a_built_dashboard_there_is_no_page(tmp_path):
    app = api.create_app(tmp_path / "missing")
    assert TestClient(app).get("/").status_code == 404


def test_built_dashboard_is_served_after_the_api(tmp_path, client):
    (tmp_path / "alert").mkdir()
    (tmp_path / "index.html").write_text("<p>home</p>", encoding="utf-8")
    (tmp_path / "alert" / "index.html").write_text("<p>alert</p>", encoding="utf-8")
    web = TestClient(api.create_app(tmp_path))
    assert "home" in web.get("/").text and "alert" in web.get("/alert/").text
    assert web.get("/api/v1/status").json()["run_date"] == "2026-11-16"  # the API still wins
    error_of(web.get("/api/v1/nothing"), 404, "not_found")


# -- the shapes of routes that are not built yet --------------------------------------------


def test_the_other_contract_shapes_accept_their_examples():
    schemas.Transcribe.model_validate(
        {"text": "Doanh số miền Tây tuần này thế nào", "duration_ms": 3200}
    )
    schemas.ReportRequest.model_validate({"region": "Hà Nội", "week": "2026-W46"})
    schemas.Report.model_validate(
        {
            "title": "Báo cáo Hà Nội, tuần 46/2026",
            "tiles": [
                {
                    "metric": {"key": "sales", "label": "Doanh số"},
                    "value": 1840000000,
                    "unit": "VND",
                    "deviation_pct": -8.0,
                    "through": "2026-11-15",
                }
            ],
            "alerts": [],
            "charts": [
                {
                    "type": "bar_h",
                    "title": "Doanh số theo kênh",
                    "unit": "VND",
                    "categories": ["TT", "MT"],
                    "series": [{"name": "Thực tế", "values": [1, None], "role": "actual"}],
                }
            ],
        }
    )
    detail = {
        "id": "W-20261116-0003",
        "metric": {"key": "sales", "label": "Doanh số"},
        "scope": {"region": "Hà Nội", "channel": "MT", "sku": "PWD-BAG285", "skus": ["PWD-BAG285"]},
        "deviation_pct": -47.0,
        "baselines": {"agree": 3, "total": 3},
        "cause": None,
        "action": None,
        "run_at": "2026-11-16T07:00:12+07:00",
        "baseline_items": [
            {"key": "yoy", "label": "Cùng kỳ", "expected": 1.0, "actual": 2.0,
             "deviation_pct": None, "agrees": True}
        ],
        "charts": {"trend": None, "breakdown": None},
        "evidence": {"columns": ["date"], "rows": [["2026-11-09"]], "csv_url": "/x.csv"},
    }  # fmt: skip
    assert schemas.AlertDetail.model_validate(detail).evidence.rows == [["2026-11-09"]]
    schemas.Error.model_validate({"error": {"code": "not_found", "message": "x", "log_id": None}})


# -- what Ask gained for the API ------------------------------------------------------------


def test_a_form_read_back_from_understood_asks_the_same_question(client):
    from app.ask.assistant import form_from_understood

    first = client.post("/api/v1/ask", json={"text": "doanh số tuần rồi"}).json()["understood"]
    form = form_from_understood({**first, "compare": "Cùng kỳ năm trước: Tuần 45/2025"})
    assert (form.metric, form.date_from, form.date_to, form.compare) == (
        "sales",
        first["period"]["from"],
        first["period"]["to"],
        "yoy",
    )
    monthly = form_from_understood(
        {"metric": {"key": "value_share"}, "period": {"from": "2026-09-01", "to": "2026-09-30"},
         "filters": {"region": "Hà Nội"}}
    )  # fmt: skip
    assert monthly.period == "2026-09" and monthly.date_from is None
    assert monthly.filters == {"region": "Hanoi"}


def test_an_alert_becomes_the_turn_before_the_question():
    from app.ask.assistant import form_from_alert

    form = form_from_alert(
        {
            "metric": {"key": "sales"},
            "scope": {"region": "Southeast", "channel": "TT", "skus": ["RTD-110", "RTD-180"]},
            "week_start": "2026-11-09",
        }
    )
    assert form.metric == "sales" and form.kind == "answer"
    assert (form.date_from, form.date_to) == ("2026-11-09", "2026-11-15")
    assert form.filters == {
        "region": "Southeast",
        "channel": "TT",
        "sku": ["RTD-110", "RTD-180"],
    }
