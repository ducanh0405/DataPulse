"""Acceptance of the morning brief on the real demo data: the open incidents of the week
09-15/11/2026 in the answer key are found. The answer key is read here only, never by the engine."""

from __future__ import annotations

import csv
from datetime import date, timedelta

import pytest

from app.share.settings import config
from app.share.store import RAW, ROOT, Store
from app.watch.brief import _npp_behind, build_brief

KEY = ROOT / "data" / "answer_key" / "incidents.csv"

pytestmark = pytest.mark.skipif(
    not ((RAW / "sales_daily.csv").exists() and KEY.exists()),
    reason="data/raw or data/answer_key missing",
)


def answer_key() -> dict[str, dict[str, str]]:
    with KEY.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, skipinitialspace=True)
        rows = [{k.strip(): v.strip() for k, v in r.items()} for r in reader]
    return {r["incident_id"]: r for r in rows}


@pytest.fixture(scope="module")
def store():
    return Store()


@pytest.fixture(scope="module")
def cfg():
    return config()["watch"]


@pytest.fixture(scope="module")
def brief(store, cfg, tmp_path_factory):
    return build_brief(store, cfg["run_date"], cfg, tmp_path_factory.mktemp("logs"))


# What counts as the incident being found: (metric, direction) pairs the brief may show it as.
SHOWN_AS = {
    "I16": {("value", -1)},
    "I17": {("value", -1)},
    "I18": {("price", -1), ("value", 1)},  # a deep discount: the price falls or the sales jump
}


@pytest.mark.parametrize("incident_id", ["I16", "I17", "I18"])
def test_open_incident_of_the_week_is_found(brief, incident_id):
    want = answer_key()[incident_id]
    first, last = date.fromisoformat(want["start_date"]), date.fromisoformat(want["end_date"])
    found = [
        i
        for i in brief.incidents
        if i.region in want["regions"].split("|")
        and i.channel == want["channels"]
        and set(i.skus) & set(want["skus"].split("|"))
        and (i.metric, i.direction) in SHOWN_AS[incident_id]
        and i.start_week <= last
        and first <= brief.week_end
    ]
    assert found, f"{incident_id} not in the brief:\n{brief.text}"


def test_missing_distributor_data_is_reported_as_data_not_as_a_drop(brief):
    assert any("NPP-HCMC-01" in line for line in brief.data_lines)


def test_no_step_in_the_brief_says_the_distributor_without_naming_it(brief):
    assert "NPP đó" not in brief.text  # the Hanoi MT incident has no distributor at all


def test_the_distributor_behind_the_southeast_outlet_drop_is_the_one_in_the_key(store):
    # I17: the weeks before the incident opened (02/11) against the week 09/11
    monday = date(2026, 11, 2)
    recent = [monday - timedelta(weeks=i) for i in range(1, 5)]
    npp = _npp_behind(
        store, "Southeast", "TT", ("RTD-180", "RTD-180LS", "RTD-110"), date(2026, 11, 9), recent,
        -1, [(date(2024, 1, 1), date(2026, 11, 15))],
    )  # fmt: skip
    assert npp == answer_key()["I17"]["npp_id"] == "NPP-Southeast-01"


def test_at_most_three_incidents(brief):
    assert len(brief.incidents) <= 3


def test_the_tet_week_of_2026_gives_no_incident(store, cfg, tmp_path):
    tet = max(d for d in store.tet_dates() if d.year == 2026)
    run = tet - timedelta(days=tet.weekday()) + timedelta(days=7)  # the Monday after its week
    assert build_brief(store, run, cfg, tmp_path).incidents == ()
