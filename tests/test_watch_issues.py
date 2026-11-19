from __future__ import annotations

import copy
import json
from datetime import date, timedelta

import pytest

from app.share.settings import config
from app.share.store import RAW, Store
from app.watch.brief import BaselineItem, Breakdown, Brief, Incident, build_brief
from app.watch.cause import CauseSplit
from app.watch.issues import issue_file, write_issue_file

WEEK = date(2026, 11, 9)
CLEAR = CauseSplit(0.5, 0.2, "outlets", True, "Check stock and delivery", "Regional RSM/ASM", 0.3)
UNCLEAR = CauseSplit(0.5, 0.3, None, False, None, None, 0.2)


ITEMS = (BaselineItem("yoy", 1000.0, True), BaselineItem("l4w", None, False),
         BaselineItem("seasonal", 0.0, True))  # fmt: skip
TREND = tuple(
    (WEEK - timedelta(weeks=11 - n), 100.0 * n if n else None, 50.0 * n) for n in range(12)
)


def incident(**kw) -> Incident:
    base = dict(
        region="Hanoi", channel="MT", metric="value", week_start=WEEK, direction=-1,
        actual=530.0, baseline=1000.0, change_pct=-0.47, gap_vnd=470.0,
        agreed=("yoy", "seasonal"), cause=CLEAR, skus=("PWD-BAG285",),
        start_week=date(2026, 10, 5), text="the sentence.", log_id="W-20261116-0001",
        trend=TREND, baseline_items=ITEMS,
    )  # fmt: skip
    return Incident(**(base | kw))


def brief(*incidents: Incident, lang: str = "vi", weak_ids: tuple = ()) -> Brief:
    return Brief(
        date(2026, 11, 16), WEEK, date(2026, 11, 15), ("a data note",), tuple(incidents),
        ("recorded line",), "text", 74, "B-20261116-0078",
        ({"name": "sales_daily", "label": "Doanh số", "through": date(2026, 11, 15),
          "stale": False},), lang, weak_ids,
    )  # fmt: skip


def test_top_level_fields_and_iso_dates():
    out = issue_file(brief(incident()))
    assert out["run_date"] == "2026-11-16"
    assert (out["week_start"], out["week_end"]) == ("2026-11-09", "2026-11-15")
    assert out["lang"] == "vi"
    assert out["data_notes"] == ["a data note"]
    assert out["recorded"] == ["recorded line"]
    assert out["weak_signals"] == 74 and out["weak_signal_ids"] == []
    assert out["log_id"] == "B-20261116-0078"
    assert out["sources"] == [
        {"name": "sales_daily", "label": "Doanh số", "through": "2026-11-15", "stale": False}
    ]


def test_clear_cause_value_incident():
    (a,) = issue_file(brief(incident()))["alerts"]
    assert a["id"] == "W-20261116-0001"
    assert a["metric"] == {"key": "sales", "label": "Doanh số"}
    assert a["scope"] == {
        "region": "Hanoi", "channel": "MT", "skus": ["PWD-BAG285"], "sku": "PWD-BAG285",
    }  # fmt: skip
    assert a["deviation_pct"] == pytest.approx(-47.0)
    assert a["baselines"] == {"agree": 2, "total": 3, "agreed": ["yoy", "seasonal"]}
    assert a["cause_split"] == {
        "main": "outlets", "clear": True, "outlets_share": 0.5, "per_outlet_share": 0.2,
        "price_share": 0.3,
    }  # fmt: skip
    assert a["action"] == {"text": "Check stock and delivery", "recipient": "Regional RSM/ASM"}
    assert (a["start_week"], a["week_start"]) == ("2026-10-05", "2026-11-09")
    assert (a["gap_vnd"], a["actual"], a["baseline"]) == (470.0, 530.0, 1000.0)
    assert a["text"] == "the sentence."


def test_unclear_cause_has_the_shares_and_no_action():
    (a,) = issue_file(brief(incident(cause=UNCLEAR)))["alerts"]
    assert a["cause_split"]["clear"] is False and a["cause_split"]["main"] is None
    assert a["cause_split"]["outlets_share"] == 0.5
    assert a["cause_split"]["per_outlet_share"] == 0.3
    assert a["cause_split"]["price_share"] == 0.2
    assert a["action"] is None


def test_value_incident_without_a_split_has_null_cause_and_action():
    (a,) = issue_file(brief(incident(cause=None)))["alerts"]
    assert a["cause_split"] is None and a["cause"] is None and a["action"] is None


def test_price_incident_has_null_cause_and_action_and_the_price_key():
    (a,) = issue_file(brief(incident(metric="price", cause=None, change_pct=0.2)))["alerts"]
    assert a["metric"]["key"] == "net_price"
    assert a["deviation_pct"] == pytest.approx(20.0)
    assert a["cause_split"] is None and a["cause"] is None and a["action"] is None


def test_metric_label_follows_the_language_of_the_brief():
    (a,) = issue_file(brief(incident(), lang="en"))["alerts"]
    assert a["metric"] == {"key": "sales", "label": "Sales value"}


def test_several_skus_are_a_list():
    (a,) = issue_file(brief(incident(skus=("A", "B", "C"))))["alerts"]
    assert a["scope"]["skus"] == ["A", "B", "C"] and a["scope"]["sku"] is None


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


def test_baseline_items_have_percent_deviation_and_none_without_a_usable_expected():
    (a,) = issue_file(brief(incident()))["alerts"]
    assert [i["key"] for i in a["baseline_items"]] == ["yoy", "l4w", "seasonal"]
    yoy, l4w, seasonal = a["baseline_items"]
    assert yoy == {
        "key": "yoy", "label": "Cùng kỳ năm trước", "expected": 1000.0, "actual": 530.0,
        "deviation_pct": pytest.approx(-47.0), "agrees": True,
    }  # fmt: skip
    assert (l4w["expected"], l4w["deviation_pct"], l4w["agrees"]) == (None, None, False)
    assert (seasonal["expected"], seasonal["deviation_pct"]) == (0.0, None)  # no division by 0


def test_baseline_labels_follow_the_language_of_the_brief():
    (vi,) = issue_file(brief(incident()))["alerts"]
    (en,) = issue_file(brief(incident(), lang="en"))["alerts"]
    assert [i["label"] for i in vi["baseline_items"]] == [
        "Cùng kỳ năm trước", "Trung bình 4 tuần gần nhất", "Mùa vụ",
    ]  # fmt: skip
    assert [i["label"] for i in en["baseline_items"]] == [
        "Same period last year", "Last 4 weeks average", "Seasonal",
    ]  # fmt: skip


def test_trend_chart_is_a_line_of_iso_weeks_with_actual_and_baseline():
    (a,) = issue_file(brief(incident()))["alerts"]
    chart = a["charts"]["trend"]
    assert chart["type"] == "line" and chart["unit"] == "VND"
    assert chart["title"] == "Doanh số, Hanoi, kênh MT, PWD-BAG285"
    assert chart["categories"][0] == "2026-W35" and chart["categories"][-1] == "2026-W46"
    assert len(chart["categories"]) == 12
    actual, baseline = chart["series"]
    assert (actual["name"], actual["role"]) == ("Thực tế", "actual")
    assert (baseline["name"], baseline["role"]) == ("Mức nền", "baseline")
    assert actual["values"][0] is None and actual["values"][-1] == 1100.0
    assert baseline["values"][-1] == 550.0


def test_trend_chart_in_english():
    (a,) = issue_file(brief(incident(skus=("A", "B")), lang="en"))["alerts"]
    chart = a["charts"]["trend"]
    assert chart["title"] == "Sales value, Hanoi, MT channel, A, B"
    assert [s["name"] for s in chart["series"]] == ["Actual", "Baseline"]


def test_trend_categories_use_the_iso_year_at_the_year_end():
    first = date(2026, 12, 28)  # Monday of ISO week 53 of 2026, a year that has one
    t = ((first, 1.0, 1.0), (first + timedelta(weeks=1), 2.0, 2.0))
    (a,) = issue_file(brief(incident(trend=t)))["alerts"]
    assert a["charts"]["trend"]["categories"] == ["2026-W53", "2027-W01"]


def test_issue_file_of_an_incident_without_detail_still_round_trips():
    (a,) = issue_file(brief(incident(trend=(), baseline_items=())))["alerts"]
    assert a["baseline_items"] == [] and a["charts"]["trend"]["categories"] == []


@pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="data/raw missing")
def test_real_demo_alerts_have_three_baseline_items_and_a_12_week_trend(tmp_path):
    cfg = config()["watch"]
    out = issue_file(build_brief(Store(), cfg["run_date"], cfg, tmp_path))
    for a in out["alerts"]:
        assert [i["key"] for i in a["baseline_items"]] == ["yoy", "l4w", "seasonal"]
        assert len(a["charts"]["trend"]["categories"]) == 12
        assert a["charts"]["trend"]["series"][0]["values"][-1] == pytest.approx(a["actual"], abs=1)


def test_breakdown_chart_is_a_waterfall_with_the_top_distributor_and_the_others():
    bd = Breakdown("npp", 1000.0, "NPP-A", -400.0, -70.0, 530.0)
    (a,) = issue_file(brief(incident(breakdown=bd)))["alerts"]
    chart = a["charts"]["breakdown"]
    assert chart["type"] == "waterfall" and chart["unit"] == "VND"
    assert chart["title"] == "Vì sao doanh số giảm"
    assert chart["categories"] == ["Mức nền 4 tuần", "NPP-A", "NPP khác", "Thực tế"]
    total, change = chart["series"]
    assert (total["name"], total["role"], change["name"], change["role"]) == (
        "Tổng", "total", "Thay đổi", "delta",
    )  # fmt: skip
    assert total["values"] == [1000.0, None, None, 530.0]  # start + the steps
    assert change["values"] == [None, -400.0, -70.0, None]


def test_breakdown_chart_in_english_for_a_rise_by_sku_without_others():
    bd = Breakdown("sku", 100.0, "PWD-BAG285", 50.0, None, 150.0)
    (a,) = issue_file(brief(incident(direction=1, breakdown=bd), lang="en"))["alerts"]
    chart = a["charts"]["breakdown"]
    assert chart["title"] == "Where the rise comes from"
    assert chart["categories"] == ["4-week level", "PWD-BAG285", "Actual"]
    assert [s["name"] for s in chart["series"]] == ["Total", "Change"]


def test_breakdown_other_members_are_named_by_what_the_members_are():
    sku = Breakdown("sku", 100.0, "A", -10.0, -20.0, 70.0)
    (vi,) = issue_file(brief(incident(breakdown=sku)))["alerts"]
    (en,) = issue_file(brief(incident(breakdown=sku), lang="en"))["alerts"]
    npp = Breakdown("npp", 100.0, "A", -10.0, -20.0, 70.0)
    (en_npp,) = issue_file(brief(incident(breakdown=npp), lang="en"))["alerts"]
    assert vi["charts"]["breakdown"]["categories"][2] == "SKU khác"
    assert en["charts"]["breakdown"]["categories"][2] == "Other SKUs"
    assert en_npp["charts"]["breakdown"]["categories"][2] == "Other distributors"


def test_breakdown_is_none_for_a_price_incident_and_without_a_reference():
    (price,) = issue_file(brief(incident(metric="price", cause=None)))["alerts"]
    (none,) = issue_file(brief(incident()))["alerts"]
    assert price["charts"]["breakdown"] is None
    assert none["charts"]["breakdown"] is None


def test_breakdown_chart_round_trips_through_json():
    bd = Breakdown("npp", 1000.0, "NPP-A", -400.0, -70.0, 530.0)
    out = issue_file(brief(incident(breakdown=bd)))
    assert json.loads(json.dumps(out)) == out


def test_cause_is_the_sentence_words_and_cause_split_the_numbers():
    words = "chủ yếu do số điểm bán có mua giảm"
    (a,) = issue_file(brief(incident(cause_text=words, text=f"Doanh số giảm, {words}.")))["alerts"]
    assert a["cause"] == words and a["cause"] in a["text"]
    assert a["cause_split"]["main"] == "outlets"


def test_cause_is_null_when_the_brief_writes_no_cause_part():
    (a,) = issue_file(brief(incident(metric="price", cause=None)))["alerts"]
    assert a["cause"] is None and a["cause_split"] is None


def test_sku_is_the_code_for_one_sku_and_null_for_several():
    (one,) = issue_file(brief(incident()))["alerts"]
    (many,) = issue_file(brief(incident(skus=("A", "B"))))["alerts"]
    assert (one["scope"]["sku"], one["scope"]["skus"]) == ("PWD-BAG285", ["PWD-BAG285"])
    assert (many["scope"]["sku"], many["scope"]["skus"]) == (None, ["A", "B"])


def test_action_text_is_the_action_as_the_sentence_shows_it():
    shown = "Check stock and delivery tại đầu mối kênh"
    (a,) = issue_file(brief(incident(action_text=shown)))["alerts"]
    assert a["action"] == {"text": shown, "recipient": "Regional RSM/ASM"}


def test_weak_signal_ids_are_listed_with_their_count():
    ids = ("W-20261116-0004", "W-20261116-0005")
    out = issue_file(brief(incident(), weak_ids=ids))
    assert out["weak_signal_ids"] == list(ids)
    assert json.loads(json.dumps(out)) == out


@pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="data/raw missing")
@pytest.mark.parametrize("lang", ["vi", "en"])
def test_real_demo_alerts_carry_cause_words_sku_action_and_weak_ids(tmp_path, lang):
    cfg = config()["watch"]
    b = build_brief(Store(), cfg["run_date"], cfg, tmp_path, lang)
    out = issue_file(b)
    for a, inc in zip(out["alerts"], b.incidents, strict=True):
        assert a["cause"] and a["cause"] in inc.text  # all three real alerts are value incidents
        assert a["scope"]["sku"] == (inc.skus[0] if len(inc.skus) == 1 else None)
        if a["action"]:
            assert a["action"]["text"] in inc.text
    hanoi = next(a for a in out["alerts"] if a["scope"]["region"] in ("Hà Nội", "Hanoi"))
    assert hanoi["action"]["text"].endswith(
        "tại đầu mối kênh" if lang == "vi" else "at the channel's focal point"
    )
    assert len(out["weak_signal_ids"]) == out["weak_signals"] > 0
    assert all(w.startswith("W-") for w in out["weak_signal_ids"])
    assert json.loads(json.dumps(out)) == out
