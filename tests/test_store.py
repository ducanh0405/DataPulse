import csv
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

pytestmark = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/gendata.py",
)


@pytest.fixture(scope="module")
def store():
    from app.share.store import Store

    return Store()


def csv_sum(column, **match):
    total = 0
    with (RAW / "sales_daily.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if all(row[k] == v for k, v in match.items()):
                total += int(row[column])
    return total


def test_one_day_total_matches_the_file(store):
    [row] = store.aggregate(
        "sales_daily", ["net_value_vnd"], "2026-11-12", "2026-11-12", clean=False
    )  # the file as it is: the faulty distributors are still in it
    assert row["net_value_vnd"] == csv_sum("net_value_vnd", date="2026-11-12")
    with (RAW / "sales_daily.csv").open(encoding="utf-8") as f:
        assert row["rows"] == sum(1 for r in csv.DictReader(f) if r["date"] == "2026-11-12")


def test_filters_and_groups(store):
    rows = store.aggregate(
        "sales_daily",
        ["units"],
        date(2026, 11, 2),
        date(2026, 11, 8),
        filters={"region": ["Mekong"], "channel": ["TT", "MT"]},
        group_by=["channel"],
        clean=False,
    )
    assert [r["channel"] for r in rows] == ["MT", "TT"]
    for r in rows:
        week = sum(
            csv_sum("units", date=f"2026-11-0{d}", region="Mekong", channel=r["channel"])
            for d in range(2, 9)
        )
        assert r["units"] == week


def test_unknown_names_never_reach_sql(store):
    with pytest.raises(ValueError):
        store.aggregate("sales_daily", ["net_value_vnd; DROP TABLE sales_daily"])
    with pytest.raises(ValueError):
        store.aggregate("answer_key", ["x"])
    with pytest.raises(ValueError):
        store.aggregate("sales_daily", ["units"], filters={"province": ["Cần Thơ"]})


def test_filter_values_are_parameters(store):
    rows = store.aggregate("sales_daily", ["units"], filters={"region": ["x' OR '1'='1"]})
    assert rows[0]["units"] is None and rows[0]["rows"] == 0


def test_answer_key_is_not_loaded(store):
    tables = {r[0] for r in store.con.execute("SHOW TABLES").fetchall()}
    assert not {"incidents", "expected_events"} & tables


def test_latest_dates_and_tet(store):
    assert store.latest("sales_daily") == date(2026, 11, 15)
    assert store.latest_published("share_monthly", date(2026, 11, 13)) == "2026-09"
    assert store.tet_dates() == [date(2024, 2, 10), date(2025, 1, 29), date(2026, 2, 17)]


# -- a faulty distributor goes out only of reads that hold its bad days --


def test_a_period_without_bad_days_keeps_every_distributor(store):
    # October 2026: NPP-Mekong-02 (bad 18/05-07/06) and NPP-Hanoi-02 (bad 20/07-15/08) are fine
    args = ("sales_daily", ["net_value_vnd"], "2026-10-01", "2026-10-31")
    assert store.aggregate(*args) == store.aggregate(*args, clean=False)
    assert store.exclusions("sales_daily", "2026-10-01", "2026-10-31") == []


def test_a_period_with_bad_days_loses_the_distributor_and_so_does_its_comparison(store):
    # NPP-Hanoi-02 sent a weekly file 20/07-15/08 (Q5): Mon-Sat missing, the last on 15/08
    npp = {"npp_id": ["NPP-Hanoi-02"]}
    fortnight = ("2026-08-10", "2026-08-23")
    kept = store.aggregate("sales_daily", ["units"], *fortnight, npp)
    assert kept == [{"units": None, "rows": 0}]  # gone over the whole fortnight, not the bad week
    later = ("2026-08-17", "2026-08-23")
    assert store.aggregate("sales_daily", ["units"], *later, npp)[0][
        "rows"
    ]  # a week with no bad day keeps it
    span = [("2026-08-10", "2026-08-16"), later]
    assert store.aggregate("sales_daily", ["units"], *later, npp,
                           span=span)[0]["rows"] == 0  # fmt: skip
    found = store.exclusions("sales_daily", *later, span=span)
    assert [e.series["npp_id"] for e in found if e.by_distributor] == ["NPP-Hanoi-02"]


def test_the_gap_between_two_compared_periods_does_not_count(store):
    # October against October a year back: the months between hold bad days, the two do not
    now, before = ("2026-10-01", "2026-10-31"), ("2025-10-01", "2025-10-31")
    args = ("sales_daily", ["net_value_vnd"], *now)
    assert store.aggregate(*args, span=[before, now]) == store.aggregate(*args, clean=False)
    assert store.exclusions("sales_daily", *now, span=[before, now]) == []
