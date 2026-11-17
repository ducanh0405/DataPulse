"""The fictional company documents in kb/ (C7): marked as fictional, and in step with
the data and app/metrics.yaml."""

import csv
from pathlib import Path

import pytest

from tests.test_tools import RAW

KB = Path(__file__).resolve().parent.parent / "kb"
HEADER = "TÀI LIỆU GIẢ LẬP CHO DEMO"


def test_every_document_says_it_is_fictional():
    docs = [p for p in KB.glob("*.md") if p.name != "README.md"]
    assert docs
    for p in docs:
        assert p.read_text(encoding="utf-8").splitlines()[0] == HEADER, p.name


def test_every_metric_has_a_definition_marked_as_an_assumption():
    from app.share.tools import metric_list

    text = (KB / "dinh-nghia-chi-so.md").read_text(encoding="utf-8")
    for key, m in metric_list()["metrics"].items():
        assert f"### {m['label']['vi']}" in text, key
    sections = text.split("\n### ")[1:]
    assert all("GIẢ ĐỊNH" in s for s in sections)


@pytest.mark.skipif(not (RAW / "promotions.csv").exists(), reason="data/raw not generated")
def test_the_promotion_calendar_matches_the_data():
    from scripts.make_kb import calendar

    with (RAW / "promotions.csv").open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["end_date"] >= "2026-01-01"]
    text = (KB / "lich-khuyen-mai-2026.md").read_text(encoding="utf-8")
    assert text == calendar(rows)  # re-run scripts/make_kb.py after the data changes
    assert all(f"| {r['promo_id']} |" in text for r in rows)
