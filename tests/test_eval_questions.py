"""The Ask test questions: well formed, and every expected call runs as written.

This does not grade the assistant (that needs the harness); it keeps the expected answers
in step with app/metrics.yaml and the lookup.
"""

from pathlib import Path

import pytest
import yaml

from tests.test_tools import RAW

EVAL = Path(__file__).resolve().parent / "eval"
ITEMS = [
    q
    for name in ("ask_questions.yaml", "holdout_questions.yaml")
    for q in yaml.safe_load((EVAL / name).read_text(encoding="utf-8"))
]
REFUSALS = Path(__file__).resolve().parent.parent / "config" / "refusals.yaml"
needs_data = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/gendata.py",
)


def test_questions_are_well_formed():
    ids = [q["id"] for q in ITEMS]
    assert len(ids) == len(set(ids))
    kinds = set(yaml.safe_load(REFUSALS.read_text(encoding="utf-8"))["kinds"])
    for q in ITEMS:
        e = q["expected"]
        assert q["text"] and e["says"]
        assert e["kind"] in {"answer", "ask_back", "refuse", "why", "document"}
        if q["follows"]:
            assert q["follows"] in ids
        if e["kind"] == "refuse":
            assert e["refusal"] in kinds


def _period(p):
    """A period word, or "2026-11", "2026-Q3", "2026-W45" (a week the question writes by its
    dates or number)."""
    from app.share.periods import iso_week, month, quarter

    if p and p[:4].isdigit():
        y, part = p.split("-")
        if part.startswith("W"):
            return iso_week(int(y), int(part[1:]))
        return quarter(int(y), int(part[1:])) if part.startswith("Q") else month(int(y), int(part))
    return p


@pytest.fixture(scope="module")
def store():
    from app.share.store import Store

    return Store()


@needs_data
@pytest.mark.parametrize("q", ITEMS, ids=[q["id"] for q in ITEMS])
def test_expected_call_runs(q, store):
    from app.share.tools import NeedsFilter, Refused, query_metric

    e = q["expected"]
    if "unsupported" in e:
        pytest.skip(f"Ask cannot give this answer yet: {e['unsupported']}")
    if e["kind"] in ("answer", "why"):
        metrics = e["metric"] if isinstance(e["metric"], list) else [e["metric"]]
        for m in metrics:
            r = query_metric(
                m, _period(e["period"]), e["compare"], e["filters"], e.get("by"), store=store
            )
            assert r.total is not None or r.rows
    elif e["kind"] == "ask_back" and e["ask_for"] == ["metric"]:
        assert e["metric"] is None  # "which number?": nothing for the lookup to run
    elif e["kind"] == "ask_back":
        with pytest.raises(NeedsFilter) as x:
            query_metric(
                e["metric"],
                _period(e["period"]),
                e.get("compare"),
                e.get("filters") or {},
                e.get("by"),
                store=store,
            )
        assert x.value.dims == e["ask_for"]
    elif e.get("refusal") == "no_data_for_period":
        with pytest.raises(Refused) as x:
            query_metric(e["metric"], _period(e["period"]), None, e["filters"], store=store)
        assert f"{x.value.latest.start:%Y-%m}" == e["latest"]
    elif e.get("refusal") == "too_much_left_out":
        with pytest.raises(Refused) as x:
            query_metric(e["metric"], _period(e["period"]), e["compare"], e["filters"], store=store)
        assert x.value.kind == "too_much_left_out" and x.value.extra


@pytest.mark.parametrize("q", ITEMS, ids=[q["id"] for q in ITEMS])
def test_every_expected_period_word_is_said_in_its_question(q):
    """The period-word check (fix A) must not reject a question it should answer."""
    from datetime import date

    from app.share.periods import period_word_said, times_in
    from app.share.tools import metric_list

    words = metric_list()["periods"]["words"]
    p = q["expected"].get("period")
    if (
        p not in words
        or p == "yesterday"
        or q["follows"]
        or times_in(q["text"], date(2026, 11, 12))
    ):
        pytest.skip("no period word to check")
    assert period_word_said(q["text"], words[p]["synonyms"])
