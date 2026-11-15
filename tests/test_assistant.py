"""The Ask harness without the model: given a filled form, the right kind of answer.

The 32 eval questions supply the forms (their `expected` part), so every path is run.
"""

import pytest

from tests.test_eval_questions import ITEMS
from tests.test_tools import RAW

pytestmark = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/make_data.py",
)


@pytest.fixture(scope="module")
def store():
    from app.store import Store

    return Store()


@pytest.fixture
def bot(store, tmp_path):
    from app.assistant import Assistant

    return Assistant(store=store, log_dir=tmp_path)


def form_of(expected):
    """The form the model should fill in for this question."""
    from app.assistant import Form

    e = dict(expected)
    kind = {"ask_back": "answer"}.get(e["kind"], e["kind"])
    filters = e.get("filters", {}) if e["kind"] != "ask_back" else {}
    return Form.from_dict({**e, "kind": kind, "filters": filters})


@pytest.mark.parametrize("q", ITEMS, ids=[q["id"] for q in ITEMS])
def test_every_eval_question_gets_the_right_kind_of_answer(bot, q):
    e = q["expected"]
    if "unsupported" in e:
        pytest.skip(f"Ask cannot give this answer yet: {e['unsupported']}")
    a = bot.ask(q["text"], form=form_of(e))
    assert a["text"] and a["log_id"].startswith("A-") and a["conversation_id"]
    if e["kind"] in ("answer", "why"):
        first = e["metric"][0] if isinstance(e["metric"], list) else e["metric"]
        assert a["status"] == "answered" and a["refusal"] is None
        assert a["understood"]["metric"]["key"] == first
    elif e["kind"] == "ask_back":
        assert a["status"] == "answered"
        assert a["clarify"] == {"ask_for": e["ask_for"]}
        assert a["suggestions"]
    elif e["kind"] == "refuse":
        assert a["status"] == "refused"
        assert a["refusal"]["kind"] == e["refusal"]
        assert a["refusal"]["suggestions"]
    else:
        assert a["status"] == "answered" and "chưa có trong bản này" in a["text"]


def test_follow_up_changes_only_what_it_names(bot):
    from app.assistant import Form

    first = bot.ask("doanh số miền tây tuần rồi", form=form_of(ITEMS[0]["expected"]))
    cid = first["conversation_id"]
    assert first["understood"]["changed"] == []
    a = bot.ask("còn miền Bắc?", cid, Form(follow_up=True, filters={"region": "NorthAll"}))
    assert a["understood"]["changed"] == ["region"]
    assert a["understood"]["filters"] == {"region": "Miền Bắc (gồm Hà Nội)"}
    assert a["understood"]["period"] == first["understood"]["period"]

    a = bot.ask("so với tuần trước?", cid, Form(follow_up=True, compare="previous"))
    assert a["understood"]["changed"] == ["compare"]
    assert a["understood"]["filters"] == {"region": "Miền Bắc (gồm Hà Nội)"}


def test_a_follow_up_in_a_new_conversation_stands_alone(bot):
    from app.assistant import Form

    a = bot.ask("còn miền Bắc?", form=Form(metric="sales", period="last_week", follow_up=True))
    assert a["understood"]["changed"] == []


def test_the_reply_to_an_ask_back_completes_the_question(bot):
    from app.assistant import Form

    a = bot.ask(
        "số ngày tồn kho giờ bao nhiêu", form=Form(metric="days_of_cover", period="yesterday")
    )
    assert a["clarify"] == {"ask_for": ["region", "sku"]}
    assert a["text"] == (
        "Số ngày tồn kho cần chọn một vùng và một sản phẩm. Bạn muốn xem vùng nào, sản phẩm nào?"
    )
    assert "Miền Tây" in a["suggestions"]
    b = bot.ask(
        "miền tây, hộp 180",
        a["conversation_id"],
        Form(follow_up=True, filters={"region": "Mekong", "sku": "RTD-180"}),
    )
    assert b["status"] == "answered" and "clarify" not in b
    assert b["understood"]["filters"] == {"region": "Miền Tây", "sku": "Milo hộp 180 ml"}


def test_an_unclear_turn_is_not_remembered(bot):
    from app.assistant import Form

    a = bot.ask("doanh số tuần rồi", form=Form(metric="sales", period="last_week"))
    cid = a["conversation_id"]
    bad = bot.ask("nông thôn", cid, Form(follow_up=True, filters={"area": "Rural"}))
    assert bad["text"].startswith("Mình chưa hiểu rõ")
    b = bot.ask("còn miền Tây?", cid, Form(follow_up=True, filters={"region": "Mekong"}))
    assert b["status"] == "answered" and b["understood"]["changed"] == ["region"]


def test_after_a_month_not_published_the_user_can_ask_for_another(bot):
    from app.assistant import Form

    q27 = next(q for q in ITEMS if q["id"] == "q27")
    a = bot.ask(q27["text"], form=form_of(q27["expected"]))
    assert a["status"] == "refused"
    b = bot.ask("vậy tháng 9 thì sao", a["conversation_id"], Form(follow_up=True, period="2026-09"))
    assert b["status"] == "answered"
    assert b["understood"]["changed"] == ["period"]
    assert b["understood"]["metric"]["key"] == "value_share"


def test_a_wrong_premise_is_corrected_first(bot):
    q12 = next(q for q in ITEMS if q["id"] == "q12")
    form = form_of(q12["expected"])
    assert form.claimed == "down"  # "tụt dữ vậy"; Miền Tây sales actually rose
    a = bot.ask(q12["text"], form=form)
    assert a["text"].startswith("Thực ra doanh số tăng, không phải giảm.")
    assert "chưa có trong bản này" in a["text"]  # the cause split is C2


def test_a_refusal_has_three_parts(bot):
    from app.assistant import Form

    a = bot.ask("share so với Ovaltine", form=Form(kind="refuse", refusal="competitor_named"))
    assert a["understood"] is None and a["refusal"]["reason"] == "no_data"
    assert "không có số bán của đối thủ theo tên" in a["text"]  # why not
    assert a["refusal"]["suggestions"]  # the closest thing it can show
    assert "Báo cáo nghiên cứu thị trường (ví dụ)" in a["text"]  # where it might be


def test_the_closest_question_is_offered_first(bot):
    from app.assistant import Form

    form = Form(
        kind="refuse",
        refusal="finer_than_data",
        metric="sales",
        period="2026-10",
        filters={"region": "Southeast"},
    )
    a = bot.ask("doanh so tinh Dong Nai thang 10", form=form)
    assert a["refusal"]["suggestions"][0] == "Doanh số Đông Nam Bộ tháng 10/2026"


def test_a_month_not_published_offers_the_latest(bot):
    q27 = next(q for q in ITEMS if q["id"] == "q27")
    a = bot.ask(q27["text"], form=form_of(q27["expected"]))
    assert "Số mới nhất là tháng 9/2026." in a["text"]
    assert a["refusal"]["suggestions"] == [
        "Thị phần Kênh truyền thống Miền Bắc (gồm Hà Nội) tháng 9/2026"
    ]


def test_share_online_is_not_measured(bot):
    from app.assistant import Form

    form = Form(metric="value_share", period="2026-09", filters={"channel": "eCommerce"})
    a = bot.ask("thị phần online tháng 9", form=form)
    assert a["refusal"]["kind"] == "not_measured"
    assert a["refusal"]["suggestions"] == [
        "Thị phần Kênh truyền thống tháng 9/2026",
        "Thị phần Kênh hiện đại tháng 9/2026",
    ]


def test_two_metrics_in_one_question(bot):
    q21 = next(q for q in ITEMS if q["id"] == "q21")
    a = bot.ask(q21["text"], form=form_of(q21["expected"]))
    assert a["chart"] is None and len(a["table"]["rows"]) == 2
    assert a["understood"]["metric"]["label"] == "Số lần mua mỗi hộ, Chi tiêu mỗi hộ mua"


def test_a_form_the_lookup_cannot_run_asks_to_rephrase(bot):
    from app.assistant import Form

    a = bot.ask(
        "doanh số nông thôn",
        form=Form(metric="sales", period="last_week", filters={"area": "Rural"}),
    )
    assert a["status"] == "answered" and a["text"].startswith("Mình chưa hiểu rõ câu hỏi")


def test_every_question_is_logged(bot, tmp_path):
    from app import audit
    from app.assistant import Form

    a = bot.ask("doanh số tuần rồi", form=Form(metric="sales", period="last_week"))
    b = bot.ask("dự báo tháng 12", form=Form(kind="refuse", refusal="forecast"))
    records = audit.read(tmp_path)
    assert [r["log_id"] for r in records] == [a["log_id"], b["log_id"]]
    assert records[0]["type"] == "answer" and records[1]["type"] == "refusal"
    assert records[0]["content"] == "doanh số tuần rồi"
    assert records[0]["result"]["lookups"][0]["queries"]
    assert records[0]["time"].endswith("+07:00")
    assert a["speech"]["audio_url"] == f"/api/v1/speech/{a['log_id']}"


def test_filters_that_add_nothing_are_dropped():
    from app.assistant import Form, tidy

    f = tidy(
        Form(metric="sales", filters={"brand": "Milo", "segment": "Powder", "sku": "PWD-SACH22"})
    )
    assert f.filters == {"sku": "PWD-SACH22"}
    f = tidy(Form(metric="distributor_stock", filters={"channel": "TT", "region": "Mekong"}))
    assert f.filters == {"region": "Mekong"}
    # A segment that does not match the product is kept: the lookup then finds no rows.
    f = tidy(Form(metric="volume", filters={"segment": "RTD", "sku": "PWD-TIN400"}))
    assert f.filters == {"segment": "RTD", "sku": "PWD-TIN400"}
    f = tidy(Form(metric="value_share", filters={"brand": "Milo"}))
    assert f.filters == {"brand": "Milo"}  # share takes a brand


def test_a_fall_with_no_comparison_named_gets_both(bot):
    from app.assistant import Form

    form = Form(
        kind="why", metric="sales", period="2026-10", filters={"region": "Mekong"}, claimed="down"
    )
    a = bot.ask("sao sales Miền Tây tháng 10 tụt dữ vậy em", form=form)
    # Down against September, up against October 2025: Ask says it depends.
    assert a["text"].startswith(
        "Còn tùy so với kỳ nào: doanh số giảm so với kỳ trước, nhưng tăng so với cùng kỳ năm trước."
    )
    assert "so với cùng kỳ năm trước (" in a["text"] and "so với kỳ trước (" in a["text"]
    assert "; Kỳ trước: Tháng 9/2026" in a["understood"]["compare"]
    assert len(a["table"]["columns"]) == 8 and len(a["table"]["rows"][0]) == 8


def test_rose_or_fell_gets_both_without_a_premise(bot):
    from app.assistant import Form

    a = bot.ask(
        "ROS tuần rồi tăng hay giảm em",
        form=Form(metric="rate_of_sale", period="last_week", claimed="either"),
    )
    assert not a["text"].startswith(("Thực ra", "Còn tùy"))
    assert "so với cùng kỳ năm trước (" in a["text"] and "so với kỳ trước (" in a["text"]


def test_per_product_rows_get_both_in_the_table(bot):
    from app.assistant import Form

    form = Form(
        kind="why",
        metric="numeric_distribution",
        period="2026-10",
        filters={"channel": "MT", "region": "Hanoi"},
        claimed="down",
    )
    a = bot.ask("tại sao tỷ lệ có hàng MT Hà Nội tháng 10 tụt vậy", form=form)
    assert "Bảng có thêm so sánh với kỳ trước." in a["text"]
    assert all(len(row) == 8 for row in a["table"]["rows"])


def test_a_named_comparison_or_a_year_gets_one(bot):
    from app.assistant import Form

    a = bot.ask("x", form=Form(metric="sales", period="last_week", compare="yoy", claimed="down"))
    assert ";" not in a["understood"]["compare"]
    a = bot.ask("x", form=Form(metric="sales", period="this_year", claimed="either"))
    assert ";" not in a["understood"]["compare"]
