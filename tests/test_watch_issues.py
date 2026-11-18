from __future__ import annotations

import copy
import json
from datetime import date

import pytest

from app.share.settings import config
from app.share.store import RAW, Store
from app.watch.brief import Brief, Incident, build_brief
from app.watch.cause import CauseSplit
from app.watch.issues import issue_file, write_issue_file

WEEK = date(2026, 11, 9)
CLEAR = CauseSplit(0.5, 0.2, "outlets", True, "Check stock and delivery", "Regional RSM/ASM", 0.3)
UNCLEAR = CauseSplit(0.5, 0.3, None, False, None, None, 0.2)


def incident(**kw) -> Incident:
    base = dict(
        region="Hanoi", channel="MT", metric="value", week_start=WEEK, direction=-1,
        actual=530.0, baseline=1000.0, change_pct=-0.47, gap_vnd=470.0,
        agreed=("yoy", "seasonal"), cause=CLEAR, skus=("PWD-BAG285",),
        start_week=date(2026, 10, 5), text="the sentence.", log_id="W-20261116-0001",
    )  # fmt: skip
    return Incident(**(base | kw))


def brief(*incidents: Incident, lang: str = "vi") -> Brief:
    return Brief(
        date(2026, 11, 16), WEEK, date(2026, 11, 15), ("a data note",), tuple(incidents),
        ("recorded line",), "text", 74, "B-20261116-0078",
        ({"name": "sales_daily", "label": "Doanh số", "through": date(2026, 11, 15),
          "stale": False},), lang,
    )  # fmt: skip


def test_top_level_fields_and_iso_dates():
    out = issue_file(brief(incident()))
    assert out["run_date"] == "2026-11-16"
    assert (out["week_start"], out["week_end"]) == ("2026-11-09", "2026-11-15")
    assert out["lang"] == "vi"
    assert out["data_notes"] == ["a data note"]
    assert out["recorded"] == ["recorded line"]
    assert out["weak_signals"] == 74
    assert out["log_id"] == "B-20261116-0078"
    assert out["sources"] == [
        {"name": "sales_daily", "label": "Doanh số", "through": "2026-11-15", "stale": False}
    ]


def test_clear_cause_value_incident():
    (a,) = issue_file(brief(incident()))["alerts"]
    assert a["id"] == "W-20261116-0001"
    assert a["metric"] == {"key": "sales", "label": "Doanh số"}
    assert a["scope"] == {"region": "Hanoi", "channel": "MT", "skus": ["PWD-BAG285"]}
    assert a["deviation_pct"] == pytest.approx(-47.0)
    assert a["baselines"] == {"agree": 2, "total": 3, "agreed": ["yoy", "seasonal"]}
    assert a["cause"] == {
        "main": "outlets", "clear": True, "outlets_share": 0.5, "per_outlet_share": 0.2,
        "price_share": 0.3,
    }  # fmt: skip
    assert a["action"] == {"text": "Check stock and delivery", "recipient": "Regional RSM/ASM"}
    assert (a["start_week"], a["week_start"]) == ("2026-10-05", "2026-11-09")
    assert (a["gap_vnd"], a["actual"], a["baseline"]) == (470.0, 530.0, 1000.0)
    assert a["text"] == "the sentence."


def test_unclear_cause_has_the_shares_and_no_action():
    (a,) = issue_file(brief(incident(cause=UNCLEAR)))["alerts"]
    assert a["cause"]["clear"] is False and a["cause"]["main"] is None
    assert a["cause"]["outlets_share"] == 0.5
    assert a["cause"]["per_outlet_share"] == 0.3
    assert a["cause"]["price_share"] == 0.2
    assert a["action"] is None


def test_value_incident_without_a_split_has_null_cause_and_action():
    (a,) = issue_file(brief(incident(cause=None)))["alerts"]
    assert a["cause"] is None and a["action"] is None


def test_price_incident_has_null_cause_and_action_and_the_price_key():
    (a,) = issue_file(brief(incident(metric="price", cause=None, change_pct=0.2)))["alerts"]
    assert a["metric"]["key"] == "net_price"
    assert a["deviation_pct"] == pytest.approx(20.0)
    assert a["cause"] is None and a["action"] is None


def test_metric_label_follows_the_language_of_the_brief():
    (a,) = issue_file(brief(incident(), lang="en"))["alerts"]
    assert a["metric"] == {"key": "sales", "label": "Sales value"}


def test_several_skus_are_a_list():
    (a,) = issue_file(brief(incident(skus=("A", "B", "C"))))["alerts"]
    assert a["scope"]["skus"] == ["A", "B", "C"]


def test_json_round_trip_and_no_mutation():
    b = brief(incident(), incident(cause=UNCLEAR, log_id="W-20261116-0002"))
    before = copy.deepcopy(b)
    out = issue_file(b)
    assert json.loads(json.dumps(out)) == out
    assert b == before


def test_write_issue_file_is_named_by_run_date_and_holds_the_issue_file(tmp_path):
    b = brief(incident(text="Doanh số giảm 47%"))
    path = write_issue_file(b, tmp_path / "issues")
    assert path == tmp_path / "issues" / "2026-11-16.json"
    raw = path.read_text(encoding="utf-8")
    assert "Doanh số giảm 47%" in raw  # ensure_ascii=False
    assert json.loads(raw) == issue_file(b)


@pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="data/raw missing")
def test_real_demo_brief_gives_three_alerts(tmp_path):
    cfg = config()["watch"]
    out = issue_file(build_brief(Store(), cfg["run_date"], cfg, tmp_path))
    assert len(out["alerts"]) == 3
    assert all(a["id"].startswith("W-") for a in out["alerts"])
    assert out["log_id"].startswith("B-")
    assert json.loads(json.dumps(out)) == out
