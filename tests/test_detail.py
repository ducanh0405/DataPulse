"""The alert detail (GET /alerts/{id}): an incident of the demo brief as an AlertDetail."""

from __future__ import annotations

import csv
import io
from datetime import timedelta

import pytest

from app.share.settings import config
from app.share.store import RAW, Store
from app.watch.brief import build_brief
from app.watch.detail import alert_detail, evidence_csv

pytestmark = pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="data/raw missing")

KEYS = {
    "id", "metric", "scope", "deviation_pct", "baselines", "cause", "cause_split", "action",
    "run_at", "baseline_items", "charts", "evidence",
}  # fmt: skip
COLUMNS = ["date", "region", "channel", "sku", "buying_outlets", "units", "net_value_vnd"]


@pytest.fixture(scope="module")
def store() -> Store:
    return Store()


@pytest.fixture(scope="module")
def brief(store, tmp_path_factory):
    cfg = config()["watch"]
    return build_brief(store, cfg["run_date"], cfg, tmp_path_factory.mktemp("log"), "vi")


def test_lookup_by_log_id_and_unknown_id(brief, store):
    assert len(brief.incidents) == 3
    for i in brief.incidents:
        assert alert_detail(brief, i.log_id, store, "vi")["id"] == i.log_id
    assert alert_detail(brief, "W-20000101-0001", store, "vi") is None


def test_has_every_alert_detail_key(brief, store):
    d = alert_detail(brief, brief.incidents[0].log_id, store, "vi")
    assert KEYS <= d.keys()
    assert d["charts"]["trend"]["type"] == "line"
    assert len(d["charts"]["trend"]["categories"]) == 12
    assert [s["role"] for s in d["charts"]["trend"]["series"]] == ["actual", "baseline"]
    assert d["evidence"]["columns"] == COLUMNS
    assert d["evidence"]["csv_url"] == f"/api/v1/alerts/{d['id']}/evidence.csv"
    assert d["run_at"].startswith(brief.run_date.isoformat())


def test_labels_follow_the_language(brief, store):
    log_id = brief.incidents[0].log_id
    vi, en = (alert_detail(brief, log_id, store, lang) for lang in ("vi", "en"))
    assert [b["key"] for b in vi["baseline_items"]] == ["yoy", "l4w", "seasonal"]
    assert [b["label"] for b in vi["baseline_items"]] != [b["label"] for b in en["baseline_items"]]
    assert vi["metric"]["label"] != en["metric"]["label"]
    assert vi["charts"]["trend"]["title"] != en["charts"]["trend"]["title"]
    assert vi["metric"]["key"] == en["metric"]["key"]  # codes stay codes


def test_evidence_is_the_alert_scope_in_the_alert_week(brief, store):
    for i in brief.incidents:
        rows = alert_detail(brief, i.log_id, store, "en")["evidence"]["rows"]
        week = {i.week_start + timedelta(days=n) for n in range(7)}
        assert rows
        assert {r[0] for r in rows} == {d.isoformat() for d in week}
        assert {r[1] for r in rows} == {i.region}
        assert {r[2] for r in rows} == {i.channel}
        assert {r[3] for r in rows} == set(i.skus)
        assert len(rows) == 7 * len(i.skus)
        if i.metric == "value":  # the rows add up to the card's actual
            assert sum(r[6] for r in rows) == pytest.approx(i.actual)


def test_evidence_csv_has_a_header_and_one_line_per_row(brief, store):
    d = alert_detail(brief, brief.incidents[0].log_id, store, "vi")
    lines = list(csv.reader(io.StringIO(evidence_csv(d))))
    assert lines[0] == COLUMNS
    assert len(lines) == 1 + len(d["evidence"]["rows"])
    assert lines[1] == [str(v) for v in d["evidence"]["rows"][0]]


def test_run_at_is_the_run_date_at_midnight_in_vietnam_when_the_brief_has_no_time(brief, store):
    d = alert_detail(brief, brief.incidents[0].log_id, store, "vi")
    assert d["run_at"] == f"{brief.run_date.isoformat()}T00:00:00+07:00"
