"""Confidence gate (ADR 0002) and the promotion check: an expected spike is not alerted."""

from __future__ import annotations

from datetime import date

import pytest

from app.gate import gate, load_promotions, promo_expected, promo_overlaps
from app.share.store import RAW, TABLES, Store


@pytest.mark.parametrize(
    ("directions", "lam", "expected"),
    [
        ([-1, -1, 0], 2, -1),
        ([1, 1, 1], 2, 1),
        ([1, -1, 0], 2, 0),
        ([-1, 0, 0], 2, 0),
        ([1, -1, 1], 2, 1),
        ([1, 1, 0], 3, 0),
        ([1, 1, 1], 3, 1),
        ([1], 2, 0),  # a count rule: 1 baseline of 1 does not pass
    ],
)
def test_gate_needs_lam_baselines_in_the_same_direction(directions, lam, expected):
    assert gate(directions, lam) == expected


@pytest.fixture()
def store(tmp_path):
    if not (RAW / "sales_daily.csv").exists():
        pytest.skip("data/raw is absent (gitignored); run scripts/gendata.py")
    # Every table as header only (copied from the real files), except one promotion.
    for table in TABLES:
        with open(RAW / f"{table}.csv", encoding="utf-8") as f:
            header = f.readline()
        (tmp_path / f"{table}.csv").write_text(header, encoding="utf-8")
    (tmp_path / "promotions.csv").write_text(
        "promo_id,start_date,end_date,channel,regions,skus,mechanic,depth_pct,funded_by\n"
        "P1,2026-03-10,2026-03-16,TT,Mekong|North,RTD-180,buy_x_get_y,13,nestle\n",
        encoding="utf-8",
    )
    return Store(raw_dir=tmp_path)


WEEK = (date(2026, 3, 16), date(2026, 3, 22))  # shares only the promotion's last day


@pytest.fixture()
def promos(store):
    return load_promotions(store)


def test_promo_overlapping_week_explains_a_value_rise(promos):
    assert promo_expected(promos, "value", 1, "North", "TT", "RTD-180", *WEEK)


def test_promo_overlapping_week_explains_a_price_drop(promos):
    assert promo_expected(promos, "price", -1, "North", "TT", "RTD-180", *WEEK)


def test_promo_ending_before_the_week_does_not(promos):
    next_week = (date(2026, 3, 17), date(2026, 3, 23))
    assert not promo_expected(promos, "value", 1, "North", "TT", "RTD-180", *next_week)


def test_promo_for_another_region_channel_or_sku_does_not(promos):
    assert not promo_expected(promos, "value", 1, "HCMC", "TT", "RTD-180", *WEEK)
    assert not promo_expected(promos, "value", 1, "North", "MT", "RTD-180", *WEEK)
    assert not promo_expected(promos, "value", 1, "North", "TT", "RTD-110", *WEEK)


def test_the_other_directions_are_never_expected_from_a_promotion(promos):
    assert not promo_expected(promos, "value", -1, "North", "TT", "RTD-180", *WEEK)
    assert not promo_expected(promos, "price", 1, "North", "TT", "RTD-180", *WEEK)


def test_promo_overlaps_ignores_direction(promos):
    assert promo_overlaps(promos, "Mekong", "TT", "RTD-180", *WEEK)
    assert not promo_overlaps(promos, "Mekong", "TT", "PWD-TIN400", *WEEK)
