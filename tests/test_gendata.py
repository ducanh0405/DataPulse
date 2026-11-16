"""Checks on the synthetic data generator. Output goes to a temp folder, never to data/."""

import csv
from collections import defaultdict
from datetime import date, timedelta

import pytest

from scripts import gendata

TT_REGION_UNIVERSE = {"Central": 32000}


def run(root):
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(gendata, "OUT", root / "raw")
        mp.setattr(gendata, "KEY", root / "answer_key")
        gendata.main()
    return root


def read(root, folder, name):
    with open(root / folder / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    return run(tmp_path_factory.mktemp("gen1"))


@pytest.fixture(scope="module")
def incidents(out):
    return {r["incident_id"]: r for r in read(out, "answer_key", "incidents.csv")}


@pytest.fixture(scope="module")
def sales(out):
    return read(out, "raw", "sales_daily.csv")


@pytest.fixture(scope="module")
def sellin(out):
    return read(out, "raw", "sellin_daily.csv")


def test_answer_key_codes_and_open_flags(incidents):
    expected = {f"I{n:02d}" for n in range(1, 19)} - {"I13"} | {"S01", "Q1", "Q2", "Q3", "Q4", "Q5"}
    assert set(incidents) == expected
    open_ids = {k for k, r in incidents.items() if r["open_at_data_end"] == "1"}
    assert open_ids == {"I16", "I17", "I18", "Q1"}


def test_npp_id_blank_outside_tt(sales):
    for r in sales:
        assert (r["npp_id"] != "") == (r["channel"] == "TT")
    assert len({r["npp_id"] for r in sales if r["npp_id"]}) == 12


def test_q1_missing_load_removes_last_two_days(sales, sellin):
    gone = {"2026-11-14", "2026-11-15"}
    for table in (sales, sellin):
        assert not [r for r in table if r["npp_id"] == "NPP-HCMC-01" and r["date"] in gone]
        assert {r["date"] for r in table if r["npp_id"] == "NPP-HCMC-02"} >= gone


def test_promotions_funded_by(out):
    promos = read(out, "raw", "promotions.csv")
    assert {r["funded_by"] for r in promos} <= {"nestle", "chain_joint"}
    assert {r["channel"] for r in promos if r["funded_by"] == "chain_joint"} == {"MT"}
    assert any(r["funded_by"] == "nestle" and r["channel"] == "MT" for r in promos)


def test_promo_ids_reach_both_npps_of_a_region(sales):
    seen = defaultdict(int)
    for r in sales:
        if r["channel"] == "TT" and r["promo_id"]:
            seen[r["npp_id"]] += 1
    assert all(seen[f"NPP-{reg}-0{n}"] for reg in ("HCMC", "Hanoi") for n in (1, 2))


def test_sell_in_load_effects_reach_the_npp_series(incidents):
    for iid in ("I05", "I15"):
        assert incidents[iid]["direction"] == "up"
        assert int(incidents[iid]["value_effect_vnd"]) > 0


def test_stockout_blocks_only_its_npp(sellin):
    def stock(npp, d):
        return next(
            int(r["distributor_stock_units"])
            for r in sellin
            if r["npp_id"] == npp and r["sku"] == "RTD-180" and r["date"] == d
        )

    assert stock("NPP-Southeast-01", "2026-11-05") < stock("NPP-Southeast-02", "2026-11-05") / 5


def test_quality_windows_are_disjoint_and_closed(incidents):
    wins = sorted(
        (incidents[q]["start_date"], incidents[q]["end_date"]) for q in ("Q2", "Q3", "Q4", "Q5")
    )
    assert all(a[1] < b[0] for a, b in zip(wins, wins[1:], strict=False))
    assert wins[-1][1] < incidents["I16"]["start_date"]
    w = incidents["Q5"]
    s, e = date.fromisoformat(w["start_date"]), date.fromisoformat(w["end_date"])
    assert (s.weekday(), e.weekday(), (e - s).days + 1) == (0, 6, 28)


def window(inc, rows, npp=None):
    return [
        r
        for r in rows
        if inc["start_date"] <= r["date"] <= inc["end_date"] and (npp is None or r["npp_id"] == npp)
    ]


def test_q2_unknown_sku(incidents, sales):
    q = incidents["Q2"]
    hits = [r for r in sales if r["sku"] == "MILO180-X"]
    assert hits and {r["npp_id"] for r in hits} == {q["npp_id"]}
    assert {r["date"] for r in hits} <= {r["date"] for r in window(q, sales)}
    assert not [r for r in window(q, sales, q["npp_id"]) if r["sku"] == "RTD-180"]


def test_q3_unit_mismatch(incidents, sales):
    q = incidents["Q3"]

    def per_buyer(rows):
        rows = [r for r in rows if r["sku"] == "RTD-180"]
        return sum(int(r["units"]) for r in rows) / sum(int(r["buying_outlets"]) for r in rows)

    mine = [r for r in sales if r["npp_id"] == q["npp_id"]]
    inside = window(q, mine)
    assert inside
    # cases instead of units: about 24 times fewer per buying outlet
    assert per_buyer(inside) < per_buyer([r for r in mine if r["date"] < q["start_date"]]) / 10


def test_q4_territory_overlap(incidents, sales):
    q = incidents["Q4"]
    tt = [r for r in window(q, sales) if r["channel"] == "TT" and r["region"] == q["regions"]]
    by = defaultdict(int)
    for r in tt:
        by[(r["date"], r["sku"])] += int(r["active_outlets_28d"])
        assert int(r["buying_outlets"]) <= int(r["active_outlets_28d"])
    assert by and all(v > TT_REGION_UNIVERSE[q["regions"]] for v in by.values())


def test_q5_weekly_feed_keeps_only_sundays(incidents, sales):
    q = incidents["Q5"]
    rows = window(q, sales, q["npp_id"])
    assert rows
    assert {date.fromisoformat(r["date"]).weekday() for r in rows} == {6}
    assert len({r["date"] for r in rows}) == 4


def test_no_tt_promo_overlaps_a_sell_in_load(out, incidents):
    promos = [r for r in read(out, "raw", "promotions.csv") if r["channel"] == "TT"]
    for iid in ("I05", "I15"):
        inc = incidents[iid]
        lo = date.fromisoformat(inc["start_date"]) - timedelta(days=7)
        hi = date.fromisoformat(inc["end_date"]) + timedelta(days=7)
        for p in promos:
            near = (
                lo <= date.fromisoformat(p["end_date"])
                and date.fromisoformat(p["start_date"]) <= hi
            )
            same_sku = set(p["skus"].split("|")) & set(inc["skus"].split("|"))
            same_region = set(p["regions"].split("|")) & set(inc["regions"].split("|"))
            assert not (near and same_sku and same_region), (iid, p["promo_id"])


def test_i12_is_seven_identical_duplicate_row_pairs(sales):
    groups = defaultdict(list)
    for r in sales:
        groups[(r["date"], r["region"], r["channel"], r["sku"], r["npp_id"])].append(r)
    dups = {k: v for k, v in groups.items() if len(v) > 1}
    assert len(dups) == 7
    for k, v in dups.items():
        assert len(v) == 2 and v[0] == v[1], k
        assert k[:3] == ("2026-07-14", "Southeast", "eCommerce"), k


def test_s01_both_segments_fall_three_reads_by_at_least_0_6(out):
    rows = read(out, "raw", "penetration_monthly.csv")
    for seg in ("RTD", "Total Milo"):
        pct = {
            r["period_end"][:7]: float(r["penetration_pct"])
            for r in rows
            if r["area"] == "Urban 4 cities" and r["segment"] == seg
        }
        for prev, cur in (("2026-06", "2026-07"), ("2026-07", "2026-08"), ("2026-08", "2026-09")):
            assert round(pct[prev] - pct[cur], 1) >= 0.6, (seg, prev, cur)


def test_second_run_is_byte_identical(out, tmp_path):
    second = run(tmp_path)
    files = sorted(p.relative_to(out) for p in out.rglob("*.csv"))
    assert files
    for rel in files:
        assert (out / rel).read_bytes() == (second / rel).read_bytes(), rel
