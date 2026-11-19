"""Watch on the real demo data against the answer key (data/answer_key): the planted incidents are
found, data faults and promotions are not read as business moves, Tet and quiet weeks give no
false alarm. The key is read here only, never by the engine.

Left out on purpose: I04 (a data fault, tested in test_quality.py), I05, I15 (read sell-in, which
Watch does not read), S01 (a monthly panel), I12 and Q4 (only a doubled day and the outlet count,
tested on synthetic data) and I13 (dropped). I16-I18 are found already in test_watch.py; the
NPP behind I17 is tested there too (the brief never reaches it: the cause of I17 is unclear).

Every brief is built once per run date, with the 3-incident cap lifted (`MAX_INCIDENTS`): a planted
incident ranked 4th is still found, and a false alarm ranked 4th still counts. The real brief
shows `incidents[:3]`, the list is sorted by gap_vnd (I14: the Hanoi TT alert, RTD-180LS only,
ranks below the top 3).
"""

from __future__ import annotations

import csv
from datetime import date, timedelta
from functools import cache

import pytest

from app.share.settings import config
from app.share.store import RAW, ROOT, Store
from app.watch.baseline import is_tet_week
from app.watch.brief import build_brief
from tests.test_watch import KEY, answer_key

EVENTS = ROOT / "data" / "answer_key" / "expected_events.csv"

pytestmark = pytest.mark.skipif(
    not ((RAW / "sales_daily.csv").exists() and KEY.exists() and EVENTS.exists()),
    reason="data/raw or data/answer_key missing",
)


key = cache(answer_key)


@cache
def dim(name: str) -> list[dict]:
    with (RAW / f"dim_{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@cache
def events() -> list[dict]:
    with EVENTS.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def day(text: str) -> date:
    return date.fromisoformat(text)


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def run_for(row: dict) -> date:
    """The Monday after the first week that lies inside the incident; when none does (a few days
    only), after the week that holds its first day."""
    start, end = day(row["start_date"]), day(row["end_date"])
    first = start + timedelta(days=-start.weekday() % 7)
    return (first if first + timedelta(days=6) <= end else monday(start)) + timedelta(days=7)


def cells(row: dict) -> list[tuple[str, str]]:
    """The (region, channel) pairs of the key row; `*` is every one the dimension has."""
    regions, channels = row["regions"].split("|"), row["channels"].split("|")
    return [
        (r["region"], r["channel"])
        for r in dim("region_channel")
        if ("*" in regions or r["region"] in regions)
        and ("*" in channels or r["channel"] in channels)
    ]


def has_sku(row: dict, skus) -> bool:
    """Whether one of `skus` is a product of the key row: `*`, `segment:RTD` or a list."""
    want = row["skus"]
    segment = {p["sku"]: p["segment"] for p in dim("product")}
    return any(
        want == "*"
        or (segment[s] == want[8:] if want.startswith("segment:") else s in want.split("|"))
        for s in skus
    )


def shown_as(row: dict) -> set[tuple[str, int]]:
    """(metric, direction) pairs the brief may show the incident as: the sales move of the key,
    and for a price incident the price move too."""
    move = {"down": -1, "up": 1}[row["direction"]]
    return {("value", move)} | ({("price", -move)} if row["true_driver"] == "price" else set())


def found(incidents, row: dict, region: str, channel: str):
    return [
        i
        for i in incidents
        if (i.region, i.channel) == (region, channel)
        and (i.metric, i.direction) in shown_as(row)
        and has_sku(row, i.skus)
    ]


def planted(inc, week: date) -> bool:
    """Whether a row of the key covers the incident's region, channel, one of its SKUs and week."""
    return any(
        week <= day(r["end_date"]) and day(r["start_date"]) <= week + timedelta(days=6)
        and (inc.region, inc.channel) in cells(r)
        and has_sku(r, inc.skus)
        for r in key().values()
    )  # fmt: skip


@pytest.fixture(scope="module")
def store():
    return Store()


@pytest.fixture(scope="module")
def cfg():
    return config()["watch"]


@pytest.fixture(scope="module")
def brief_on(store, cfg, tmp_path_factory):
    """brief_on(run_date): the brief of that Monday, built once, every incident kept."""
    briefs = {}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("app.watch.brief.MAX_INCIDENTS", 10**6)

        def get(run: date):
            if run not in briefs:  # one log folder each: the log counts its lines to make an id
                log = tmp_path_factory.mktemp("log")
                briefs[run] = build_brief(store, run, cfg, log, lang="vi")
            return briefs[run]

        yield get


# --- the planted incidents are found: every region and channel of the key, open since its week ---

DETECTED = [
    "I01", "I02", "I03", "I06", "I07", "I08",
    pytest.param(
        "I09",
        marks=pytest.mark.xfail(
            strict=True,
            reason="I09: no Mekong TT incident at 20/04, 27/04 or 04/05/2026 (value -7%, price "
            "+8%, both under min_pct 0.10 of config/demo.toml:36) vs the key's incident that F3 "
            "must catch (docs/project-description/dac-ta-san-pham.md:59)",
        ),
    ),
    "I10", "I11", "I14",
]  # fmt: skip


@pytest.mark.parametrize("code", DETECTED)
def test_planted_incident_is_found_in_every_cell_of_its_scope(brief_on, code):
    row = key()[code]
    week = run_for(row) - timedelta(days=7)
    brief = brief_on(run_for(row))
    assert brief.week_start == week
    for region, channel in cells(row):
        hits = found(brief.incidents, row, region, channel)
        assert any(i.start_week == week for i in hits), (code, region, channel, week, hits)


# --- the open incidents of 16/11/2026: what the brief says about them ---


def test_I16_the_hanoi_mt_bag_drop_is_outlets_and_names_no_distributor(brief_on, cfg):
    row = key()["I16"]
    (inc,) = found(brief_on(cfg["run_date"]).incidents, row, "Hanoi", "MT")
    assert inc.start_week == monday(day(row["start_date"]))
    assert inc.cause.main == "outlets" and inc.cause.clear
    assert inc.cause.recipient == "RSM/ASM vùng"
    assert "tại đầu mối kênh" in inc.text and "NPP" not in inc.text  # MT has no distributor


def test_I17_the_three_carton_skus_are_one_southeast_tt_incident(brief_on, cfg):
    # I17's cause is unclear in the brief, so no NPP is named: test_watch.py:78 tests the NPP.
    row = key()["I17"]
    (inc,) = found(brief_on(cfg["run_date"]).incidents, row, "Southeast", "TT")
    assert inc.skus == tuple(sorted(row["skus"].split("|")))
    assert inc.start_week == monday(day(row["start_date"]))


def test_I18_the_unplanned_discount_is_a_price_incident_when_every_alert_is_kept(brief_on, cfg):
    row = key()["I18"]
    prices = [i for i in brief_on(cfg["run_date"]).incidents if i.metric == "price"]
    assert found(prices, row, "HCMC", "MT")


@pytest.mark.xfail(
    strict=True,
    reason="I18: the brief shows HCMC MT as sales up (gap 1540 M) with the cause not clear "
    "(cause.main None); the price incident (gap 1387 M) ranks 4th behind Hanoi MT (1465 M) and "
    "is cut by the top 3, vs the key's driver 'price' (data/answer_key/incidents.csv:18, "
    "docs/project-description/dac-ta-san-pham.md:64, scripts/dac-ta-ban-tin-sang.md:114)",
)
def test_I18_the_brief_names_price_as_the_driver_of_the_hcmc_mt_move(brief_on, cfg):
    shown = brief_on(cfg["run_date"]).incidents[:3]  # what the real brief prints
    hcmc_mt = [i for i in shown if (i.region, i.channel) == ("HCMC", "MT")]
    assert any(i.metric == "price" or (i.cause and i.cause.main == "price") for i in hcmc_mt)


# --- data faults are reported as data, not read as a business move ---

# the move a fault would be mistaken for: missing days look like a drop, units in cases like a
# price jump (units / 24, value unchanged)
FALSE_READING = {"Q1": ("value", -1), "Q3": ("price", 1), "Q5": ("value", -1)}


@pytest.mark.parametrize("code", FALSE_READING)
def test_data_fault_excludes_its_distributor_and_is_no_incident(brief_on, store, code):
    row = key()[code]
    window = {day(row["start_date"]) + timedelta(days=i) for i in range(
        (day(row["end_date"]) - day(row["start_date"])).days + 1)}  # fmt: skip
    assert any(
        e.source == "sales_daily"
        and e.series.get("npp_id") == row["npp_id"]
        and window & set(e.days)
        for e in store.quality_gate().excluded
    )
    metric, direction = FALSE_READING[code]
    for region, channel in cells(row):
        mistaken = [
            i
            for i in brief_on(run_for(row)).incidents
            if (i.region, i.channel, i.metric, i.direction) == (region, channel, metric, direction)
        ]
        assert not mistaken, mistaken


def test_Q2_the_unknown_code_is_named_not_silent(brief_on, store):
    row = key()["Q2"]
    code = row["planted_effect"].removeprefix("sku_to=")  # the code the distributor sent
    assert any(
        e.rule == "unknown_code" and e.series.get("sku") == code
        and e.series.get("npp_id") == row["npp_id"]
        for e in store.quality_gate().excluded
    )  # fmt: skip
    assert any(
        code in line for line in brief_on(day(row["end_date"]) + timedelta(days=1)).data_lines
    )


def test_Q2_the_unknown_code_makes_mekong_tt_not_assessable_those_weeks(brief_on):
    row = key()["Q2"]
    code = row["planted_effect"].removeprefix("sku_to=")
    brief = brief_on(day(row["end_date"]) + timedelta(days=1))
    assert any("Mekong TT" in line and "chưa đánh giá được" in line for line in brief.data_lines)
    assert any(code in line for line in brief.data_lines)  # and the code itself is named


def test_Q2_the_unknown_code_does_not_make_a_false_rtd_180_drop_in_mekong_tt(brief_on):
    row = key()["Q2"]
    first = monday(day(row["start_date"]))
    for run in (first + timedelta(weeks=k) for k in (1, 2, 3)):  # the 3 weeks of the code
        drops = [
            i
            for i in brief_on(run).incidents
            if (i.region, i.channel, i.direction) == ("Mekong", "TT", -1) and "RTD-180" in i.skus
        ]
        assert not drops, (run, drops)


# --- eCommerce double days (10/10, 11/11) are recorded promotions, not alerts ---

DOUBLE_DAYS = sorted(
    day(e["start_date"])
    for e in events()
    if e["event"] == "ecom_double_day"
    and e["start_date"][5:] in ("10-10", "11-11")
    and e["start_date"] >= "2025"  # 2024 has no year back: no baseline can agree
) if EVENTS.exists() else []  # fmt: skip


@pytest.mark.parametrize("double_day", DOUBLE_DAYS, ids=str)
def test_double_day_rise_is_not_an_incident(brief_on, double_day):
    brief = brief_on(monday(double_day) + timedelta(days=7))
    moves = [
        i
        for i in brief.incidents
        if i.channel == "eCommerce" and (i.metric, i.direction) in {("value", 1), ("price", -1)}
        and not planted(i, brief.week_start)
    ]  # fmt: skip
    assert not moves, moves
    assert any("eCommerce" in line for line in brief.expected)  # recorded, not just absent


# --- Tet: no alert in a Tet week, none on the weeks before and after it ---


def tet_run(store, year: int, offset: int) -> date:
    """The run date of the week `offset` weeks before the first Tet week (negative), after the last
    one (positive), or of the first Tet week (0)."""
    tets = store.tet_dates()
    start = monday(next(d for d in tets if d.year == year))
    weeks = [
        start + timedelta(weeks=k)
        for k in range(-1, 3)
        if is_tet_week(start + timedelta(weeks=k), tets)
    ]
    week = (
        weeks[0] + timedelta(weeks=offset) if offset <= 0 else weeks[-1] + timedelta(weeks=offset)
    )
    return week + timedelta(days=7)


TET_OFFSETS = {-1: "build-up", 0: "tet", 1: "recovery1", 2: "recovery2"}
# The false alarms seen (strict xfail): how many unplanted incidents in the week, and the largest
# by gap_vnd. Source: no flag in Tet season, docs/project-description/dac-ta-san-pham.md:59 and the
# seasonal baseline of scripts/dac-ta-ban-tin-sang.md:91; the threshold is a placeholder
# (config/demo.toml:35-38).
TET_ALARMS = {
    (2025, -1): "week 20/01/2025: 39 incidents, no.1 Hanoi MT value +21.7% (2802 M, yoy+l4w)",
    (2025, 2): "week 17/02/2025: 3 incidents, no.1 HCMC MT PWD-TIN400 value -12.8% (584 M)",
    (2026, -1): "week 09/02/2026: 35 incidents, no.1 Mekong TT value +18.4% (3663 M, l4w+seasonal)",
    (2026, 1): "week 02/03/2026: 13 incidents, no.1 Central TT PWD value +14.5% (961 M)",
    (2026, 2): "week 09/03/2026: 3 incidents, no.1 HCMC MT PWD-TIN400, RTD-180 +17.5% (1578 M)",
}  # fmt: skip


def _alarm(seen: dict, key):
    return [pytest.mark.xfail(strict=True, reason=seen[key])] if key in seen else []


@pytest.mark.parametrize(
    ("year", "offset"),
    [
        pytest.param(y, o, id=f"{y}-{name}", marks=_alarm(TET_ALARMS, (y, o)))
        for y in (2025, 2026)
        for o, name in TET_OFFSETS.items()
    ],
)
def test_no_false_alarm_around_tet(brief_on, store, year, offset):
    brief = brief_on(tet_run(store, year, offset))
    assert [i for i in brief.incidents if not planted(i, brief.week_start)] == []


# --- quiet weeks: the false-alarm rate on weeks with nothing planted ---

KEPT_APART = timedelta(days=14)  # from a planted incident, and from a Tet or big seasonal event
SEASONS = ("tet", "back_to_school", "ecom_double_day")
# Rule fixed before the run, dates not swapped after it: every Monday from 2025-04-07 (a year of
# history) to 2026-11-02 that is 14 days clear of every key row and Tet / school / double-day
# event, then 6 spread evenly. Seen (strict xfail): incidents in the week and the largest by
# gap_vnd; all of them had 2 of the 3 baselines agree, as the gate asks (dac-ta-ban-tin-sang.md:93),
# so the noise is the placeholder threshold (config/demo.toml:35-38), not the gate.
QUIET_ALARMS = {
    date(2025, 4, 7): "7 incidents, no.1 North TT RTD-110 value +15.7% (543 M)",
    date(2025, 4, 14): "9 incidents, no.1 Mekong MT PWD-TIN400 value -11.7% (207 M)",
    date(2025, 6, 9): "7 incidents, no.1 Southeast TT PWD-BAG285 value +16.9% (224 M)",
    date(2025, 6, 16): "14 incidents, no.1 North TT RTD-180LS value -14.9% (360 M)",
    date(2025, 7, 28): "9 incidents, no.1 Hanoi MT RTD-180LS value +16.1% (244 M)",
    date(2025, 12, 29): "8 incidents, no.1 Hanoi MT PWD-BAG285 value +15.5% (453 M)",
}


def quiet_cases(count: int = 6) -> list:
    if not (KEY.exists() and EVENTS.exists()):
        return []
    busy = [(day(r["start_date"]), day(r["end_date"])) for r in key().values()]
    busy += [
        (day(e["start_date"]), day(e["end_date"] or e["start_date"]))
        for e in events()
        if e["event"] in SEASONS
    ]
    weeks = [
        m
        for m in (date(2025, 4, 7) + timedelta(weeks=k) for k in range(80))
        if m <= date(2026, 11, 2)
        and not any(
            s - KEPT_APART <= m + timedelta(days=6) and m <= e + KEPT_APART for s, e in busy
        )
    ]
    return [
        pytest.param(w, id=str(w), marks=_alarm(QUIET_ALARMS, w))
        for w in weeks[:: len(weeks) // count][:count]
    ]


@pytest.mark.parametrize("week", quiet_cases())
def test_quiet_week_has_no_incident(brief_on, week):
    brief = brief_on(week + timedelta(days=7))
    assert brief.week_start == week
    assert brief.incidents == ()
