"""Checks that app/metrics.yaml and config/refusals.yaml agree with each other and with the data."""

import csv
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
METRICS = yaml.safe_load((ROOT / "app" / "metrics.yaml").read_text(encoding="utf-8"))
REFUSALS = yaml.safe_load((ROOT / "config" / "refusals.yaml").read_text(encoding="utf-8"))

STATUSES = {"CONFIRMED", "POSTED", "ASSUMPTION"}
CALC_KINDS = {"sum", "ratio", "level", "share", "cover"}
# refusal.reason values allowed by docs/api-docs/api-contract.md
REASONS = {"out_of_scope", "unknown_metric", "no_data", "weak_evidence", "service_unavailable"}

needs_data = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/make_data.py",
)


def header(table: str) -> list[str]:
    with (RAW / f"{table}.csv").open(encoding="utf-8") as f:
        return next(csv.reader(f))


def distinct(table: str, column: str) -> set[str]:
    with (RAW / f"{table}.csv").open(encoding="utf-8") as f:
        return {row[column] for row in csv.DictReader(f)}


def columns_used(calc: dict) -> list[str]:
    return [
        calc[k]
        for k in ("column", "numerator", "denominator", "brand_column", "category_column")
        if k in calc
    ]


# Where each dimension's codes live in the data.
DIMENSION_SOURCES = {
    "region": ("dim_region_channel", "region"),
    "channel": ("dim_region_channel", "channel"),
    "sku": ("dim_product", "sku"),
    "segment": ("dim_product", "segment"),
    "area": ("penetration_monthly", "area"),
    "panel_segment": ("penetration_monthly", "segment"),
    "category_basis": ("share_monthly", "category_basis"),
    "brand": ("share_monthly", "brand"),
}


def test_every_dimension_has_a_known_source():
    assert set(METRICS["dimensions"]) == set(DIMENSION_SOURCES)


@needs_data
@pytest.mark.parametrize("dim", sorted(DIMENSION_SOURCES))
def test_dimension_members_match_the_data(dim):
    table, column = DIMENSION_SOURCES[dim]
    assert set(METRICS["dimensions"][dim]["members"]) == distinct(table, column)


def test_groups_and_defaults_point_at_real_members():
    for dim in METRICS["dimensions"].values():
        members = set(dim["members"])
        for group in dim.get("groups", {}).values():
            assert set(group["members"]) <= members
        if "default" in dim:
            assert dim["default"] in members
        for choices in dim.get("ambiguous", {}).values():
            assert set(choices) <= members


def test_sku_segments_are_real_segments():
    segments = set(METRICS["dimensions"]["segment"]["members"])
    for sku in METRICS["dimensions"]["sku"]["members"].values():
        assert sku["segment"] in segments


@pytest.mark.parametrize("key", sorted(METRICS["metrics"]))
def test_metric_is_complete(key):
    m = METRICS["metrics"][key]
    assert m["label"]["vi"] and m["label"]["en"]
    assert m["synonyms"]
    assert m["status"] in STATUSES
    assert m["calc"]["kind"] in CALC_KINDS
    assert m["default_compare"] in METRICS["periods"]["compare"]
    assert set(m["filters"]) <= set(METRICS["dimensions"])
    assert set(m.get("requires", [])) <= set(m["filters"])
    if "alternative" in m:
        assert m["alternative"] in METRICS["metrics"]


@needs_data
@pytest.mark.parametrize("key", sorted(METRICS["metrics"]))
def test_metric_columns_exist(key):
    m = METRICS["metrics"][key]
    for col in columns_used(m["calc"]):
        table, _, name = col.rpartition(".")
        assert name in header(table or m["source"]), f"{key}: {col} not in data"


def synonym_owners(entries: dict) -> dict[str, set[str]]:
    owners: dict[str, set[str]] = {}
    for code, entry in entries.items():
        for word in entry.get("synonyms", []):
            owners.setdefault(word.lower(), set()).add(code)
    return owners


def test_no_word_means_two_metrics():
    clashes = {w: o for w, o in synonym_owners(METRICS["metrics"]).items() if len(o) > 1}
    assert not clashes


@pytest.mark.parametrize("dim", sorted(METRICS["dimensions"]))
def test_no_word_means_two_members_of_one_dimension(dim):
    d = METRICS["dimensions"][dim]
    entries = {**d["members"], **d.get("groups", {})}
    clashes = {w: o for w, o in synonym_owners(entries).items() if len(o) > 1}
    assert not clashes


def test_refusals_are_complete():
    for kind in REFUSALS["kinds"].values():
        assert kind["reason"] in REASONS
        assert kind["why"]["vi"] and kind["why"]["en"]
        assert "offer" in kind or kind.get("offer_from") == "metric_labels"
        if kind.get("look_in"):
            assert kind["look_in"]["vi"] and kind["look_in"]["en"]
            assert "is_example" in kind["look_in"]
