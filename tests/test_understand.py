"""Understanding a question: the form, the instructions, and the model's answer turned into
a Form. A fake model is used; the live check runs only with DATAPULSE_LIVE=1."""

import os
from datetime import date

import pytest

from tests.test_tools import RAW

RUN = date(2026, 11, 12)
needs_data = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/gendata.py",
)


def blank(**kw):
    """A model answer with every field empty, then `kw`."""
    from app.ask.understand import FILTER_DIMS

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
    from app.ask.understand import schema
    from app.share.tools import metric_list

    s = schema(RUN)["properties"]
    assert set(s["metric"]["enum"]) - {None} == set(metric_list()["metrics"])
    assert "Mekong" in s["region"]["items"]["enum"] and "South" in s["region"]["items"]["enum"]
    assert "2026-11" in s["period"]["enum"] and "2026-12" not in s["period"]["enum"]
    assert "weak_evidence" in s["refusal"]["enum"]  # allowed, but never offered in the text


def test_instructions_carry_the_date_and_the_lists():
    from app.ask.understand import instructions

    text = instructions(RUN)
    assert "thứ Năm 12/11/2026" in text
    assert "Mekong = Miền Tây" in text and "days_of_cover: Số ngày tồn kho" in text
    assert "competitor_named" in text and "service_unavailable" not in text


def test_model_answer_becomes_a_form():
    from app.ask.understand import to_form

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
    assert to_form(blank(metric="sales", last_months=3)).period == "last_3_months"
    from app.ask.understand import quarters

    assert quarters(RUN)[0] == "2024-Q1" and quarters(RUN)[-1] == "2026-Q4"
    f = to_form(blank(metric="sales", date_from="2026-11-02", date_to="2026-11-08"))
    assert (f.period, f.date_from, f.date_to) == (None, "2026-11-02", "2026-11-08")


def test_a_number_or_time_the_question_does_not_name_is_dropped():
    from app.ask.understand import to_form

    # h06 in the honest score: "còn MT thì s, cùng kỳ năm ngoái nữa" with no turn before.
    f = to_form(blank(metric="sales", metric_named=False, period="last_week", period_named=False))
    assert (f.metric, f.period) == (None, None)
    # A refusal keeps its metric: it is the closest question the data can answer.
    f = to_form(blank(kind="refuse", refusal="forecast", metric="sell_in", metric_named=False))
    assert f.metric == "sell_in"


def test_follow_up_needs_a_previous_turn():
    from app.ask.understand import to_form

    assert to_form(blank(follow_up=True), has_previous=False).follow_up is False
    assert to_form(blank(follow_up=True), has_previous=True).follow_up is True


def test_previous_turn_is_sent_to_the_model():
    from app.ask.assistant import Form
    from app.ask.understand import understand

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
    from app.ask.assistant import Assistant
    from app.share.llm import LLMUnavailable
    from app.share.store import Store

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
    from app.ask.assistant import Assistant

    bot = Assistant(log_dir=tmp_path)
    a = bot.ask("doanh số miền tây tuần rồi so cùng kỳ sao em")
    assert a["understood"]["metric"]["key"] == "sales"
    assert a["understood"]["filters"] == {"region": "Miền Tây"}
    b = bot.ask("còn miền Bắc thì sao?", a["conversation_id"])
    assert b["understood"]["changed"] == ["region"]


def test_dates_and_months_count_only_when_the_question_writes_a_time():
    from app.ask.understand import understand

    def model(**kw):
        return lambda *_: blank(metric="sales", period_named=False, **kw)

    dates = {"date_from": "2026-11-02", "date_to": "2026-11-08"}
    f = understand("doanh so tuan 2-8/11", None, RUN, model(**dates))
    assert (f.date_from, f.date_to) == ("2026-11-02", "2026-11-08")  # written: kept
    f = understand("còn MT thì sao", None, RUN, model(**dates))
    assert (f.date_from, f.date_to, f.period) == (None, None, None)  # made up: dropped
    f = understand("ROS 3 thang gan day, tung thang", None, RUN, model(last_months=3))
    assert f.period == "last_3_months"  # h05: the model said period_named false
    assert understand("ROS từng tháng", None, RUN, model(last_months=3)).period is None
    # "tuần rồi" with dates the model worked out itself: code's reading of the word wins.
    f = understand(
        "ROS tuần rồi",
        None,
        RUN,
        lambda *_: blank(metric="rate_of_sale", period="last_week", **dates),
    )
    assert (f.period, f.date_from, f.date_to) == ("last_week", None, None)


def test_a_cut_off_counts_only_when_its_number_is_in_the_question():
    from app.ask.understand import understand

    def model(**kw):
        return lambda *_: blank(metric="days_of_cover", period="yesterday", **kw)

    cut = {"cutoff_on": "value", "cutoff_op": "below", "cutoff_value": 7}
    f = understand("có cái nào dưới 7 ngày ko", None, RUN, model(**cut))
    assert f.cutoff == {"on": "value", "op": "below", "value": 7}
    assert understand("có cái nào sắp hết hàng ko", None, RUN, model(**cut)).cutoff is None
    fall = {"cutoff_on": "fall", "cutoff_op": None, "cutoff_value": -5}
    assert understand("vùng nào giảm hơn 5%", None, RUN, model(**fall)).cutoff == {
        "on": "fall",
        "op": None,
        "value": 5,
    }


def test_a_period_word_the_question_does_not_say_is_dropped():
    from app.ask.understand import understand

    # h06 as the model filled it in the honest score: "last week" made up.
    made_up = lambda *_: blank(metric="sales", period="last_week", channel=["MT"])  # noqa: E731
    assert understand("còn MT thì s, cùng kỳ năm ngoái nữa", None, RUN, made_up).period is None
    assert understand("doanh số MT tuần rồi", None, RUN, made_up).period == "last_week"
    latest = lambda *_: blank(metric="days_of_cover", period="yesterday")  # noqa: E731
    assert understand("tồn kho miền Trung", None, RUN, latest).period == "yesterday"  # not checked


def test_so_vs_between_two_numbers_is_not_a_comparison_of_time():
    """h12: in "sell-in … so vs sales", "so vs" joins the two numbers."""
    from app.ask.understand import understand

    def model(**kw):
        return lambda *_: blank(
            metric="sell_in", metric_2="sales", period="2026-10", compare="previous", **kw
        )

    h12 = "ờ sell-in T10 bôt lon 400 Miền Tây so vs sales ra thị trường thì lệch nhiều ko"
    assert understand(h12, None, RUN, model(compare_named=True)).compare is None
    f = understand("sell in vs sales T10 so vs T9", None, RUN, model(compare_named=True))
    assert f.compare == "previous"
