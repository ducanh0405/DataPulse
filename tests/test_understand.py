"""Understanding a question: the form, the instructions, and the model's answer turned into
a Form. A fake model is used; the live check runs only with DATAPULSE_LIVE=1."""

import os
from datetime import date

import pytest

from tests.test_tools import RAW

RUN = date(2026, 11, 12)
needs_data = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/make_data.py",
)


def blank(**kw):
    """A model answer with every field empty, then `kw`."""
    from app.understand import FILTER_DIMS

    out = {
        "kind": "answer",
        "metric": None,
        "metric_2": None,
        "period": None,
        "compare": None,
        "by": None,
        "refusal": None,
        "claimed": None,
        "follow_up": False,
    }
    out.update({d: [] for d in FILTER_DIMS})
    out.update(kw)
    return out


def test_every_allowed_value_comes_from_the_metric_list():
    from app.tools import metric_list
    from app.understand import schema

    s = schema(RUN)["properties"]
    assert set(s["metric"]["enum"]) - {None} == set(metric_list()["metrics"])
    assert "Mekong" in s["region"]["items"]["enum"] and "South" in s["region"]["items"]["enum"]
    assert "2026-11" in s["period"]["enum"] and "2026-12" not in s["period"]["enum"]
    assert "weak_evidence" in s["refusal"]["enum"]  # allowed, but never offered in the text


def test_instructions_carry_the_date_and_the_lists():
    from app.understand import instructions

    text = instructions(RUN)
    assert "thứ Năm 12/11/2026" in text
    assert "Mekong = Miền Tây" in text and "days_of_cover: Số ngày tồn kho" in text
    assert "competitor_named" in text and "service_unavailable" not in text


def test_model_answer_becomes_a_form():
    from app.understand import to_form

    # A comparison the question does not name is dropped: the default applies.
    assert to_form(blank(metric="sales", compare="previous", compare_named=False)).compare is None
    f = to_form(
        blank(
            metric="sales", period="last_week", region=["Mekong"], compare="yoy", compare_named=True
        )
    )
    assert (f.metric, f.period, f.compare, f.filters) == (
        "sales",
        "last_week",
        "yoy",
        {"region": "Mekong"},
    )
    f = to_form(blank(metric="purchase_frequency", metric_2="spend_per_buyer", area=["Rural"]))
    assert f.metric == ["purchase_frequency", "spend_per_buyer"]
    f = to_form(blank(channel=["TT", "MT"]))
    assert f.filters == {"channel": ["TT", "MT"]}


def test_follow_up_needs_a_previous_turn():
    from app.understand import to_form

    assert to_form(blank(follow_up=True), has_previous=False).follow_up is False
    assert to_form(blank(follow_up=True), has_previous=True).follow_up is True


def test_previous_turn_is_sent_to_the_model():
    from app.assistant import Form
    from app.understand import understand

    seen = {}

    def fake(instructions, question, schema):
        seen["q"] = question
        return blank(follow_up=True, region=["NorthAll"])

    prev = Form(metric="sales", period="last_week", filters={"region": "Mekong"})
    f = understand("còn miền Bắc?", prev, RUN, fake)
    assert seen["q"].startswith("Lượt trước: {") and '"region": "Mekong"' in seen["q"]
    assert seen["q"].endswith("Câu hỏi: còn miền Bắc?")
    assert f.follow_up and f.filters == {"region": "NorthAll"}


@needs_data
def test_assistant_uses_the_model_and_survives_its_failure(tmp_path):
    from app.assistant import Assistant
    from app.llm import LLMUnavailable
    from app.store import Store

    store = Store()
    bot = Assistant(store, tmp_path, fill_form=lambda *_: blank(metric="sales", period="last_week"))
    assert bot.ask("doanh số tuần rồi")["status"] == "answered"

    def down(*_):
        raise LLMUnavailable("quota")

    a = Assistant(store, tmp_path, fill_form=down).ask("doanh số tuần rồi")
    assert a["status"] == "refused" and a["refusal"]["reason"] == "service_unavailable"


@needs_data
@pytest.mark.skipif(os.environ.get("DATAPULSE_LIVE") != "1", reason="live model: DATAPULSE_LIVE=1")
def test_live_model_reads_two_questions(tmp_path):
    from app.assistant import Assistant

    bot = Assistant(log_dir=tmp_path)
    a = bot.ask("doanh số miền tây tuần rồi so cùng kỳ sao em")
    assert a["understood"]["metric"]["key"] == "sales"
    assert a["understood"]["filters"] == {"region": "Miền Tây"}
    b = bot.ask("còn miền Bắc thì sao?", a["conversation_id"])
    assert b["understood"]["changed"] == ["region"]
