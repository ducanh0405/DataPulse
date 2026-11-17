"""Data quality check (B1): finds four kinds of problem; never changes data or stops the run."""

from __future__ import annotations

import csv
from datetime import date, timedelta

import pytest

from app.share import wording
from app.share.store import RAW, ROOT, Store

INCIDENTS_CSV = ROOT / "data" / "answer_key" / "incidents.csv"

# ---- a tiny clean fixture, in the shape Store loads ----

DAYS = [date(2026, 1, 1) + timedelta(days=i) for i in range(4)]
SKUS = ["RTD-180", "PWD-TIN400"]
NPPS = ["NPP-HCMC-01", "NPP-HCMC-02"]

SELLERS = [("TT", NPPS[0], 400), ("TT", NPPS[1], 400), ("MT", "", 50)]  # channel, npp, outlets

TABLE_ROWS = {
    "dim_product": [{"sku": s, "units_per_case": 24} for s in SKUS],
    "dim_region_channel": [
        {"region": "HCMC", "channel": "TT", "universe_outlets": 1000},
        {"region": "HCMC", "channel": "MT", "universe_outlets": 100},
    ],
    "dim_distributor": [{"npp_id": n, "region": "HCMC", "universe_outlets": 500} for n in NPPS],
    "dim_date": [{"date": d.isoformat(), "weekday": d.strftime("%a")} for d in DAYS],
    "promotions": [{"promo_id": "P001", "start_date": "2026-01-01", "skus": "RTD-180"}],
    "price_changes": [{"effective_date": "2026-01-01", "scope": "RTD", "change_pct": 4.0}],
    "share_monthly": [
        {
            "period": "2026-01",
            "region": "HCMC",
            "channel": "TT",
            "segment": "RTD",
            "category_basis": "narrow",
            "brand": "Milo",
            "value_share_pct": 60.0,
            "volume_share_pct": 58.0,
            "category_value_vnd": 1000,
        }
    ],  # fmt: skip
    "penetration_monthly": [
        {"period": "Q1", "area": "Urban", "segment": "RTD", "penetration_pct": 30.0}
    ],
}


def _sales_rows():
    rows = []
    for d in DAYS:
        for sku in SKUS:
            for channel, npp, active in SELLERS:
                rows.append(
                    {"date": d.isoformat(), "region": "HCMC", "channel": channel, "sku": sku,
                     "active_outlets_28d": active, "buying_outlets": 10, "units": 100,
                     "net_value_vnd": 1_000_000, "list_price_vnd": 10_000, "npp_id": npp}
                )  # fmt: skip
    return rows


def _sellin_rows():
    return [
        {"date": d.isoformat(), "region": "HCMC", "sku": sku, "sell_in_units": 50,
         "sell_in_value_vnd": 500_000, "distributor_stock_units": 1000, "days_of_cover": 5.0,
         "npp_id": npp}
        for d in DAYS for sku in SKUS for npp in NPPS
    ]  # fmt: skip


def _write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def make_store(tmp_path, edit=None) -> Store:
    tables = {**TABLE_ROWS, "sales_daily": _sales_rows(), "sellin_daily": _sellin_rows()}
    if edit:
        edit(tables)
    for name, rows in tables.items():
        _write(tmp_path / f"{name}.csv", rows)
    return Store(raw_dir=tmp_path)


@pytest.fixture(autouse=True)
def english():
    """The gate's sentences follow the language being written; these tests read English."""
    with wording.use("en"):
        yield


def fired(findings) -> set[tuple[str, str]]:
    return {(f.source, f.rule) for f in findings}


# ---- clean data, and one test per rule ----


def test_clean_fixture_has_no_findings(tmp_path):
    assert make_store(tmp_path).check_quality() == []


def test_missing_day_is_reported_against_its_distributor(tmp_path):
    def edit(t):
        t["sales_daily"] = [
            r
            for r in t["sales_daily"]
            if not (r["date"] == "2026-01-02" and r["npp_id"] == NPPS[0])
        ]

    findings = make_store(tmp_path, edit).check_quality()
    assert fired(findings) == {("sales_daily", "missing_days")}
    (f,) = findings
    assert NPPS[0] in f.detail and f.rows == 1
    assert f.examples == [(date(2026, 1, 2), "HCMC", "TT", NPPS[0])]


def test_missing_last_day_of_one_distributor_is_reported(tmp_path):
    def edit(t):
        t["sellin_daily"] = [
            r
            for r in t["sellin_daily"]
            if not (r["date"] == "2026-01-04" and r["npp_id"] == NPPS[1])
        ]

    findings = make_store(tmp_path, edit).check_quality()
    assert fired(findings) == {("sellin_daily", "missing_days")}
    assert NPPS[1] in findings[0].detail


def test_day_loaded_twice_is_reported(tmp_path):
    def edit(t):
        t["sales_daily"] += [r for r in t["sales_daily"] if r["date"] == "2026-01-02"]

    findings = make_store(tmp_path, edit).check_quality()
    assert fired(findings) == {("sales_daily", "loaded_twice")}
    assert findings[0].rows == len(SKUS) * 3  # two TT distributors and MT, per sku


@pytest.mark.parametrize(
    "table, column, value",
    [
        ("sales_daily", "units", -5),
        ("sales_daily", "net_value_vnd", -1),
        ("sales_daily", "buying_outlets", 999),  # more buying than active outlets
        ("sales_daily", "sku", None),  # null in a key field
        ("sellin_daily", "sell_in_units", -1),
    ],
)
def test_impossible_value_is_reported(tmp_path, table, column, value):
    def edit(t):
        t[table][0][column] = value

    findings = make_store(tmp_path, edit).check_quality()
    assert fired(findings) == {(table, "impossible_value")}


def test_region_outlets_above_universe_is_reported(tmp_path):
    def edit(t):
        for r in t["sales_daily"]:
            if r["date"] == "2026-01-03" and r["npp_id"] == NPPS[1]:
                r["active_outlets_28d"] = 700  # 400 + 700 > 1000

    findings = make_store(tmp_path, edit).check_quality()
    assert fired(findings) == {("sales_daily", "impossible_value")}


def test_unknown_sku_is_reported(tmp_path):
    def edit(t):
        t["sales_daily"][0]["sku"] = "MILO180-X"

    findings = make_store(tmp_path, edit).check_quality()
    assert fired(findings) == {("sales_daily", "unknown_code")}
    assert findings[0].detail == "sku" and findings[0].rows == 1


def test_unknown_region_and_distributor_are_reported(tmp_path):
    def edit(t):
        t["sellin_daily"][0]["region"] = "Atlantis"
        t["sellin_daily"][1]["npp_id"] = "NPP-X-99"

    findings = make_store(tmp_path, edit).check_quality()
    details = {f.detail for f in findings if f.rule == "unknown_code"}
    assert details == {"region", "npp_id"}


def test_check_quality_does_not_change_the_loaded_data(tmp_path):
    def edit(t):
        t["sales_daily"][0]["units"] = -5
        t["sales_daily"] += t["sales_daily"][:3]

    store = make_store(tmp_path, edit)
    before = store.con.execute("SELECT COUNT(*), SUM(units) FROM sales_daily").fetchone()
    assert store.check_quality()
    assert store.con.execute("SELECT COUNT(*), SUM(units) FROM sales_daily").fetchone() == before


def test_at_most_five_examples(tmp_path):
    def edit(t):
        for r in t["sales_daily"]:
            r["units"] = -1

    (f,) = make_store(tmp_path, edit).check_quality()
    assert f.rows == len(_sales_rows()) and len(f.examples) == 5


# ---- the planted incidents in the real (gitignored) data/raw ----


def _incidents() -> list[dict]:
    if not INCIDENTS_CSV.exists():
        return []
    with open(INCIDENTS_CSV, encoding="utf-8", newline="") as f:
        rows = csv.DictReader(f, skipinitialspace=True)
        return [{k.strip(): (v or "").strip() for k, v in r.items()} for r in rows]


# Incident types that row data alone cannot show, and why.
CANNOT_SEE = {
    "late_load": "I04 late load: the late day arrives as a row of zeros, and zero units also "
    "happens legitimately (Tet, OOH); only a comparison with the next day's double would show it",
}
CHECKED = {
    "duplicate_load", "missing_load", "unknown_sku", "territory_overlap", "weekly_feed",
    "unit_mismatch",
}  # fmt: skip
PLANTED = [i for i in _incidents() if i["type"] in CHECKED | set(CANNOT_SEE)]


@pytest.fixture(scope="module")
def raw_findings():
    if not (RAW / "sales_daily.csv").exists():
        pytest.skip("data/raw is absent (gitignored); run scripts/gendata.py")
    store = Store()
    return store, store.check_quality()


def _days(inc) -> list[date]:
    start, end = date.fromisoformat(inc["start_date"]), date.fromisoformat(inc["end_date"])
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def _find(findings, source, rule, detail_part=""):
    return [f for f in findings if (f.source, f.rule) == (source, rule) and detail_part in f.detail]


@pytest.mark.parametrize("inc", PLANTED, ids=lambda i: f"{i['incident_id']}-{i['type']}")
def test_planted_incident_is_found(inc, raw_findings):
    if inc["type"] in CANNOT_SEE:
        pytest.skip(CANNOT_SEE[inc["type"]])
    store, findings = raw_findings
    days, npp = _days(inc), inc["npp_id"]
    start, end = days[0], days[-1]

    if inc["type"] == "duplicate_load":
        (f,) = _find(findings, "sales_daily", "loaded_twice")
        stored = store.aggregate(
            "sales_daily", ["units"], start, end,
            filters={"region": [inc["regions"]], "channel": [inc["channels"]]}, clean=False,
        )[0]["rows"]  # fmt: skip
        assert f.rows == stored // 2  # every key of that day appears exactly twice
        assert all(
            ex[0] in days and ex[1:3] == (inc["regions"], inc["channels"]) for ex in f.examples
        )

    elif inc["type"] in ("missing_load", "weekly_feed"):
        for source in inc["table"].split("|"):
            (f,) = _find(findings, source, "missing_days", npp)
            rows = store.aggregate(source, [], start, end, {"npp_id": [npp]}, ["date"], clean=False)
            present = len(rows)
            assert present < len(days)
            assert f.rows == len(days) - present
            assert f.examples and all(ex[0] in days for ex in f.examples)

    elif inc["type"] == "unknown_sku":
        (f,) = _find(findings, "sales_daily", "unknown_code", "sku")
        assert f.rows == len(days)  # one row a day, for one distributor and one product
        assert all(ex[0] in days and ex[-1] == npp for ex in f.examples)

    elif inc["type"] == "unit_mismatch":  # cartons for units: only that distributor, every day
        (f,) = _find(findings, "sales_daily", "unit_mismatch")
        assert {s["npp_id"] for s in f.scopes} == {npp}
        assert {s["date"] for s in f.scopes} == set(days)

    elif inc["type"] == "territory_overlap":
        hits = _find(findings, "sales_daily", "impossible_value", "universe")
        assert len(hits) == 1
        assert hits[0].rows > 0
        assert all(
            ex[0] in days and ex[1:3] == (inc["regions"], inc["channels"])
            for ex in hits[0].examples
        )


# ---- the gate: what is left out of the run, and the one sentence for each ----


def excluded_for(report, rule, source="sales_daily"):
    return [e for e in report.excluded if (e.source, e.rule) == (source, rule)]


def test_gate_on_clean_fixture_is_ok(tmp_path):
    report = make_store(tmp_path).quality_gate()
    assert report.ok is True
    assert report.findings == [] and report.excluded == [] and report.lines == []


def test_gate_excludes_only_the_distributor_series_with_a_missing_day(tmp_path):
    def edit(t):
        t["sales_daily"] = [
            r for r in t["sales_daily"]
            if not (r["date"] == "2026-01-02" and r["npp_id"] == NPPS[0])
        ]  # fmt: skip

    report = make_store(tmp_path, edit).quality_gate()
    assert report.ok is False and len(report.findings) == 1
    (e,) = report.excluded
    assert (e.source, e.rule, e.days) == ("sales_daily", "missing_days", [date(2026, 1, 2)])
    assert e.series == {"region": "HCMC", "channel": "TT", "npp_id": NPPS[0]}
    (line,) = report.lines
    assert NPPS[0] in line and "2 Jan 2026" in line


def test_gate_line_for_a_missing_distributor_says_data_is_missing_not_a_fall(tmp_path):
    def edit(t):  # Q1 style: a distributor's last two days never arrived, in both daily files
        for table in ("sales_daily", "sellin_daily"):
            t[table] = [
                r for r in t[table]
                if not (r["date"] >= "2026-01-03" and r["npp_id"] == NPPS[0])
            ]  # fmt: skip

    report = make_store(tmp_path, edit).quality_gate()
    assert {e.source for e in report.excluded} == {"sales_daily", "sellin_daily"}
    assert len(report.lines) == 2
    for line in report.lines:
        assert NPPS[0] in line and "data is missing" in line
        assert "3–4 Jan 2026" in line
        assert not {"fell", "fall", "drop", "decline"} & set(line.lower().replace(",", " ").split())


def test_gate_excludes_the_day_loaded_twice_for_its_region_and_channel(tmp_path):
    def edit(t):
        t["sales_daily"] += [r for r in t["sales_daily"] if r["date"] == "2026-01-02"]

    report = make_store(tmp_path, edit).quality_gate()
    got = excluded_for(report, "loaded_twice")
    assert {e.series["channel"] for e in got} == {"TT", "MT"}
    assert all(e.series["region"] == "HCMC" and e.days == [date(2026, 1, 2)] for e in got)
    assert len(report.lines) == len(report.excluded) and "loaded twice" in report.lines[0]


def test_gate_excludes_only_the_bad_day_of_a_series_with_an_impossible_value(tmp_path):
    def edit(t):
        t["sales_daily"][0]["units"] = -5  # first row: day 1, TT, NPPS[0]

    report = make_store(tmp_path, edit).quality_gate()
    (e,) = excluded_for(report, "impossible_value")
    assert e.series == {"region": "HCMC", "channel": "TT", "npp_id": NPPS[0]}
    assert e.days == [DAYS[0]]
    assert "impossible" in report.lines[0] and "1 Jan 2026" in report.lines[0]


def test_gate_excludes_the_region_channel_when_outlets_exceed_the_universe(tmp_path):
    def edit(t):
        for r in t["sales_daily"]:
            if r["date"] == "2026-01-03" and r["npp_id"] == NPPS[1]:
                r["active_outlets_28d"] = 700

    report = make_store(tmp_path, edit).quality_gate()
    (e,) = excluded_for(report, "impossible_value")
    assert e.series == {"region": "HCMC", "channel": "TT"} and e.days == [date(2026, 1, 3)]


def test_gate_excludes_the_distributor_days_with_an_unknown_sku(tmp_path):
    def edit(t):
        t["sales_daily"][0]["sku"] = "MILO180-X"

    report = make_store(tmp_path, edit).quality_gate()
    (e,) = excluded_for(report, "unknown_code")
    # the code is part of the source: only its rows are read around, not the distributor
    assert e.series == {"region": "HCMC", "channel": "TT", "npp_id": NPPS[0], "sku": "MILO180-X"}
    assert e.days == [DAYS[0]]
    assert "product code MILO180-X" in report.lines[0]


def test_gate_does_not_change_the_loaded_data(tmp_path):
    def edit(t):
        t["sales_daily"][0]["units"] = -5
        t["sales_daily"] += t["sales_daily"][:3]

    store = make_store(tmp_path, edit)
    query = "SELECT COUNT(*), SUM(units) FROM sales_daily"
    before = store.con.execute(query).fetchone()
    assert not store.quality_gate().ok
    assert store.con.execute(query).fetchone() == before


def test_gate_lists_every_bad_day_of_a_series(tmp_path):
    def edit(t):
        for r in t["sales_daily"]:
            r["units"] = -1

    report = make_store(tmp_path, edit).quality_gate()
    assert report.excluded and all(len(e.days) == len(DAYS) for e in report.excluded)


@pytest.fixture(scope="module")
def raw_report(raw_findings):
    with wording.use("en"):  # a module fixture is built outside the autouse one
        return raw_findings[0].quality_gate()


def _planted(kind):
    return [i for i in PLANTED if i["type"] == kind]


@pytest.mark.parametrize("inc", _planted("duplicate_load"), ids=lambda i: i["incident_id"])
def test_gate_on_real_data_excludes_the_duplicated_day(inc, raw_report):
    got = excluded_for(raw_report, "loaded_twice", inc["table"])
    assert [(e.series, e.days) for e in got] == [
        ({"region": inc["regions"], "channel": inc["channels"]}, _days(inc))
    ]
    assert any("loaded twice" in line and "14 Jul 2026" in line for line in raw_report.lines)


@pytest.mark.parametrize("inc", _planted("missing_load"), ids=lambda i: i["incident_id"])
def test_gate_on_real_data_reports_the_missing_distributor(inc, raw_report):
    for source in inc["table"].split("|"):
        (e,) = [
            e for e in excluded_for(raw_report, "missing_days", source)
            if e.series["npp_id"] == inc["npp_id"]
        ]  # fmt: skip
        assert e.days == _days(inc)
    lines = [ln for ln in raw_report.lines if inc["npp_id"] in ln]
    assert len(lines) == 2 and all("data is missing" in ln for ln in lines)


@pytest.mark.parametrize("inc", _planted("unknown_sku"), ids=lambda i: i["incident_id"])
def test_gate_on_real_data_excludes_the_distributor_with_the_unknown_sku(inc, raw_report):
    (e,) = [
        e for e in excluded_for(raw_report, "unknown_code", inc["table"])
        if e.series.get("npp_id") == inc["npp_id"]
    ]  # fmt: skip
    assert e.days == _days(inc)
    assert any(inc["npp_id"] in ln and e.series["sku"] in ln for ln in raw_report.lines)


@pytest.mark.parametrize("inc", _planted("territory_overlap"), ids=lambda i: i["incident_id"])
def test_gate_on_real_data_excludes_the_overlapping_region_channel(inc, raw_report):
    (e,) = excluded_for(raw_report, "impossible_value", inc["table"])
    assert e.series == {"region": inc["regions"], "channel": inc["channels"]}
    assert e.days == _days(inc)
    assert e.columns == ("active_outlets_28d",)  # the overlap spoils outlets, not sales
    assert any("sales are kept" in line for line in raw_report.lines)


@pytest.mark.parametrize("inc", _planted("weekly_feed"), ids=lambda i: i["incident_id"])
def test_gate_on_real_data_reports_the_weekly_feed_distributor(inc, raw_report):
    (e,) = [
        e for e in excluded_for(raw_report, "missing_days", inc["table"])
        if e.series["npp_id"] == inc["npp_id"]
    ]  # fmt: skip
    assert e.days and set(e.days) <= set(_days(inc))
    assert any(inc["npp_id"] in ln and "data is missing" in ln for ln in raw_report.lines)


# ---- unit_mismatch: a distributor writes cartons for units (case Q3) ----


def _cartons(t, npp=NPPS[0], sku="RTD-180", day="2026-01-02", units=4):
    for r in t["sales_daily"]:
        if r["date"] == day and r["npp_id"] == npp and r["sku"] == sku:
            r["units"] = units  # value unchanged, so the unit price jumps 25x


def test_units_in_cartons_make_the_unit_price_jump_and_are_reported(tmp_path):
    findings = make_store(tmp_path, _cartons).check_quality()
    assert fired(findings) == {("sales_daily", "unit_mismatch")}
    assert findings[0].rows == 1


def test_units_far_too_many_are_reported_too(tmp_path):
    findings = make_store(tmp_path, lambda t: _cartons(t, units=2400)).check_quality()
    assert fired(findings) == {("sales_daily", "unit_mismatch")}


def test_a_normal_price_move_is_not_a_unit_mismatch(tmp_path):
    assert make_store(tmp_path, lambda t: _cartons(t, units=50)).check_quality() == []  # 2x


def test_gate_excludes_the_distributor_and_sku_with_the_unit_mismatch(tmp_path):
    (e,) = excluded_for(make_store(tmp_path, _cartons).quality_gate(), "unit_mismatch")
    assert e.series == {"region": "HCMC", "channel": "TT", "npp_id": NPPS[0], "sku": "RTD-180"}
    assert e.days == [date(2026, 1, 2)]


# ---- the store drops what the gate excludes, once, for every reader ----


def _units(store, **kwargs):
    return store.aggregate("sales_daily", ["units"], filters={"region": ["HCMC"]}, **kwargs)[0][
        "units"
    ]


def _lost_last_two_days(t):  # Q1 style
    t["sales_daily"] = [
        r for r in t["sales_daily"] if not (r["date"] >= "2026-01-03" and r["npp_id"] == NPPS[0])
    ]


def test_aggregate_leaves_out_a_faulty_distributor_over_the_span_that_holds_its_bad_days(tmp_path):
    store = make_store(tmp_path, _lost_last_two_days)
    first_two, bad = (date(2026, 1, 1), date(2026, 1, 2)), (date(2026, 1, 3), date(2026, 1, 4))
    assert _units(store, clean=False) == 2000  # 24 rows of 100, minus 4 that never arrived
    # the read holds the bad days: NPPS[0] is out on every day, so days compare like for like
    assert _units(store) == 1600
    # a read of days with no bad day keeps it: the problem is not in that period
    assert _units(store, start=first_two[0], end=first_two[1]) == 1200
    # read together with a period that does hold them (a comparison), it goes out of both
    assert _units(store, start=first_two[0], end=first_two[1], span=[first_two, bad]) == 800


def test_aggregate_leaves_out_only_the_bad_days_of_a_region_channel(tmp_path):
    def edit(t):
        for r in t["sales_daily"]:
            if r["date"] == "2026-01-03" and r["npp_id"] == NPPS[1]:
                r["active_outlets_28d"] = 700

    store = make_store(tmp_path, edit)
    TT = {"channel": ["TT"]}

    def read(column, clean=True, **kw):
        return store.aggregate("sales_daily", [column], filters=TT, clean=clean, **kw)[0][column]

    # an outlet count above the region's total spoils outlets only: units keep every day
    assert read("units") == read("units", clean=False)
    bad_day = read("active_outlets_28d", clean=False, start="2026-01-03", end="2026-01-03")
    assert read("active_outlets_28d") == read("active_outlets_28d", clean=False) - bad_day
    assert store.aggregate("sales_daily", ["units"], filters={"channel": ["MT"]})[0]["units"] == 800


def test_aggregate_leaves_out_one_sku_of_a_distributor_only(tmp_path):
    store = make_store(tmp_path, _cartons)
    rows = store.aggregate(
        "sales_daily", ["units"], filters={"npp_id": [NPPS[0]]}, group_by=["sku"]
    )
    assert {r["sku"]: r["units"] for r in rows} == {"PWD-TIN400": 400}


def test_clean_data_reads_the_same_with_or_without_the_gate(tmp_path):
    store = make_store(tmp_path)
    assert _units(store) == _units(store, clean=False)


def test_exclusions_name_what_a_query_lost(tmp_path):
    store = make_store(tmp_path, _lost_last_two_days)
    (e,) = store.exclusions("sales_daily", date(2026, 1, 1), date(2026, 1, 4), {"region": ["HCMC"]})
    assert e.rule == "missing_days" and e.series["npp_id"] == NPPS[0]
    assert (
        store.exclusions("sales_daily", date(2026, 1, 1), date(2026, 1, 4), {"region": ["Hanoi"]})
        == []
    )
    assert store.exclusions("sales_daily", date(2026, 2, 1), date(2026, 2, 4)) == []  # no rows read
    # no bad day in this read, so nothing is lost; unless it is read with a span that has them
    assert store.exclusions("sales_daily", date(2026, 1, 1), date(2026, 1, 2)) == []
    span = [(date(2026, 1, 1), date(2026, 1, 2)), (date(2026, 1, 4), date(2026, 1, 4))]
    assert store.exclusions("sales_daily", date(2026, 1, 1), date(2026, 1, 2), span=span) == [e]
    assert store.exclusions("sellin_daily") == []


def test_exclusion_of_a_bad_day_is_named_only_by_queries_that_read_that_day(tmp_path):
    def edit(t):
        t["sales_daily"][0]["units"] = -5  # day 1, TT, distributor 0: distributor-level

        for r in t["sales_daily"]:
            if r["date"] == "2026-01-03" and r["npp_id"] == NPPS[1]:
                r["active_outlets_28d"] = 700  # region-level, day 3

    store = make_store(tmp_path, edit)
    day = lambda d: store.exclusions("sales_daily", d, d, {"channel": ["TT"]})  # noqa: E731
    assert [e.series.get("npp_id") for e in day(date(2026, 1, 1))] == [NPPS[0]]  # its bad day
    assert [e.series.get("npp_id") for e in day(date(2026, 1, 3))] == [None]  # the region's day
    assert day(date(2026, 1, 4)) == []  # a day with neither: the distributor is fine there


def test_the_gate_is_worked_out_once_per_store(tmp_path):
    store = make_store(tmp_path, _lost_last_two_days)
    first = store.quality_gate()
    store.con.execute("DELETE FROM sales_daily")  # if the gate ran again, nothing would be found
    assert store.quality_gate().excluded == first.excluded


# ---- the sentences, in the language being written ----


def test_gate_line_in_vietnamese_and_in_english_from_the_same_store(tmp_path):
    store = make_store(tmp_path, _lost_last_two_days)
    with wording.use("vi"):
        (line,) = [ln for ln in store.quality_gate().lines if "bán ra" in ln]
    assert line == (
        f"Số liệu đã loại {NPPS[0]} (TP.HCM, Kênh truyền thống) do thiếu dữ liệu bán ra ngày "
        "03–04/01/2026."
    )
    with wording.use("en"):
        (line,) = [ln for ln in store.quality_gate().lines if "sell-out" in ln]
    assert line == (
        f"The figures leave out {NPPS[0]} (Ho Chi Minh City, Traditional trade) because its "
        "sell-out data is missing on 3–4 Jan 2026."
    )
