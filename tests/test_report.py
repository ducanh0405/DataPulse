"""make_report: the one-page report for a region and week (F11).

Numbers are compared with query_metric for the same region and week, so the report cannot
carry a figure the tested lookup does not give.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.skipif(
    not (ROOT / "data" / "raw" / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/gendata.py",
)

WEEK = "2026-W46"


@pytest.fixture(scope="module")
def store():
    from app.share.store import Store

    return Store()


def report(store, region="Hanoi", week=WEEK, lang="vi", alerts=None):
    from app.share.tools import make_report

    return make_report(store, region, week, lang, alerts)


def test_report_has_the_contract_shape(store):
    r = report(store)
    assert set(r) == {"title", "tiles", "alerts", "charts"}
    assert r["tiles"], "at least the sales tile"
    for t in r["tiles"]:
        assert set(t) == {"metric", "value", "unit", "deviation_pct", "through"}
        assert set(t["metric"]) == {"key", "label"}
    assert {c["type"] for c in r["charts"]} == {"line", "bar_h"}
    for c in r["charts"]:
        assert {"title", "unit", "categories", "series"} <= set(c)
        assert all(s["role"] in ("actual", "baseline") for s in c["series"])


def test_report_has_no_outlet_coverage_tile(store):
    keys = {t["metric"]["key"] for t in report(store)["tiles"]}
    assert "sales" in keys
    assert not keys & {"distribution", "active_outlets", "numeric_distribution"}


def test_titles_differ_by_language(store):
    vi, en = report(store, lang="vi")["title"], report(store, lang="en")["title"]
    assert vi == "Báo cáo Hà Nội, tuần 46/2026"
    assert en == "Hanoi report, week 46/2026"


def test_region_accepts_code_and_either_name(store):
    titles = {report(store, region=r, lang="en")["title"] for r in ("Hanoi", "Hà Nội", "hanoi")}
    assert titles == {"Hanoi report, week 46/2026"}


@pytest.mark.parametrize(
    "region, week", [("Atlantis", WEEK), ("Hanoi", "2026-46"), ("Hanoi", "2026-W54")]
)
def test_invalid_region_or_week_raises_value_error(store, region, week):
    with pytest.raises(ValueError):
        report(store, region=region, week=week)


def test_week_after_the_data_raises_value_error(store):
    with pytest.raises(ValueError):
        report(store, week="2030-W01")


def test_unknown_language_raises_value_error(store):
    with pytest.raises(ValueError):
        report(store, lang="fr")


def test_sales_tile_equals_query_metric(store):
    from app.share.tools import query_metric

    lk = query_metric("sales", "last_week", filters={"region": ["Hanoi"]}, store=store)
    tile = next(t for t in report(store)["tiles"] if t["metric"]["key"] == "sales")
    assert tile["value"] == lk.total.value_now
    assert tile["deviation_pct"] == lk.total.change_pct
    assert tile["unit"] == "VND"
    assert tile["through"] == store.latest("sales_daily").isoformat()


def test_channel_bars_sum_to_the_weeks_sales(store):
    from app.share.tools import query_metric

    lk = query_metric("sales", "last_week", filters={"region": ["Hanoi"]}, store=store)
    bars = next(c for c in report(store)["charts"] if c["type"] == "bar_h")
    assert sum(bars["series"][0]["values"]) == pytest.approx(lk.total.value_now)


def test_weekly_line_has_twelve_weeks_ending_in_the_week(store):
    from app.share.tools import query_metric

    lk = query_metric("sales", "last_week", filters={"region": ["Hanoi"]}, store=store)
    line = next(c for c in report(store)["charts"] if c["type"] == "line")
    assert len(line["categories"]) == 12
    assert line["categories"][-1] == WEEK
    actual = line["series"][0]
    assert actual["role"] == "actual"
    assert actual["values"][-1] == lk.total.value_now
    assert line["series"][1]["role"] == "baseline"
    assert line["series"][1]["values"][-1] == lk.total.value_before


def test_alerts_are_filtered_to_the_region(store):
    mine = {"id": "W-1", "scope": {"region": "Hanoi", "channel": "MT"}}
    other = {"id": "W-2", "scope": {"region": "Mekong", "channel": "TT"}}
    assert report(store, alerts=[mine, other])["alerts"] == [mine]
    assert report(store)["alerts"] == []
