"""Watch baselines (ADR 0002): three expected values for a week, a flag against each, and a
history that leaves out the weeks that would teach the baselines the wrong level."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.share.store import TABLES, Excluded, Store
from app.watch.baseline import is_tet_week, run_series, scope_weeks

KW = {"min_pct": 0.10, "k_sigma": 2.0, "sigma_weeks": 52, "lam": 2}
TET = [date(2024, 2, 10), date(2025, 1, 29), date(2026, 2, 17)]
WEEK = date(2026, 11, 16)  # a Monday, far from Tết


def no_promo(week: date) -> bool:
    return False


def flat(start: date, end: date, value: float = 100.0) -> dict[date, float]:
    """One value per Monday from `start` to `end`, both Mondays."""
    return {start + timedelta(weeks=i): value for i in range((end - start).days // 7 + 1)}


def weeks_of(values: dict[date, float], units: float = 1.0) -> dict:
    return {w: {"net_value_vnd": v, "buying_outlets": 1, "units": units} for w, v in values.items()}


def run(values, week=WEEK, promo=no_promo, tet=TET, **over):
    """The evaluation of `week`, after one forward pass over `values` ({monday: net value})."""
    return run_series(weeks_of(values), promo, tet, week, **KW | over)[week]


def value_flags(values, **kw):
    return {f.name: f for f in run(values, **kw).metrics["value"].flags}


def test_clear_drop_is_flagged_below_by_all_three():
    values = flat(date(2024, 1, 1), WEEK - timedelta(weeks=1)) | {WEEK: 50.0}
    ev = run(values)
    assert ev.metrics["value"].actual == 50.0
    assert [f.name for f in ev.metrics["value"].flags] == ["yoy", "l4w", "seasonal"]
    for f in ev.metrics["value"].flags:
        assert f.baseline == pytest.approx(100.0)
        assert f.ratio == pytest.approx(-0.5)
        assert f.threshold == pytest.approx(0.10)  # no noise in history: min_pct
        assert f.direction == -1
    assert ev.metrics["value"].direction == -1  # the gate: 3 of 3
    assert ev.dirty and not ev.tet


def test_flat_series_is_within_threshold():
    ev = run(flat(date(2024, 1, 1), WEEK))
    assert [f.direction for f in ev.metrics["value"].flags] == [0, 0, 0]
    assert [f.ratio for f in ev.metrics["value"].flags] == [pytest.approx(0.0)] * 3
    assert not ev.dirty


def test_missing_history_gives_no_baseline_and_no_direction():
    values = flat(WEEK - timedelta(weeks=10), WEEK - timedelta(weeks=1)) | {WEEK: 50.0}
    f = value_flags(values)
    assert f["l4w"].direction == -1
    for name in ("yoy", "seasonal"):
        assert (f[name].baseline, f[name].ratio, f[name].direction) == (None, None, 0)
    assert run(values).metrics["value"].direction == 0  # one baseline of three: no gate


def test_l4w_needs_two_clean_weeks():
    one = flat(WEEK - timedelta(weeks=1), WEEK - timedelta(weeks=1)) | {WEEK: 50.0}
    assert value_flags(one)["l4w"].baseline is None
    two = flat(WEEK - timedelta(weeks=2), WEEK - timedelta(weeks=1)) | {WEEK: 50.0}
    assert value_flags(two)["l4w"].baseline == pytest.approx(100.0)


def test_noisy_history_raises_the_threshold():
    # 80, 120, 80, ...: the 4-week mean is always 100, so every past ratio is +-0.2, and the
    # median absolute deviation is 0.2: sigma = 1.4826 x 0.2.
    values = {WEEK - timedelta(weeks=i): (80.0 if i % 2 else 120.0) for i in range(1, 61)}
    values[WEEK] = 100.0
    assert value_flags(values, tet=[])["l4w"].threshold == pytest.approx(2.0 * 1.4826 * 0.2)


def test_a_few_wild_weeks_do_not_raise_the_threshold():
    values = flat(date(2024, 1, 1), WEEK - timedelta(weeks=1)) | {WEEK: 100.0}
    for i in (3, 9, 20):  # three one-off spikes
        values[WEEK - timedelta(weeks=i)] = 1000.0
    assert value_flags(values, tet=[])["l4w"].threshold == pytest.approx(0.10)


def test_yoy_follows_tet_not_the_week_number():
    this_week = date(2026, 2, 16)  # holds Tết 2026 (17/02)
    lunar_match = date(2025, 1, 27)  # holds Tết 2025 (29/01)
    week_number_match = date(2025, 2, 17)  # 364 days back
    values = {lunar_match: 300.0, week_number_match: 50.0, this_week: 100.0}
    assert value_flags(values, week=this_week)["yoy"].baseline == 300.0
    assert value_flags(values, week=this_week, tet=[])["yoy"].baseline == 50.0  # plain 364 days


def test_a_week_flagged_earlier_is_not_history():
    values = flat(date(2024, 1, 1), WEEK - timedelta(weeks=1)) | {WEEK: 100.0}
    flagged = WEEK - timedelta(weeks=3)
    values[flagged] = 500.0  # all three baselines flag it: the gate passes
    assert run(values, week=flagged).dirty
    # l4w would be 200 with that week in it
    assert value_flags(values)["l4w"].baseline == pytest.approx(100.0)


def test_a_promotion_week_is_not_history():
    values = flat(date(2024, 1, 1), WEEK - timedelta(weeks=1)) | {WEEK: 100.0}
    promo_week = WEEK - timedelta(weeks=2)
    values[promo_week] = 105.0  # inside the threshold: only the promotion makes it dirty

    def on_promo(week: date) -> bool:
        return week == promo_week

    assert run(values, week=promo_week, promo=on_promo).dirty
    assert value_flags(values, promo=on_promo)["l4w"].baseline == pytest.approx(100.0)
    assert value_flags(values)["l4w"].baseline == pytest.approx(101.25)  # control: no promotion


def test_tet_weeks_never_alert_and_are_not_history():
    assert is_tet_week(date(2026, 2, 16), TET)  # holds 17/02
    assert is_tet_week(date(2026, 2, 23), TET)  # holds 23/02, the 7th day
    assert not is_tet_week(date(2026, 2, 9), TET)
    assert not is_tet_week(date(2026, 3, 2), TET)
    values = flat(date(2024, 1, 1), date(2026, 3, 2))
    values[date(2026, 2, 16)] = values[date(2026, 2, 23)] = 10.0
    ev = run(values, week=date(2026, 2, 16))
    assert ev.tet and ev.dirty and ev.metrics["value"].direction == 0
    assert any(f.direction == -1 for f in ev.metrics["value"].flags)  # it is only not alerted
    after = value_flags(values, week=date(2026, 3, 2))
    assert after["l4w"].baseline == pytest.approx(100.0)  # not 10 from the Tết weeks


def test_seasonal_does_not_follow_l4w():
    # the last 4 weeks are 8% higher: within the threshold, so they count as history
    values = flat(date(2024, 1, 1), WEEK - timedelta(weeks=1)) | {WEEK: 100.0}
    for i in range(1, 5):
        values[WEEK - timedelta(weeks=i)] = 108.0
    f = value_flags(values)
    assert f["l4w"].baseline == pytest.approx(108.0)
    # last year's level (100) times the trend of the last 13 weeks, 4 of them 8% higher
    assert f["seasonal"].baseline == pytest.approx(100.0 * (9 * 100 + 4 * 108) / 1300)


def test_seasonal_does_not_move_when_only_l4w_history_moves():
    def seasonal_and_l4w(last_four: float):
        values = flat(date(2024, 1, 1), WEEK - timedelta(weeks=1)) | {WEEK: 100.0}
        for i in range(1, 5):
            values[WEEK - timedelta(weeks=i)] = last_four
            del values[
                WEEK - timedelta(weeks=i + 52)
            ]  # no pair for these 4: the trend ignores them
        f = value_flags(values)
        return f["l4w"].baseline, f["seasonal"].baseline

    l4w_flat, seasonal_flat = seasonal_and_l4w(100.0)
    l4w_up, seasonal_up = seasonal_and_l4w(108.0)
    assert (l4w_flat, l4w_up) == (pytest.approx(100.0), pytest.approx(108.0))
    assert seasonal_flat == pytest.approx(100.0) == seasonal_up


def test_seasonal_needs_six_pairs_of_weeks():
    # a week and the week a year back: of the last 13 weeks, those back to 6 weeks have one
    five = flat(WEEK - timedelta(weeks=57), WEEK - timedelta(weeks=1)) | {WEEK: 100.0}
    assert value_flags(five)["seasonal"].baseline is None
    six = flat(WEEK - timedelta(weeks=58), WEEK - timedelta(weeks=1)) | {WEEK: 100.0}
    assert value_flags(six)["seasonal"].baseline == pytest.approx(100.0)


def test_price_is_a_second_series_of_value_per_unit():
    weeks = weeks_of(flat(date(2024, 1, 1), WEEK))  # value flat, 1 unit a week...
    weeks[WEEK]["units"] = 2.0  # ...then 2: the net price halves, the value does not move
    ev = run_series(weeks, no_promo, TET, WEEK, **KW)[WEEK]
    assert ev.metrics["value"].direction == 0
    price = ev.metrics["price"]
    assert price.actual == pytest.approx(50.0)
    assert [f.baseline for f in price.flags] == [pytest.approx(100.0)] * 3
    assert price.direction == -1
    assert ev.dirty  # a price gate passing makes the week dirty too


def make_store(tmp_path, rows: list[str]) -> Store:
    cols = "date,region,channel,sku,npp_id,net_value_vnd,buying_outlets,units\n"
    for name in TABLES:  # Store loads every table; only sales_daily matters here
        text = cols + "\n".join(rows) if name == "sales_daily" else "period\n2026-01"
        (tmp_path / f"{name}.csv").write_text(text + "\n", encoding="utf-8")
    return Store(raw_dir=tmp_path)


DAYS = [date(2026, 11, 2) + timedelta(days=i) for i in range(14)]  # two full weeks
MON1, MON2 = DAYS[0], DAYS[7]


def test_scope_weeks_sums_weeks_per_sku_and_drops_an_excluded_npp_whole(tmp_path):
    rows = [
        f"{d},HCMC,{ch},{sku},{npp},100,5,2"
        for d in DAYS
        for ch, npp in [("TT", "A"), ("TT", "B"), ("MT", "")]
        for sku in ("RTD-180", "RTD-110")
    ]
    store = make_store(tmp_path, rows)
    gone = Excluded("sales_daily", "missing_days", "", {"region": "HCMC", "npp_id": "A"}, [DAYS[1]])

    out = scope_weeks(store, DAYS[0], DAYS[-1], excluded=[gone])

    # NPP A is gone from both weeks, not only on its bad day: like for like
    week = {"net_value_vnd": 700, "buying_outlets": 35, "units": 14}
    assert out[("HCMC", "TT", "RTD-180")][MON1] == week
    assert out[("HCMC", "TT", "RTD-110")][MON2] == week
    assert out[("HCMC", "MT", "RTD-180")][MON1]["net_value_vnd"] == 700  # no distributor: kept


def test_scope_weeks_drops_whole_weeks_of_a_scope_level_exclusion(tmp_path):
    rows = [
        f"{d},{region},MT,{sku},,100,5,2"
        for d in DAYS
        for region in ("Central", "Hanoi")
        for sku in ("RTD-180", "RTD-110")
    ]
    store = make_store(tmp_path, rows)
    series = {"region": "Central", "channel": "MT"}
    bad = Excluded("sales_daily", "missing_days", "", series, [DAYS[9]])

    out = scope_weeks(store, DAYS[0], DAYS[-1], excluded=[bad])

    for sku in ("RTD-180", "RTD-110"):  # every SKU of the scope loses the week of the bad day
        assert list(out[("Central", "MT", sku)]) == [MON1]
        assert list(out[("Hanoi", "MT", sku)]) == [MON1, MON2]

    # Read around, not left out: a day loaded twice (one copy is kept) and an outlet overlap
    # (Watch does not read outlets).
    for harmless in (
        Excluded("sales_daily", "loaded_twice", "", series, [DAYS[9]]),
        Excluded(
            "sales_daily", "impossible_value", "x", series, [DAYS[9]], ("active_outlets_28d",)
        ),
    ):
        out = scope_weeks(store, DAYS[0], DAYS[-1], excluded=[harmless])
        assert list(out[("Central", "MT", "RTD-180")]) == [MON1, MON2]


def test_scope_weeks_drops_the_weeks_that_hold_an_unknown_code_of_the_scope(tmp_path):
    # NPP A of Central TT sends its RTD-180 on day 9 as the code X: no SKU can be given the volume,
    # so Central TT (every SKU, both distributors) cannot be compared that week, and only that week.
    rows = [
        f"{d},{region},{ch},{sku},{npp},100,5,2"
        for d in DAYS
        for region, ch, npp in [
            ("Central", "TT", "A"),
            ("Central", "TT", "B"),
            ("Central", "MT", ""),
            ("Hanoi", "TT", "A"),
        ]
        for sku in ("RTD-180", "RTD-110")
    ]
    store = make_store(tmp_path, rows)
    series = {"region": "Central", "channel": "TT", "npp_id": "A", "sku": "X"}
    unknown = Excluded("sales_daily", "unknown_code", "sku", series, [DAYS[9]])

    out = scope_weeks(store, DAYS[0], DAYS[-1], excluded=[unknown])

    for sku in ("RTD-180", "RTD-110"):
        assert list(out[("Central", "TT", sku)]) == [MON1]  # the week of day 9 is not compared
        assert list(out[("Central", "MT", sku)]) == [MON1, MON2]  # another channel: as before
        assert list(out[("Hanoi", "TT", sku)]) == [MON1, MON2]  # another region: as before
    # the weeks that stay are whole, nothing of NPP A or B is taken out of them
    assert out[("Central", "TT", "RTD-180")][MON1]["net_value_vnd"] == 1400
