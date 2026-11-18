"""query_metric against plain sums of the CSV files.

Expected values are worked out here with the csv module, not through Store, so a
mistake in the lookup cannot hide in the test.
"""

import csv
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

pytestmark = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/gendata.py",
)

RTD = {"RTD-180", "RTD-110", "RTD-180LS", "RTD-CAN240"}


def read(table):
    with (RAW / f"{table}.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def without(rows, npp):
    return [r for r in rows if r["npp_id"] != npp]


# Last week (9-15 Nov) holds the bad days of NPP-HCMC-01 (Q1: no rows 14-15 Nov, in both
# tables), so it is out of every read of that week and of what it is compared with. The month
# of May holds the bad days of NPP-Mekong-02 (Q2), so it is out of May's reads and their yoy.
@pytest.fixture(scope="module")
def sales():
    return without(read("sales_daily"), "NPP-HCMC-01")


@pytest.fixture(scope="module")
def sellin():
    return without(read("sellin_daily"), "NPP-HCMC-01")


@pytest.fixture(scope="module")
def may_sales():
    return without(read("sales_daily"), "NPP-Mekong-02")


@pytest.fixture(scope="module")
def store():
    from app.share.store import Store

    return Store()


def total(rows, column, start, end, **match):
    """Sum of `column` over rows dated start..end whose fields are in the given sets."""
    s, e = start.isoformat(), end.isoformat()
    out = 0
    for r in rows:
        if s <= r["date"] <= e and all(r[k] in v for k, v in match.items()):
            out += int(r[column])
    return out


def q(store, *args, **kwargs):
    from app.share.tools import query_metric

    return query_metric(*args, store=store, **kwargs)


WEEK46 = (date(2026, 11, 9), date(2026, 11, 15))
WEEK46_LAST_YEAR = (date(2025, 11, 10), date(2025, 11, 16))


# The data now ends on a Sunday, so a week in progress is made by hand: Mon 9 to Thu 12 Nov.
def midweek():
    from app.share.periods import resolve

    return resolve("this_week", date(2026, 11, 12))


def test_sales_last_week_against_same_week_last_year(store, sales):
    r = q(store, "sales", "last_week", filters={"region": "Mekong"})
    assert (r.period.start, r.period.end) == WEEK46
    assert [(p.start, p.end) for p in r.compare_periods] == [WEEK46_LAST_YEAR]
    now = total(sales, "net_value_vnd", *WEEK46, region={"Mekong"})
    before = total(sales, "net_value_vnd", *WEEK46_LAST_YEAR, region={"Mekong"})
    assert r.total.value_now == now
    assert r.total.value_before == before
    assert r.total.change == now - before
    assert r.total.change_pct == pytest.approx((now - before) / before * 100)
    assert r.filter_labels == {"region": "Miền Tây"}
    assert len(r.queries) == 2


def test_region_group_is_its_members(store, sales):
    r = q(store, "sales", "last_week", filters={"region": "South"})
    south = {"HCMC", "Southeast", "Mekong"}
    assert r.filters == {"region": sorted(south)}
    assert "TP.HCM" in r.filter_labels["region"]
    assert r.total.value_now == total(sales, "net_value_vnd", *WEEK46, region=south)


def test_segment_is_its_products(store, sales):
    r = q(store, "volume", "last_week", filters={"segment": "RTD"})
    assert r.total.value_now == total(sales, "units", *WEEK46, sku=RTD)


def test_segment_and_a_product_of_another_segment_is_empty(store):
    r = q(store, "volume", "last_week", filters={"segment": "RTD", "sku": "PWD-TIN400"})
    assert r.total.value_now is None
    assert r.total.missing_now == "no_rows"


def test_rate_of_sale_is_a_ratio_of_sums(store, sales):
    r = q(store, "rate_of_sale", "last_week", filters={"channel": "TT"})
    units = total(sales, "units", *WEEK46, channel={"TT"})
    outlets = total(sales, "buying_outlets", *WEEK46, channel={"TT"})
    assert r.total.value_now == pytest.approx(units / outlets)


def test_price_without_a_product_is_given_per_product(store, sales):
    r = q(store, "net_price", "last_week")
    assert r.total is None
    assert r.by == "sku"
    assert len(r.rows) == 7
    row = next(x for x in r.rows if x.member == "RTD-180")
    value = total(sales, "net_value_vnd", *WEEK46, sku={"RTD-180"})
    units = total(sales, "units", *WEEK46, sku={"RTD-180"})
    assert row.value_now == pytest.approx(value / units)
    assert row.label == "Milo hộp 180 ml"


def test_breakdown_adds_up_to_the_total(store, sales):
    r = q(store, "sales", "last_week", by="channel")
    assert {x.member for x in r.rows} == {"TT", "MT", "eCommerce", "OOH"}
    assert sum(x.value_now for x in r.rows) == r.total.value_now
    assert r.total.value_now == total(sales, "net_value_vnd", *WEEK46)


def test_breakdown_by_segment(store, sales):
    r = q(store, "sales", "last_week", by="segment")
    rtd = next(x for x in r.rows if x.member == "RTD")
    assert rtd.value_now == total(sales, "net_value_vnd", *WEEK46, sku=RTD)


MAY = (date(2026, 5, 1), date(2026, 5, 31))
UNKNOWN_SKU = "MILO180-X"  # planted data-quality incident: a code metrics.yaml does not know


def may_breakdown(store, by):
    from app.share.periods import Period

    return q(store, "sales", Period(*MAY, "month"), by=by)


@pytest.mark.parametrize("by", ["sku", "segment"])
def test_unknown_product_code_is_left_out_of_a_breakdown_by_product_and_said(store, by):
    # Q2: NPP-Mekong-02 sent MILO180-X. Its rows belong to no product, so a breakdown by
    # product leaves them out (and says so); the distributor's known products stay in.
    r = may_breakdown(store, by)
    assert UNKNOWN_SKU not in [x.member for x in r.rows]
    assert sum(x.value_now for x in r.rows) == r.total.value_now
    known = [x for x in read("sales_daily") if x["sku"] != UNKNOWN_SKU]
    assert r.total.value_now == total(known, "net_value_vnd", *MAY)
    assert [e.series.get("sku") for e in r.dropped if e.rule == "unknown_code"] == [UNKNOWN_SKU]


def test_unknown_product_code_stays_in_totals(store):
    from app.share.periods import Period

    raw = read("sales_daily")
    r = q(store, "sales", Period(*MAY, "month"))
    assert r.total.value_now == total(raw, "net_value_vnd", *MAY)
    assert r.dropped == []
    # a filter or a breakdown on another column keeps the rows too
    f = {"region": "Mekong", "channel": "TT"}
    r = q(store, "sales", Period(*MAY, "month"), filters=f)
    assert r.total.value_now == total(raw, "net_value_vnd", *MAY, region={"Mekong"}, channel={"TT"})
    assert r.dropped == []
    r = q(store, "sales", Period(*MAY, "month"), by="region")
    mekong = next(x for x in r.rows if x.member == "Mekong")
    assert mekong.value_now == total(raw, "net_value_vnd", *MAY, region={"Mekong"})
    assert r.total.value_now == total(raw, "net_value_vnd", *MAY)


def test_filtering_on_a_known_product_says_some_rows_have_an_unknown_code(store):
    from app.share.periods import Period

    r = q(store, "sales", Period(*MAY, "month"), filters={"segment": "RTD"})
    assert r.total.value_now == total(read("sales_daily"), "net_value_vnd", *MAY, sku=RTD)
    assert [e.rule for e in r.dropped] == ["unknown_code"]  # RTD-180 may be under the bad code


def test_four_week_average(store, sales):
    weeks = [
        (WEEK46[0] - timedelta(days=7 * i), WEEK46[1] - timedelta(days=7 * i)) for i in (1, 2, 3, 4)
    ]
    r = q(store, "sales", "last_week", compare="l4w")
    assert [(p.start, p.end) for p in r.compare_periods] == weeks
    assert r.total.value_before == pytest.approx(
        sum(total(sales, "net_value_vnd", *w) for w in weeks) / 4
    )

    # A ratio over 4 weeks is one ratio of the 4-week sums, not an average of 4 ratios.
    r = q(store, "net_price", "last_week", compare="l4w", filters={"sku": "RTD-180"})
    value = sum(total(sales, "net_value_vnd", *w, sku={"RTD-180"}) for w in weeks)
    units = sum(total(sales, "units", *w, sku={"RTD-180"}) for w in weeks)
    assert r.total.value_before == pytest.approx(value / units)


def test_partial_week_is_compared_like_for_like(store):
    r = q(store, "sales", midweek())
    assert (r.period.start, r.period.end, r.period.partial) == (
        date(2026, 11, 9),
        date(2026, 11, 12),
        True,
    )
    [before] = r.compare_periods
    assert (before.start, before.end) == (date(2025, 11, 10), date(2025, 11, 13))
    # 9-12 Nov holds none of NPP-HCMC-01's bad days (14-15 Nov): it stays in
    assert r.total.value_before == total(
        read("sales_daily"), "net_value_vnd", before.start, before.end
    )
    assert r.dropped == []


def test_product_not_sold_in_a_channel_has_no_value(store):
    r = q(store, "sales", "last_week", filters={"channel": "OOH", "sku": "PWD-SACH22"})
    assert r.total.value_now is None and r.total.value_before is None
    assert r.total.missing_now == "no_rows"
    assert r.total.change_pct is None


def test_sell_in_is_traditional_trade_only(store, sellin):
    r = q(store, "sell_in", "last_week", filters={"channel": "TT", "region": "Hanoi"})
    assert r.total.value_now == total(sellin, "sell_in_value_vnd", *WEEK46, region={"Hanoi"})
    with pytest.raises(ValueError):
        q(store, "sell_in", "last_week", filters={"channel": "MT"})


# -- levels: read on the last day of the period, never added up over days -------------

SUNDAY = WEEK46[1]  # last day of last week
SUNDAY_LAST_YEAR = WEEK46_LAST_YEAR[1]
# NPP-HCMC-01 sent nothing on 14-15 Nov (Q1): a level of last week that reads it is read on the
# latest clean day, Friday 13 Nov, with every distributor, and its comparison moves as much.
CLEAN_DAY = date(2026, 11, 13)
CLEAN_DAY_LAST_YEAR = SUNDAY_LAST_YEAR - (SUNDAY - CLEAN_DAY)


def on_day(rows, column, day, **match):
    """Sum of `column` on one day; float, because days of cover has decimals."""
    d = day.isoformat()
    return sum(
        float(r[column])
        for r in rows
        if r["date"] == d and all(r[k] in v for k, v in match.items())
    )


def test_active_outlets_is_the_level_on_the_last_day(store, sales):
    r = q(store, "active_outlets", "last_week", filters={"sku": "RTD-180", "region": "Mekong"})
    assert r.at == SUNDAY and r.compare_at == [SUNDAY_LAST_YEAR]
    one = {"sku": {"RTD-180"}, "region": {"Mekong"}}
    assert r.total.value_now == on_day(sales, "active_outlets_28d", SUNDAY, **one)
    assert r.total.value_before == on_day(sales, "active_outlets_28d", SUNDAY_LAST_YEAR, **one)
    assert all(x["start"] == x["end"] for x in r.queries)
    assert r.moves == [] and r.dropped == []


def test_a_level_is_read_on_the_latest_clean_day_with_every_distributor(store):
    r = q(store, "active_outlets", "last_week", filters={"sku": "RTD-180"})
    assert r.at == CLEAN_DAY and r.compare_at == [CLEAN_DAY_LAST_YEAR]
    raw = read("sales_daily")
    assert r.total.value_now == on_day(raw, "active_outlets_28d", CLEAN_DAY, sku={"RTD-180"})
    assert r.total.value_before == on_day(
        raw, "active_outlets_28d", CLEAN_DAY_LAST_YEAR, sku={"RTD-180"}
    )
    [(asked, read_on, why)] = r.moves
    assert (asked, read_on) == (SUNDAY, CLEAN_DAY)
    assert [e.series["npp_id"] for e in why] == ["NPP-HCMC-01"]
    assert r.dropped == []  # nobody is left out: the day moved instead


def test_a_level_with_no_clean_day_in_the_period_is_not_given(store):
    from app.share.periods import Period

    # Central TT, 17/08-06/09: active outlets above the region's total (Q4, overlap).
    week = Period(date(2026, 8, 24), date(2026, 8, 30), "week")
    f = {"region": "Central", "channel": "TT", "sku": "RTD-180"}
    r = q(store, "numeric_distribution", week, compare="previous", filters=f)
    assert r.total.value_now is None and r.total.missing_now == "incomplete"
    assert r.total.missing_before == "incomplete"
    assert [e.series for e in r.incomplete] == [{"region": "Central", "channel": "TT"}]


def test_active_outlets_by_region_adds_up(store, sales):
    r = q(store, "active_outlets", "last_week", filters={"sku": "RTD-180"}, by="region")
    assert len(r.rows) == 6
    mekong = next(x for x in r.rows if x.member == "Mekong")
    assert mekong.value_now == on_day(
        read("sales_daily"), "active_outlets_28d", CLEAN_DAY, sku={"RTD-180"}, region={"Mekong"}
    )
    assert sum(x.value_now for x in r.rows) == r.total.value_now


def test_active_outlets_without_a_product_is_given_per_product(store, sales):
    r = q(store, "active_outlets", "last_week", filters={"region": "HCMC"})
    assert r.total is None and r.by == "sku" and len(r.rows) == 7
    row = next(x for x in r.rows if x.member == "PWD-TIN400")
    assert row.value_now == on_day(
        read("sales_daily"), "active_outlets_28d", CLEAN_DAY, sku={"PWD-TIN400"}, region={"HCMC"}
    )


def test_distributor_stock_for_one_region(store, sellin):
    r = q(store, "distributor_stock", "last_week", filters={"region": "HCMC", "sku": "RTD-110"})
    assert r.compare == "previous"
    assert r.total.value_now == on_day(
        read("sellin_daily"), "distributor_stock_units", CLEAN_DAY, region={"HCMC"}, sku={"RTD-110"}
    )
    assert r.compare_at == [CLEAN_DAY - timedelta(days=7)]


def test_days_of_cover_needs_region_and_product(store, sellin):
    # Worked out from stock and sell-out; the file's own figure is rounded to 0.1 day and is
    # given per distributor, so it is not added up: pool the distributors (stock over the daily
    # sell-out each one's figure implies).
    r = q(store, "days_of_cover", "last_week", filters={"region": "Mekong", "sku": "RTD-180"})
    npps = [
        x
        for x in sellin
        if x["date"] == SUNDAY.isoformat() and x["region"] == "Mekong" and x["sku"] == "RTD-180"
    ]
    assert len(npps) == 2
    stock = sum(int(x["distributor_stock_units"]) for x in npps)
    daily_sold = sum(int(x["distributor_stock_units"]) / float(x["days_of_cover"]) for x in npps)
    assert r.total.value_now == pytest.approx(stock / daily_sold, abs=0.06)

    # Only a product: one row per region, and no total (days of cover do not add up).
    r = q(store, "days_of_cover", "last_week", filters={"sku": "RTD-180"})
    assert r.total is None and r.by == "region" and len(r.rows) == 6

    # Neither: too many rows, so the user is asked to choose.
    from app.share.tools import NeedsFilter

    with pytest.raises(NeedsFilter) as e:
        q(store, "days_of_cover", "last_week")
    assert e.value.dims == ["region", "sku"]


def test_level_four_week_average_is_the_average_of_four_levels(store, sales):
    days = [CLEAN_DAY - timedelta(days=7 * i) for i in (1, 2, 3, 4)]
    r = q(store, "active_outlets", "last_week", compare="l4w", filters={"sku": "RTD-110"})
    assert r.compare_at == days
    raw = read("sales_daily")
    expected = sum(on_day(raw, "active_outlets_28d", d, sku={"RTD-110"}) for d in days) / 4
    assert r.total.value_before == pytest.approx(expected)


def test_level_of_a_partial_week_is_the_latest_day(store, sales):
    r = q(store, "active_outlets", midweek(), filters={"sku": "RTD-180"})
    assert r.at == date(2026, 11, 12) and r.compare_at == [date(2025, 11, 13)]


# -- numeric distribution: active outlets over all outlets in that region and channel --


@pytest.fixture(scope="module")
def universe():
    return {
        (r["region"], r["channel"]): int(r["universe_outlets"]) for r in read("dim_region_channel")
    }


def test_numeric_distribution_for_one_region_and_channel(store, sales, universe):
    f = {"region": "Mekong", "channel": "TT", "sku": "RTD-180"}
    r = q(store, "numeric_distribution", "last_week", filters=f)
    active = on_day(sales, "active_outlets_28d", SUNDAY, **{k: {v} for k, v in f.items()})
    assert r.total.value_now == pytest.approx(active / universe[("Mekong", "TT")] * 100)
    assert r.at == SUNDAY


def test_numeric_distribution_leaves_out_channels_that_do_not_sell_the_product(
    store, sales, universe
):
    r = q(store, "numeric_distribution", "last_week", filters={"sku": "PWD-SACH22"})
    raw = read("sales_daily")
    rows = [x for x in raw if x["date"] == CLEAN_DAY.isoformat() and x["sku"] == "PWD-SACH22"]
    assert rows and not any(x["channel"] == "OOH" for x in rows)
    active = sum(int(x["active_outlets_28d"]) for x in rows)
    # Rows are one per distributor: count each region and channel once.
    outlets = sum(universe[k] for k in {(x["region"], x["channel"]) for x in rows})
    assert r.total.value_now == pytest.approx(active / outlets * 100)


def test_numeric_distribution_by_channel(store, sales, universe):
    r = q(store, "numeric_distribution", "last_week", filters={"sku": "RTD-180"}, by="channel")
    ooh = next(x for x in r.rows if x.member == "OOH")
    raw = read("sales_daily")
    active = on_day(raw, "active_outlets_28d", CLEAN_DAY, sku={"RTD-180"}, channel={"OOH"})
    outlets = sum(n for (_, ch), n in universe.items() if ch == "OOH")
    assert ooh.value_now == pytest.approx(active / outlets * 100)
    assert r.total is not None  # channels add up: one ratio of the sums


# -- monthly: one published month, "as of" that month ----------------------------------

SEPT = (date(2026, 9, 1), date(2026, 9, 30))  # latest month published; October is not out yet


def panel(rows, column, period_end, **match):
    return [
        float(r[column])
        for r in rows
        if r["period_end"] == period_end and all(r[k] in v for k, v in match.items())
    ]


@pytest.fixture(scope="module")
def pen():
    return read("penetration_monthly")


@pytest.fixture(scope="module")
def share():
    return read("share_monthly")


def test_penetration_without_a_month_is_the_latest_published(store, pen):
    r = q(store, "penetration", None, filters={"area": "Rural"})
    assert (r.period.start, r.period.end) == SEPT
    assert "latest_month_shown" in r.notes
    assert r.filters["panel_segment"] == ["Total Milo"]  # the default
    [now] = panel(pen, "penetration_pct", "2026-09-30", area={"Rural"}, segment={"Total Milo"})
    [then] = panel(pen, "penetration_pct", "2025-09-30", area={"Rural"}, segment={"Total Milo"})
    assert r.total.value_now == pytest.approx(now)
    assert r.total.value_before == pytest.approx(then)


def test_a_week_word_gets_the_latest_month(store):
    r = q(store, "penetration", "last_week", filters={"area": "Rural"})
    assert (r.period.start, r.period.end) == SEPT and "latest_month_shown" in r.notes


def test_a_month_not_yet_published_is_refused_with_the_latest(store):
    from app.share.tools import Refused

    with pytest.raises(Refused) as e:
        q(store, "penetration", "last_month", filters={"area": "Rural"})  # October
    assert e.value.kind == "no_data_for_period"
    assert (e.value.latest.start, e.value.latest.end) == SEPT


def test_an_earlier_month_is_answered(store, pen):
    from app.share.periods import month

    r = q(
        store,
        "purchase_frequency",
        month(2026, 6),
        compare="previous",
        filters={"area": "Urban 4 cities", "panel_segment": "RTD"},
    )
    assert r.notes == []
    [now] = panel(pen, "frequency", "2026-06-30", area={"Urban 4 cities"}, segment={"RTD"})
    [then] = panel(pen, "frequency", "2026-05-31", area={"Urban 4 cities"}, segment={"RTD"})
    assert (r.total.value_now, r.total.value_before) == (pytest.approx(now), pytest.approx(then))


def test_spend_per_buyer_by_panel_segment(store, pen):
    r = q(store, "spend_per_buyer", None, filters={"area": "Rural"}, by="panel_segment")
    assert {x.member for x in r.rows} == {"Total Milo", "RTD", "Powder"}
    assert r.total is None  # panel figures do not add up
    powder = next(x for x in r.rows if x.member == "Powder")
    [now] = panel(pen, "spend_per_buyer_vnd", "2026-09-30", area={"Rural"}, segment={"Powder"})
    assert powder.value_now == pytest.approx(now)


def test_volume_share_asks_back_or_lists(store, share):
    from app.share.tools import NeedsFilter

    with pytest.raises(NeedsFilter) as e:
        q(store, "volume_share", None)
    assert e.value.dims == ["region", "channel", "segment"]

    r = q(store, "volume_share", None, filters={"region": "Mekong", "channel": "TT"})
    assert r.by == "segment" and r.total is None
    rtd = next(x for x in r.rows if x.member == "RTD")
    [now] = [
        float(x["volume_share_pct"])
        for x in share
        if (x["period"], x["region"], x["channel"], x["segment"], x["category_basis"], x["brand"])
        == ("2026-09", "Mekong", "TT", "RTD", "narrow", "Milo")
    ]
    assert rtd.value_now == pytest.approx(now)


def test_share_exists_for_tt_and_mt_only(store):
    with pytest.raises(ValueError):
        q(
            store,
            "volume_share",
            None,
            filters={"region": "Mekong", "channel": "eCommerce", "segment": "RTD"},
        )


def test_four_week_average_is_not_offered_for_a_month(store):
    with pytest.raises(ValueError):
        q(store, "penetration", None, compare="l4w", filters={"area": "Rural"})


def share_of(rows, month, brand="Milo", basis="narrow", **match):
    """Σ(share % × category value) / Σ category value, from the CSV."""
    picked = [
        x
        for x in rows
        if x["period"] == month
        and x["brand"] == brand
        and x["category_basis"] == basis
        and all(x[k] in v for k, v in match.items())
    ]
    cat = sum(float(x["category_value_vnd"]) for x in picked)
    return sum(float(x["value_share_pct"]) * float(x["category_value_vnd"]) for x in picked) / cat


def test_value_share_of_one_cell_is_the_published_figure(store, share):
    f = {"region": "Mekong", "channel": "TT", "segment": "RTD"}
    r = q(store, "value_share", None, filters=f)
    assert r.filters["brand"] == ["Milo"] and r.filters["category_basis"] == ["narrow"]
    expected = share_of(share, "2026-09", **{k: {v} for k, v in f.items()})
    assert r.total.value_now == pytest.approx(expected)
    assert r.total.value_before == pytest.approx(
        share_of(share, "2025-09", **{k: {v} for k, v in f.items()})
    )


def test_value_share_across_regions_is_recalculated_from_values(store, share):
    south = {"HCMC", "Southeast", "Mekong"}
    r = q(store, "value_share", None, filters={"region": "South"})
    assert r.total.value_now == pytest.approx(share_of(share, "2026-09", region=south))
    # Not the plain average of the published percentages.
    cells = [
        float(x["value_share_pct"])
        for x in share
        if x["period"] == "2026-09"
        and x["brand"] == "Milo"
        and x["category_basis"] == "narrow"
        and x["region"] in south
    ]
    assert r.total.value_now != pytest.approx(sum(cells) / len(cells))


def test_value_share_by_brand(store, share):
    r = q(store, "value_share", None, by="brand")  # narrow category, the default
    assert r.total is None  # brands are not added up
    a = next(x for x in r.rows if x.member == "Competitor A")
    assert a.value_now == pytest.approx(share_of(share, "2026-09", brand="Competitor A"))

    # The wide category has only Milo and all others in the data.
    r = q(store, "value_share", None, filters={"category_basis": "wide"}, by="brand")
    assert {x.member for x in r.rows} == {"Milo", "All others"}
    assert sum(x.value_now for x in r.rows) == pytest.approx(100)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"metric": "no_such_metric"},
        {"metric": "sales", "filters": {"region": "Cần Thơ"}},
        {"metric": "sales", "filters": {"area": "Rural"}},
        {"metric": "sales", "compare": "next_year"},
        {"metric": "sales", "by": "brand"},
    ],
)
def test_values_outside_the_metric_list_are_rejected(store, kwargs):
    kwargs = {"period": "last_week", **kwargs}
    with pytest.raises(ValueError):
        q(store, **kwargs)


def test_an_ask_back_never_asks_for_a_dimension_the_question_named(store):
    from app.share.tools import NeedsFilter

    # Days of stock needs one region and one product; "miền Bắc" names two regions.
    with pytest.raises(NeedsFilter) as e:
        q(store, "days_of_cover", "yesterday", filters={"region": "NorthAll"})
    assert e.value.dims == ["sku"]


def test_months_one_by_one_with_a_total_only_when_it_adds_up(store):
    r = q(store, "sales", "last_3_months", filters={"region": "Mekong"})
    assert r.by == "month" and [x.member for x in r.rows] == ["2026-08", "2026-09", "2026-10"]
    assert r.total is not None  # a sum: the three months add up
    whole = q(store, "sales", r.period, filters={"region": "Mekong"}, by=None)
    assert sum(x.value_now for x in r.rows) == pytest.approx(r.total.value_now)
    assert whole.by == "month"  # the same question by its dates
    level = q(
        store, "days_of_cover", "last_3_months", filters={"region": "Hanoi", "sku": "RTD-180"}
    )
    assert level.total is None and level.rows[0].label == "Tháng 8/2026, ngày 31/08"


def test_days_of_cover_works_out_stock_over_the_14_days_of_sell_out_before(store, sales, sellin):
    day = date(2026, 11, 15)
    r = q(store, "days_of_cover", "yesterday", filters={"region": "Hanoi", "sku": "PWD-TIN400"})
    stock = on_day(sellin, "distributor_stock_units", day, region={"Hanoi"}, sku={"PWD-TIN400"})
    sold = sum(
        int(x["units"])
        for x in sales
        if "2026-11-01" <= x["date"] <= "2026-11-14"
        and (x["region"], x["channel"], x["sku"]) == ("Hanoi", "TT", "PWD-TIN400")
    )
    assert r.total.value_now == pytest.approx(stock / (sold / 14))


@pytest.mark.skipif(not (RAW / "sellin_daily.csv").exists(), reason="data/raw not generated")
def test_days_of_cover_is_the_same_when_a_region_has_two_distributors(tmp_path, store):
    """The new data (scripts/gendata.py) has two distributors per region in TT, each with
    its own row and its own days of cover. Splitting a region in two must not change its
    days of cover (adding the two rows' figures doubled it)."""
    import shutil

    import duckdb

    from app.share.store import Store

    for f in RAW.glob("*.csv"):
        shutil.copy(f, tmp_path / f.name)
    duckdb.sql(
        f"""COPY (
            SELECT * EXCLUDE (distributor_stock_units, npp_id), round(distributor_stock_units * 0.6)
                AS distributor_stock_units, npp_id || '-A' AS npp_id
                FROM read_csv('{RAW}/sellin_daily.csv')
            UNION ALL
            SELECT * EXCLUDE (distributor_stock_units, npp_id), distributor_stock_units
                - round(distributor_stock_units * 0.6) AS distributor_stock_units,
                npp_id || '-B' FROM read_csv('{RAW}/sellin_daily.csv')
        ) TO '{tmp_path}/sellin_daily.csv' (HEADER)"""
    )
    dim = f"read_csv('{RAW}/dim_distributor.csv')"
    duckdb.sql(  # the new codes are known (and so are the old ones), or the gate drops them
        f"""COPY (SELECT * FROM {dim}
            UNION ALL SELECT npp_id || '-A', * EXCLUDE (npp_id) FROM {dim}
            UNION ALL SELECT npp_id || '-B', * EXCLUDE (npp_id) FROM {dim})
            TO '{tmp_path}/dim_distributor.csv' (HEADER)"""
    )
    split = Store(raw_dir=tmp_path)
    for region, sku in (("Hanoi", "RTD-180"), ("Southeast", "RTD-110"), ("Mekong", "PWD-SACH22")):
        args = ("days_of_cover", "yesterday")
        kw = {"filters": {"region": region, "sku": sku}}
        one, two = q(store, *args, **kw), q(split, *args, **kw)
        assert two.total.value_now == pytest.approx(one.total.value_now)
        assert two.total.value_before == pytest.approx(one.total.value_before)


# -- what the gate left out of a lookup (cases Q1 and Q3) --


def test_region_sales_leave_out_the_distributor_that_sent_no_rows_and_say_so(store, sales):
    r = q(store, "sales", "last_week", filters={"region": "HCMC"})
    assert r.total.value_now == total(sales, "net_value_vnd", *WEEK46, region={"HCMC"})
    assert [(e.rule, e.series["npp_id"]) for e in r.dropped] == [("missing_days", "NPP-HCMC-01")]
    assert r.dropped[0].days == [date(2026, 11, 14), date(2026, 11, 15)]


def test_a_region_with_no_faulty_distributor_drops_nothing(store):
    assert q(store, "sales", "last_week", filters={"region": "Central"}).dropped == []


def test_months_one_by_one_say_what_was_left_out_too(store):
    from app.share.periods import Period

    months = Period(date(2026, 3, 1), date(2026, 4, 30), "months")
    r = q(store, "volume", months, filters={"region": "Southeast"})
    assert r.by == "month"
    assert {e.rule for e in r.dropped} == {"unit_mismatch"}
    assert {e.series["npp_id"] for e in r.dropped} == {"NPP-Southeast-02"}
    # Cartons spoil units only: sales value keeps the distributor (Q3).
    assert q(store, "sales", months, filters={"region": "Southeast"}).dropped == []


# -- a faulty distributor goes out of the reads that hold its bad days, and of their comparison --

WEEK45 = (date(2026, 11, 2), date(2026, 11, 8))


def test_two_weeks_compared_both_leave_out_the_distributor_bad_in_one(store):
    r = q(store, "sales", "last_week", compare="previous", filters={"region": "HCMC"})
    kept = [x for x in read("sales_daily") if x["npp_id"] != "NPP-HCMC-01"]  # Q1, 14-15 Nov
    assert r.total.value_now == total(kept, "net_value_vnd", *WEEK46, region={"HCMC"})
    assert r.total.value_before == total(kept, "net_value_vnd", *WEEK45, region={"HCMC"})
    assert [e.series["npp_id"] for e in r.dropped] == ["NPP-HCMC-01"]


def test_a_month_with_no_bad_days_keeps_every_distributor_and_says_nothing(store):
    from app.share.periods import month

    r = q(store, "sales", month(2026, 10))
    raw = read("sales_daily")
    assert r.total.value_now == total(raw, "net_value_vnd", date(2026, 10, 1), date(2026, 10, 31))
    assert r.total.value_before == total(
        raw, "net_value_vnd", date(2025, 10, 1), date(2025, 10, 31)
    )
    assert r.dropped == []


def test_days_of_cover_leaves_a_distributor_out_of_stock_when_it_is_out_of_sales(store):
    from app.share.periods import Period

    # NPP-Hanoi-02 sent no sales 20/07-15/08 (Q5) but its stock was sent: out of both sides.
    day = date(2026, 8, 5)
    r = q(store, "days_of_cover", Period(day, day, "day"), compare="none",
          filters={"region": "Hanoi", "sku": "RTD-180"})  # fmt: skip
    stock = sum(
        int(x["distributor_stock_units"])
        for x in read("sellin_daily")
        if x["date"] == day.isoformat() and x["sku"] == "RTD-180" and x["npp_id"] == "NPP-Hanoi-01"
    )
    sold = total(
        [x for x in read("sales_daily") if x["npp_id"] == "NPP-Hanoi-01"],
        "units", day - timedelta(days=14), day - timedelta(days=1),
        region={"Hanoi"}, sku={"RTD-180"}, channel={"TT"},
    )  # fmt: skip
    assert r.total.value_now == pytest.approx(stock / (sold / 14))
    assert {e.series["npp_id"] for e in r.dropped} == {"NPP-Hanoi-02"}


# -- the lookups from the review of 17/11/2026, pinned to their right values --


def _period(start, end, kind="range"):
    from app.share.periods import Period

    return Period(start, end, kind)


def test_review_distribution_reads_the_clean_day_not_one_distributor(store, universe):
    # Was 21.0% vs 21.0%, "unchanged": NPP-HCMC-01 left out of the numerator only.
    f = {"region": "HCMC", "channel": "TT", "sku": "RTD-180"}
    r = q(store, "numeric_distribution", "last_week", compare="previous", filters=f)
    assert r.at == CLEAN_DAY and r.compare_at == [CLEAN_DAY - timedelta(days=7)]
    one = {k: {v} for k, v in f.items()}
    active = on_day(read("sales_daily"), "active_outlets_28d", CLEAN_DAY, **one)
    assert r.total.value_now == pytest.approx(active / universe[("HCMC", "TT")] * 100)
    assert r.total.value_now > 50


def test_review_most_of_a_region_channel_missing_is_refused(store):
    # Was -6.6%, then +7.2% on the 40% left: NPP-HCMC-01 is most of HCMC TT.
    from app.share.tools import Refused

    with pytest.raises(Refused) as x:
        q(
            store,
            "sales",
            "last_week",
            compare="previous",
            filters={"region": "HCMC", "channel": "TT"},
        )
    assert x.value.kind == "too_much_left_out" and "NPP-HCMC-01" in x.value.extra[0]


def test_review_unknown_code_by_product_keeps_the_distributor(store):
    # Was a raw MILO180-X row; then the whole of NPP-Mekong-02 went (every product ~40% low).
    june = _period(date(2026, 6, 1), date(2026, 6, 30), "month")
    r = q(store, "sales", june, filters={"region": "Mekong", "channel": "TT"}, by="sku")
    raw = read("sales_daily")
    mekong = {"region": {"Mekong"}, "channel": {"TT"}}
    assert UNKNOWN_SKU not in [x.member for x in r.rows]
    tin = next(x for x in r.rows if x.member == "PWD-TIN400")
    assert tin.value_now == total(raw, "net_value_vnd", june.start, june.end, sku={"PWD-TIN400"},
                                  **mekong)  # fmt: skip
    assert [e.rule for e in r.dropped] == ["unknown_code"]


def test_review_a_day_loaded_twice_counts_once(store):
    # Was -13.5%: the whole of 14/07 dropped. One copy of each row is counted now.
    week = _period(date(2026, 7, 13), date(2026, 7, 19), "week")
    f = {"region": "Southeast", "channel": "eCommerce"}
    r = q(store, "sales", week, compare="previous", filters=f)
    seen, once = set(), []
    for x in read("sales_daily"):
        key = (x["date"], x["region"], x["channel"], x["sku"], x["npp_id"])
        if key not in seen:
            seen.add(key)
            once.append(x)
    match = {"region": {"Southeast"}, "channel": {"eCommerce"}}
    assert r.total.value_now == total(once, "net_value_vnd", week.start, week.end, **match)
    assert r.total.value_now < total(read("sales_daily"), "net_value_vnd", week.start, week.end,
                                     **match)  # fmt: skip
    assert [e.rule for e in r.dropped] == ["loaded_twice"]


@pytest.mark.parametrize(
    "f, now, before",
    [
        # Central TT overlap (Q4) spoils outlets, not sales: was -50.3%
        ({"region": "Central", "channel": "TT"}, (date(2026, 8, 1), date(2026, 8, 31)),
         (date(2026, 7, 1), date(2026, 7, 31))),
        # Southeast cartons (Q3) spoil units, not value
        ({"region": "Southeast", "channel": "TT"}, (date(2026, 3, 1), date(2026, 3, 31)),
         (date(2026, 2, 1), date(2026, 2, 28))),
    ],
)  # fmt: skip
def test_review_value_is_kept_when_only_another_column_is_faulty(store, f, now, before):
    r = q(store, "sales", _period(*now, "month"), compare="previous", filters=f)
    raw = read("sales_daily")
    match = {k: {v} for k, v in f.items()}
    assert r.total.value_now == total(raw, "net_value_vnd", *now, **match)
    assert r.total.value_before == total(raw, "net_value_vnd", *before, **match)
    assert r.dropped == [] and r.incomplete == []
