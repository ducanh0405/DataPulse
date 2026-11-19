"""The 12-week trend and the three-baselines table of each incident (Watch alert detail)."""

from __future__ import annotations

import statistics
from datetime import date, timedelta

import pytest

from app.share.settings import config
from app.share.store import RAW, Store
from app.watch import brief as brief_module
from app.watch.baseline import NAMES, BaselineFlag, MetricEval, WeekEval
from app.watch.brief import BaselineItem, Breakdown, _breakdown, _detail, _Hit, _hit, build_brief

WEEK = date(2026, 11, 9)  # a Monday
KEY = ("Hanoi", "MT", "PWD-BAG285")
MONDAYS = [WEEK - timedelta(weeks=i) for i in range(11, -1, -1)]  # 12 Mondays, oldest first


def flags(yoy, l4w, seasonal, dirs=(-1, 0, -1)) -> list[BaselineFlag]:
    return [
        BaselineFlag(n, b, None, None, d)
        for n, b, d in zip(NAMES, (yoy, l4w, seasonal), dirs, strict=True)
    ]


def evals(metric="value", skip=None) -> dict:
    """Two weeks before the 12 and the 12 themselves: actual 100 + i, yoy 200, l4w missing in the
    first week, seasonal 300; only the last week passes the gate (the others have direction 0)."""
    out = {}
    for i, m in enumerate([WEEK - timedelta(weeks=13), WEEK - timedelta(weeks=12), *MONDAYS]):
        last = m == WEEK
        fl = flags(200.0, None if i == 2 else 150.0, 300.0, (-1, 0, -1) if last else (0, 0, 0))
        out[m] = WeekEval(False, False, {metric: MetricEval(100.0 + i, fl, -1 if last else 0)})
    if skip:
        del out[skip]
    return out


def weeks(units=10) -> dict:
    return {m: {"units": units} for m in evals()}


def test_hit_trend_has_12_weeks_oldest_first_and_the_mean_of_the_known_baselines():
    hit = _hit(KEY, "value", weeks(), evals(), WEEK)
    assert [t[0] for t in hit.trend] == MONDAYS
    # first of the 12 has l4w missing: mean of yoy and seasonal only
    assert hit.trend[0] == (MONDAYS[0], 102.0, 250.0)
    # the others: mean of the three
    assert hit.trend[-1] == (WEEK, 113.0, pytest.approx((200 + 150 + 300) / 3))
    assert hit.trend[-1][1] == hit.actual


def test_hit_trend_is_none_for_a_missing_week_and_for_no_baseline():
    hit = _hit(KEY, "value", weeks(), evals(skip=MONDAYS[3]), WEEK)
    assert hit.trend[3] == (MONDAYS[3], None, None)
    ev = evals()
    ev[MONDAYS[5]] = WeekEval(False, False, {"value": MetricEval(7.0, flags(None, None, None), 0)})
    assert _hit(KEY, "value", weeks(), ev, WEEK).trend[5] == (MONDAYS[5], 7.0, None)


def test_hit_trend_and_items_of_price_are_times_the_weeks_units():
    hit = _hit(KEY, "price", weeks(units=10), evals("price"), WEEK)
    assert hit.trend[-1] == (WEEK, 1130.0, pytest.approx(10 * 650 / 3))
    assert hit.actual == 1130.0
    assert hit.items[0] == BaselineItem("yoy", 2000.0, True)


def test_hit_items_are_the_three_baselines_with_their_own_direction():
    hit = _hit(KEY, "value", weeks(), evals(), WEEK)
    assert hit.items == (
        BaselineItem("yoy", 200.0, True),
        BaselineItem("l4w", 150.0, False),  # direction 0: it does not agree with the gate
        BaselineItem("seasonal", 300.0, True),
    )
    assert hit.agreed == ("yoy", "seasonal")  # the headline's rule is untouched


def test_hit_item_without_a_baseline_has_no_expected_and_does_not_agree():
    ev = evals()
    ev[WEEK] = WeekEval(
        False, False, {"value": MetricEval(113.0, flags(None, 150.0, 300.0, (0, -1, -1)), -1)}
    )
    hit = _hit(KEY, "value", weeks(), ev, WEEK)
    assert hit.items[0] == BaselineItem("yoy", None, False)


def make_hit(sku, trend, items) -> _Hit:
    return _Hit(
        "Hanoi", "MT", sku, "value", {}, -1, 0.0, 0.0, (), WEEK, frozenset(),
        trend=tuple(trend), items=tuple(items),
    )  # fmt: skip


def test_detail_sums_the_skus_per_week_and_per_baseline():
    a = make_hit("A", [(WEEK, 10.0, 20.0)], [BaselineItem("yoy", 5.0, True)])
    b = make_hit("B", [(WEEK, 1.0, 2.0)], [BaselineItem("yoy", 7.0, True)])
    trend, items = _detail([a, b])
    assert trend == ((WEEK, 11.0, 22.0),)
    assert items == (BaselineItem("yoy", 12.0, True),)


def test_detail_has_no_partial_sum_when_one_sku_lacks_a_value():
    a = make_hit("A", [(WEEK, 10.0, None)], [BaselineItem("yoy", None, True)])
    b = make_hit("B", [(WEEK, None, 2.0)], [BaselineItem("yoy", 7.0, True)])
    trend, items = _detail([a, b])
    assert trend == ((WEEK, None, None),)
    assert items == (BaselineItem("yoy", None, True),)


def test_detail_baseline_agrees_only_when_it_agrees_for_every_sku():
    a = make_hit("A", [], [BaselineItem("yoy", 5.0, True), BaselineItem("l4w", 5.0, True)])
    b = make_hit("B", [], [BaselineItem("yoy", 5.0, True), BaselineItem("l4w", 5.0, False)])
    _, items = _detail([a, b])
    assert [(i.key, i.agrees) for i in items] == [("yoy", True), ("l4w", False)]


@pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="data/raw missing")
def test_real_demo_brief_incidents_carry_trend_and_baselines(tmp_path):
    cfg = config()["watch"]
    brief = build_brief(Store(), cfg["run_date"], cfg, tmp_path)
    assert brief.incidents
    for i in brief.incidents:
        assert len(i.trend) == 12
        assert [t[0] for t in i.trend] == MONDAYS
        assert i.trend[-1][1] == pytest.approx(i.actual, abs=1)
        assert [b.key for b in i.baseline_items] == list(NAMES)
        assert sum(b.agrees for b in i.baseline_items) <= len(i.agreed)
    (hanoi,) = [i for i in brief.incidents if i.region == "Hanoi" and "PWD-BAG285" in i.skus]
    assert all(b.agrees for b in hanoi.baseline_items)


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    """The 16/11 brief, and for each value incident the cause split's reference total (the mean of
    the clean weeks it compares with), taken from the inputs of the cause split itself."""
    seen = []
    real = brief_module._cause

    def spy(weeks, week_start, clean, clear_share):
        recent = brief_module._recent(weeks, week_start, clean)
        ref = statistics.fmean(weeks[w]["net_value_vnd"] for w in recent) if recent else None
        seen.append((weeks[week_start]["net_value_vnd"], ref))
        return real(weeks, week_start, clean, clear_share)

    cfg = config()["watch"]
    brief_module._cause = spy
    try:
        out = build_brief(Store(), cfg["run_date"], cfg, tmp_path_factory.mktemp("log"))
    finally:
        brief_module._cause = real
    return out, seen


def reference_of(seen, incident) -> float:
    (ref,) = [r for actual, r in seen if actual == pytest.approx(incident.actual, abs=1)]
    return ref


def steps_of(bd) -> list[float]:
    return [bd.top_change] + ([bd.others] if bd.others is not None else [])


@pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="data/raw missing")
def test_every_real_breakdown_adds_up_to_the_actual_from_the_reference(demo):
    brief, seen = demo
    assert any(i.breakdown for i in brief.incidents)
    for i in brief.incidents:
        bd = i.breakdown
        if bd is None:
            continue
        assert i.metric == "value"
        assert bd.start + sum(steps_of(bd)) == pytest.approx(bd.end, abs=1e-6)
        assert bd.end == pytest.approx(i.actual, abs=1)
        assert bd.start == pytest.approx(reference_of(seen, i), abs=1)


@pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="data/raw missing")
def test_real_southeast_tt_breakdown_is_by_distributor_led_by_the_one_in_the_answer_key(demo):
    brief, _ = demo
    (i,) = [i for i in brief.incidents if i.region == "Southeast" and i.channel == "TT"]
    assert len(i.skus) == 3
    assert i.breakdown.by == "npp"
    assert i.breakdown.top == "NPP-Southeast-01"
    assert i.breakdown.top_change < 0
    # NPP-Southeast-02 is left out of Watch's read (a unit_mismatch spoils `units`): one member
    assert i.breakdown.others is None


@pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="data/raw missing")
def test_real_hanoi_mt_breakdown_is_by_sku_with_no_others_step(demo):
    brief, _ = demo
    (i,) = [i for i in brief.incidents if i.region == "Hanoi" and "PWD-BAG285" in i.skus]
    assert i.breakdown.by == "sku" and i.breakdown.top == "PWD-BAG285"
    assert i.breakdown.others is None


@pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="data/raw missing")
def test_real_hcmc_mt_incident_has_a_breakdown_that_reconciles(demo):
    brief, _ = demo
    (i,) = [i for i in brief.incidents if i.region == "HCMC" and i.channel == "MT"]
    bd = i.breakdown
    print("HCMC MT", bd)
    assert bd is not None and bd.by in ("npp", "sku")
    assert bd.start + sum(steps_of(bd)) == pytest.approx(i.actual, abs=1)


class FakeStore:
    """aggregate() gives the rows it was built with, whatever the arguments."""

    def __init__(self, rows):
        self.rows = rows

    def aggregate(self, *args, **kw):
        return self.rows


def row(day, npp, sku, value):
    return {"date": day, "npp_id": npp, "sku": sku, "net_value_vnd": value}


RECENT = [WEEK - timedelta(weeks=1), WEEK - timedelta(weeks=2)]


def breakdown(rows, direction=-1, actual=None, reference=None):
    return _breakdown(
        FakeStore(rows), "Hanoi", "TT", ("A",), WEEK, RECENT, direction, [], actual, reference
    )


def test_breakdown_takes_the_largest_member_in_the_direction_and_sums_the_others():
    rows = [
        row(RECENT[0], "N1", "A", 100), row(RECENT[1], "N1", "A", 300), row(WEEK, "N1", "A", 50),
        row(RECENT[0], "N2", "A", 40), row(RECENT[1], "N2", "A", 60), row(WEEK, "N2", "A", 20),
        row(RECENT[0], "N3", "A", 10), row(WEEK, "N3", "A", 30),  # absent in one week: a zero
    ]  # fmt: skip
    # starts 200, 50, 5; ends 50, 20, 30; changes -150, -30, +25
    assert breakdown(rows, -1, 100, 255) == Breakdown("npp", 255.0, "N1", -150.0, -5.0, 100)
    assert breakdown(rows, 1, 100, 255).top == "N3"  # the rise: the member that rose most


def test_breakdown_is_by_sku_when_a_row_names_no_distributor_and_has_no_others_for_one_member():
    rows = [row(RECENT[0], "", "A", 100), row(RECENT[1], "", "A", 200), row(WEEK, "", "A", 90)]
    assert breakdown(rows, -1, 90, 150) == Breakdown("sku", 150.0, "A", -60.0, None, 90)


def test_breakdown_is_none_when_it_does_not_add_up_to_the_actual_or_the_reference():
    rows = [
        row(RECENT[0], "N1", "A", 100),
        row(RECENT[1], "N1", "A", 200),
        row(WEEK, "N1", "A", 90),
    ]
    assert breakdown(rows, -1, 90, 150) is not None
    assert breakdown(rows, -1, 95, 150) is None  # the incident's actual is 5 VND off
    assert breakdown(rows, -1, 90, 140) is None  # the cause split's reference is 10 VND off
    assert breakdown([], -1, 0, 0) is None
