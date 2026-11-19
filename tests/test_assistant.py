"""The Ask harness without the model: given a filled form, the right kind of answer.

The 32 eval questions supply the forms (their `expected` part), so every path is run.
"""

import pytest

from tests.test_eval_questions import ITEMS
from tests.test_tools import RAW

# Found while writing h11-h20's expected parts (16/11), left unfixed until their honest
# score has run. Remove an entry when its bug is fixed.
KNOWN_BUGS: dict[str, str] = {}  # h16, h17 fixed 16/11 (quarter against quarter)

pytestmark = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/gendata.py",
)


@pytest.fixture(scope="module")
def store():
    from app.share.store import Store

    return Store()


@pytest.fixture
def bot(store, tmp_path):
    from app.ask.assistant import Assistant

    return Assistant(store=store, log_dir=tmp_path)


def form_of(expected):
    """The form the model should fill in for this question."""
    from app.ask.assistant import Form
    from scripts.eval_ask import week_as_dates

    e = week_as_dates(dict(expected))
    kind = {"ask_back": "answer"}.get(e["kind"], e["kind"])
    period = e.get("period")
    return Form.from_dict({**e, "kind": kind, "filters": e.get("filters") or {}, "period": period})


@pytest.mark.parametrize("q", ITEMS, ids=[q["id"] for q in ITEMS])
def test_every_eval_question_gets_the_right_kind_of_answer(bot, q):
    e = q["expected"]
    if q["id"] in KNOWN_BUGS:
        pytest.xfail(KNOWN_BUGS[q["id"]])
    if "unsupported" in e:
        pytest.skip(f"Ask cannot give this answer yet: {e['unsupported']}")
    a = bot.ask(q["text"], form=form_of(e))
    assert a["text"] and a["log_id"].startswith("A-") and a["conversation_id"]
    if e["kind"] in ("answer", "why"):
        first = e["metric"][0] if isinstance(e["metric"], list) else e["metric"]
        assert a["status"] == "answered" and a["refusal"] is None
        assert a["understood"]["metric"]["key"] == first
        assert "Bạn muốn xem kỳ nào?" not in a["text"]  # the time check passes it
    elif e["kind"] == "ask_back":
        assert a["status"] == "answered"
        assert a["clarify"] == {"ask_for": e["ask_for"]}
        assert a["suggestions"]
    elif e["kind"] == "refuse":
        assert a["status"] == "refused"
        assert a["refusal"]["kind"] == e["refusal"]
        assert a["refusal"]["suggestions"]
    else:  # a document question: quoted from kb/, with the document named
        assert a["status"] == "answered" and a["sources"][0]["kind"] == "doc"


def test_follow_up_changes_only_what_it_names(bot):
    from app.ask.assistant import Form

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
    from app.ask.assistant import Form

    a = bot.ask("còn miền Bắc?", form=Form(metric="sales", period="last_week", follow_up=True))
    assert a["understood"]["changed"] == []


def test_the_reply_to_an_ask_back_completes_the_question(bot):
    from app.ask.assistant import Form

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
    from app.ask.assistant import Form

    a = bot.ask("doanh số tuần rồi", form=Form(metric="sales", period="last_week"))
    cid = a["conversation_id"]
    bad = bot.ask("nông thôn", cid, Form(follow_up=True, filters={"area": "Rural"}))
    assert bad["text"].startswith("Mình chưa hiểu rõ")
    b = bot.ask("còn miền Tây?", cid, Form(follow_up=True, filters={"region": "Mekong"}))
    assert b["status"] == "answered" and b["understood"]["changed"] == ["region"]


def test_after_a_month_not_published_the_user_can_ask_for_another(bot):
    from app.ask.assistant import Form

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
    from app.ask.assistant import Form

    a = bot.ask("share so với Ovaltine", form=Form(kind="refuse", refusal="competitor_named"))
    assert a["understood"] is None and a["refusal"]["reason"] == "no_data"
    assert "không có số bán của đối thủ theo tên" in a["text"]  # why not
    assert a["refusal"]["suggestions"]  # the closest thing it can show
    assert "Báo cáo nghiên cứu thị trường (ví dụ)" in a["text"]  # where it might be


def test_the_closest_question_is_offered_first(bot):
    from app.ask.assistant import Form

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
    from app.ask.assistant import Form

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
    from app.ask.assistant import Form

    a = bot.ask(
        "doanh số nông thôn",
        form=Form(metric="sales", period="last_week", filters={"area": "Rural"}),
    )
    assert a["status"] == "answered" and a["text"].startswith("Mình chưa hiểu rõ câu hỏi")


def test_every_question_is_logged(bot, tmp_path):
    from app.ask.assistant import Form
    from app.share import audit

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
    from app.ask.assistant import Form, tidy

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
    from app.ask.assistant import Form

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
    from app.ask.assistant import Form

    a = bot.ask(
        "ROS tuần rồi tăng hay giảm em",
        form=Form(metric="rate_of_sale", period="last_week", claimed="either"),
    )
    assert not a["text"].startswith(("Thực ra", "Còn tùy"))
    assert "so với cùng kỳ năm trước (" in a["text"] and "so với kỳ trước (" in a["text"]


def test_per_product_rows_get_both_in_the_table(bot):
    from app.ask.assistant import Form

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
    from app.ask.assistant import Form

    a = bot.ask("x", form=Form(metric="sales", period="last_week", compare="yoy", claimed="down"))
    assert ";" not in a["understood"]["compare"]
    a = bot.ask("x", form=Form(metric="sales", period="this_year", claimed="either"))
    assert ";" not in a["understood"]["compare"]


def test_named_dates_are_the_period(bot):
    from app.ask.assistant import Form

    # h01 in the fresh questions: "tuần 2-8/11" is week 45, not the month so far.
    form = Form(
        metric="sales",
        date_from="2026-11-02",
        date_to="2026-11-08",
        compare="previous",
        filters={"channel": "TT", "region": "Mekong", "sku": "RTD-180"},
    )
    a = bot.ask("doanh so hop 180 tuan 2-8/11 mien tay TT so vs tuan truoc", form=form)
    assert a["status"] == "answered"
    assert "Tuần 45/2026 (02/11–08/11/2026)" in a["text"]
    assert "Tăng 1,1% so với kỳ trước (7,27 tỷ đồng)" in a["text"]  # from 7,35 and 7,27


def test_dates_that_are_not_dates_count_as_not_given():
    from app.ask.assistant import Form, form_period

    assert form_period(Form(period="last_week", date_from="2026-11-31", date_to="x")) == (
        "last_week"
    )
    assert form_period(Form(date_from="2026-11-08", date_to="2026-11-02")) is None


def test_named_dates_and_period_words_replace_each_other_in_a_follow_up(bot):
    from app.ask.assistant import Form

    a = bot.ask("doanh số tuần rồi", form=Form(metric="sales", period="last_week"))
    cid = a["conversation_id"]
    b = bot.ask(
        "còn 26/10-1/11?",
        cid,
        Form(follow_up=True, date_from="2026-10-26", date_to="2026-11-01"),
    )
    assert b["understood"]["changed"] == ["period"]
    assert "Tuần 44/2026" in b["text"]
    c = bot.ask("còn tháng 10?", cid, Form(follow_up=True, period="2026-10"))
    assert c["understood"]["changed"] == ["period"]
    assert "Tháng 10/2026" in c["text"] and "Tuần 44" not in c["text"]


def test_a_period_that_does_not_match_the_question_is_confirmed_not_answered(bot):
    from app.ask.assistant import Form

    # h01 as the model filled it in the honest score: the month so far for "tuần 2-8/11".
    form = Form(
        metric="sales",
        period="2026-11",
        compare="previous",
        filters={"channel": "TT", "region": "Mekong", "sku": "RTD-180"},
    )
    a = bot.ask("doanh so milo hop 180 tuan 2-8/11 mien tay kenh TT", form=form)
    assert a["status"] == "answered" and a["clarify"] == {"ask_for": ["period"]}
    assert a["text"].startswith("Câu hỏi nhắc tới 02/11–08/11/2026, nhưng mình đang hiểu là")
    assert a["table"] is None and a["chart"] is None and "tỷ đồng" not in a["text"]
    assert a["suggestions"][0].endswith("02/11–08/11/2026")
    assert a["understood"]["metric"]["key"] == "sales"


def test_a_named_time_in_the_future_is_a_forecast(bot):
    from app.ask.assistant import Form

    a = bot.ask("doanh số tháng 12 bao nhiêu", form=Form(metric="sales", period="2026-11"))
    assert a["status"] == "refused" and a["refusal"]["kind"] == "forecast"


def test_q3_for_household_figures_is_the_12_weeks_to_september(bot):
    from app.ask.assistant import Form

    form = Form(metric="penetration", period="2026-09", compare="yoy", filters={"area": "Rural"})
    a = bot.ask("tỉ lệ hộ mua nông thôn Q3 nay so vs 2025", form=form)
    assert "Bạn muốn xem kỳ nào?" not in a["text"] and a["table"]
    b = bot.ask("doanh số Q3", form=Form(metric="sales", period="2026-09"))
    assert b["clarify"] == {"ask_for": ["period"]}  # a daily number: Q3 is not September


def test_a_question_that_names_no_number_is_asked_about_not_guessed(bot):
    from app.ask.assistant import Form

    # h06 with no turn before it: Ask asks which number and keeps what it understood.
    a = bot.ask(
        "còn MT thì s, cùng kỳ năm ngoái nữa", form=Form(filters={"channel": "MT"}, compare="yoy")
    )
    assert a["text"] == "Mình hiểu: Kênh hiện đại, so với cùng kỳ năm trước. Bạn muốn xem số nào?"
    assert a["clarify"] == {"ask_for": ["metric"]} and "Doanh số" in a["suggestions"]
    b = bot.ask(
        "doanh số tuần rồi",
        a["conversation_id"],
        Form(follow_up=True, metric="sales", period="last_week"),
    )
    assert b["status"] == "answered" and b["understood"]["filters"] == {"channel": "Kênh hiện đại"}
    assert "so với cùng kỳ năm trước" in b["text"]


def test_a_daily_number_with_no_period_asks_for_the_period_and_keeps_the_rest(bot):
    from app.ask.assistant import Form

    # h05: understood except the period. Ask says what it understood and asks only that.
    form = Form(
        metric="rate_of_sale", filters={"channel": "OOH", "region": "Hanoi", "sku": "RTD-CAN240"}
    )
    a = bot.ask("OOH HN lon 240 ROS", form=form)
    assert a["text"].startswith(
        "Mình hiểu: sản lượng mỗi lượt điểm bán, Ngoài gia đình, Hà Nội, Milo lon 240 ml."
    )
    assert a["text"].endswith("Bạn muốn xem kỳ nào?") and a["clarify"] == {"ask_for": ["period"]}
    assert len(a["suggestions"]) == 4 and a["suggestions"][-1].endswith("3 tháng gần nhất")
    cid = a["conversation_id"]
    b = bot.ask("tháng trước", cid, Form(follow_up=True, period="last_month"))
    assert b["status"] == "answered" and "Tháng 10/2026" in b["text"]
    c = bot.ask("còn MT thì sao", cid, Form(follow_up=True, filters={"channel": "MT"}))
    assert c["understood"]["changed"] == ["channel"] and "Kênh hiện đại" in c["text"]


def test_two_areas_named_get_one_row_each(bot):
    from app.ask.assistant import Form

    # h07 as the model filled it in the honest score: it was asked back "which area".
    form = Form(
        metric=["penetration", "purchase_frequency"],
        period="2026-09",
        compare="yoy",
        filters={
            "area": ["Rural", "Urban 4 cities"],
            "panel_segment": "Total Milo",
            "brand": "Milo",
        },
        by="panel_segment",
        claimed="either",
    )
    a = bot.ask("tỉ lệ hộ mua Milo nông thôn vs thành thị Q3 nay so vs 2025 sao", form=form)
    assert a["status"] == "answered" and "clarify" not in a
    rows = [r[0] for r in a["table"]["rows"]]
    assert rows.count("Nông thôn") == 2 and rows.count("Thành thị 4 thành phố") == 2
    assert "Tỷ lệ hộ mua" in a["text"] and "Số lần mua mỗi hộ" in a["text"]


def test_a_breakdown_by_a_dimension_named_once_is_dropped():
    from app.ask.assistant import Form, tidy

    f = tidy(Form(metric="penetration", filters={"panel_segment": "RTD"}, by="panel_segment"))
    assert f.by is None and f.filters == {"panel_segment": "RTD"}
    f = tidy(Form(metric="sales", filters={"region": ["Hanoi", "North"]}, by="region"))
    assert f.by == "region"


def test_rows_the_user_named_are_each_said_with_their_change(bot):
    from app.ask.assistant import Form

    form = Form(
        metric="penetration",
        period="2026-09",
        compare="yoy",
        filters={"area": ["Rural", "Urban 4 cities"]},
    )
    a = bot.ask("tỉ lệ hộ mua nông thôn vs thành thị", form=form)
    # The 12-week window is shown, and no excuse for rows the user asked for.
    assert a["text"].startswith("Tỷ lệ hộ mua, Tháng 9/2026 (12 tuần 09/07–30/09/2026): Nông thôn ")
    assert "không gộp được" not in a["text"]
    assert "Nông thôn 22,2%, giảm 0,5 điểm phần trăm so với cùng kỳ năm trước (22,7%)." in a["text"]
    assert a["understood"]["period"]["from"] == "2026-07-09"


def test_many_rows_say_the_highest_lowest_and_how_many_rose(bot):
    from app.ask.assistant import Form

    a = bot.ask(
        "doanh số tháng 10 theo vùng", form=Form(metric="sales", period="2026-10", by="region")
    )
    assert "Cao nhất là TP.HCM" in a["text"]
    assert a["text"].endswith("So với cùng kỳ năm trước: tăng ở 6 trong 6 vùng.")
    b = bot.ask(
        "tồn kho miền trung",
        form=Form(metric="days_of_cover", period="yesterday", filters={"region": "Central"}),
    )
    assert "không gộp được giữa các sản phẩm, nên mình liệt kê từng sản phẩm" in b["text"]


def test_three_months_one_by_one(bot):
    from app.ask.assistant import Form

    # h05 and h06 of the honest score, as the model should now fill them.
    filters = {"channel": "OOH", "region": "Hanoi", "sku": "RTD-CAN240"}
    form = Form(metric="rate_of_sale", period="last_3_months", filters=filters, by="segment")
    a = bot.ask("OOH HN lon 240 ROS 3 thang gan day, tung thang a", form=form)
    assert a["status"] == "answered" and "Bạn muốn xem kỳ nào?" not in a["text"]  # time check
    assert "3 tháng, tháng 8–10/2026 (01/08–31/10/2026)" in a["text"]
    assert a["chart"]["type"] == "line"
    assert a["chart"]["categories"] == ["Tháng 8/2026", "Tháng 9/2026", "Tháng 10/2026"]
    assert [r[0] for r in a["table"]["rows"]][:3] == a["chart"]["categories"]
    b = bot.ask(
        "còn MT thì s, cùng kỳ năm ngoái nữa",
        a["conversation_id"],
        Form(follow_up=True, filters={"channel": "MT"}, compare="yoy"),
    )
    assert b["understood"]["changed"] == ["compare", "channel"]
    assert (
        "Tháng 8/2026 76,8 đơn vị / lượt điểm bán, tăng 4,9% so với cùng kỳ năm trước" in b["text"]
    )


def test_months_not_published_yet_are_named(bot):
    from app.ask.assistant import Form

    form = Form(
        metric="value_share", period="last_3_months", filters={"channel": "TT", "region": "South"}
    )
    a = bot.ask("thị phần TT miền Nam 3 tháng gần đây", form=form)
    assert a["text"].endswith("Tháng 10/2026 chưa có số liệu.")
    assert len(a["table"]["rows"]) == 2


def test_quarters_for_daily_household_and_share_numbers(bot):
    from app.ask.assistant import Form

    a = bot.ask(
        "doanh số miền tây Q3",
        form=Form(metric="sales", period="2026-Q3", filters={"region": "Mekong"}),
    )
    assert "Quý 3/2026 (01/07–30/09/2026)" in a["text"] and "Bạn muốn xem kỳ nào?" not in a["text"]
    form = Form(metric="penetration", period="2026-Q3", compare="yoy", filters={"area": "Rural"})
    b = bot.ask("tỉ lệ hộ mua nông thôn Q3 so vs 2025", form=form)
    assert (
        "nên Quý 3/2026 được đọc bằng 12 tuần 09/07–30/09/2026, thiếu 01/07–08/07/2026."
        in b["text"]
    )
    form = Form(
        metric="value_share", period="2026-Q3", filters={"channel": "TT", "region": "South"}
    )
    c = bot.ask("thị phần TT miền Nam Q3", form=form)
    assert c["text"].endswith("Thị phần không có số cho cả quý, nên mình cho từng tháng.")
    assert c["chart"]["categories"] == ["Tháng 7/2026", "Tháng 8/2026", "Tháng 9/2026"]


def test_a_household_quarter_is_compared_with_the_quarter_before(bot):
    """h16/h17: "Q3 so Q2" on a 12-week figure is September against June, not August."""
    from app.ask.assistant import Form

    form = Form(
        metric="spend_per_buyer", period="2026-Q3", compare="previous", filters={"area": "Rural"}
    )
    a = bot.ask("chi tiêu / người mua nông thôn Q3 so Q2", form=form)
    assert "Bạn muốn xem kỳ nào?" not in a["text"]  # the time check finds Q2
    assert a["text"].endswith("Quý 2/2026 được so bằng 12 tuần 08/04–30/06/2026.")


def test_a_cut_off_picks_the_rows_that_pass_it(bot):
    from app.ask.assistant import Form

    # h04: "có cái nào dưới 7 ngày ko" — none, and the closest row is named.
    base = dict(metric="days_of_cover", period="yesterday", filters={"region": "Central"}, by="sku")
    a = bot.ask(
        "có cái nào dưới 7 ngày ko",
        form=Form(**base, cutoff={"on": "value", "op": "below", "value": 7}),
    )
    assert a["text"].endswith(
        "Dưới 7 ngày: không có sản phẩm nào (thấp nhất: Milo hộp 180 ml ít đường, 7,90 ngày)."
    )
    b = bot.ask(
        "cái nào dưới 8,5 ngày",
        form=Form(**base, cutoff={"on": "value", "op": "below", "value": 8.5}),
    )
    assert (
        "Dưới 8,5 ngày: 4 sản phẩm: Milo bột gói 22 g (8,40 ngày), Milo hộp 110 ml (8,48 ngày), "
        "Milo hộp 180 ml (8,32 ngày), Milo hộp 180 ml ít đường (7,90 ngày)"
    ) in b["text"]
    form = Form(
        metric="sales",
        period="2026-10",
        compare="previous",
        by="region",
        cutoff={"on": "fall", "value": 5},
    )
    c = bot.ask("vùng nào giảm hơn 5% so tháng trước", form=form)
    assert c["text"].endswith(
        "Giảm hơn 5% so với kỳ trước: không có vùng nào (giảm nhiều nhất: Miền Tây, -3,3%)."
    )


def test_a_filter_listing_every_member_of_the_breakdown_is_dropped():
    from app.ask.assistant import Form, tidy

    # h02: share has TT and MT only, so "MT vs TT theo kênh" is just "theo kênh".
    f = tidy(
        Form(
            metric="value_share",
            filters={"channel": ["MT", "TT"], "region": "NorthAll"},
            by="channel",
        )
    )
    assert f.filters == {"region": "NorthAll"} and f.by == "channel"
    f = tidy(Form(metric="sales", filters={"channel": ["MT", "TT"]}, by="channel"))
    assert f.filters == {"channel": ["MT", "TT"]}  # two of four channels: still a filter


def test_so_voi_thang_truoc_changes_the_comparison_not_the_period(bot):
    from app.ask.assistant import Form

    a = bot.ask(
        "cho chị doanh số tháng 10 theo vùng",
        form=Form(metric="sales", period="2026-10", by="region"),
    )
    # q23 as the model filled it once: September as the period as well as the comparison.
    b = bot.ask(
        "so với tháng trước?",
        a["conversation_id"],
        Form(follow_up=True, period="2026-09", compare="previous", by="region"),
    )
    assert b["understood"]["changed"] == ["compare"]
    assert b["text"].startswith("Doanh số, Tháng 10/2026:")
    c = bot.ask("còn tháng 8?", a["conversation_id"], Form(follow_up=True, period="2026-08"))
    assert "Tháng 8/2026" in c["text"]  # a period on its own is still a new period


def test_the_scorer_calls_a_miss_a_harness_gap_only_when_the_right_form_misses_too():
    """The scorer replays every question with its expected form and no model. Only the
    known bugs and the questions Ask cannot answer yet may miss on that replay, so a
    "harness gap" in a report is a real one."""
    from scripts.eval_ask import HARNESS_GAP, MODEL_MISREAD, cause, replay

    replayed = replay(ITEMS)
    missed = {k for k, v in replayed.items() if v}
    allowed = set(KNOWN_BUGS) | {q["id"] for q in ITEMS if "unsupported" in q["expected"]}
    assert missed <= allowed
    assert set(KNOWN_BUGS) <= missed  # when a known bug is fixed, drop it from KNOWN_BUGS
    e = {"kind": "answer"}
    assert cause(e, [], []) == ""
    assert cause(e, ["metric: ..."], []) == MODEL_MISREAD
    assert cause(e, ["metric: ..."], ["metric: ..."]) == HARNESS_GAP


def test_the_scorer_tells_a_wrong_number_from_a_safe_miss():
    from scripts.eval_ask import SAFE_MISS, WRONG_SHOWN, effect

    shown = {"result": {"lookups": [{}]}}
    none = {"result": {"lookups": []}}
    assert effect([], {"status": "answered"}, shown) == ""
    assert effect(["period: ..."], {"status": "answered"}, shown) == WRONG_SHOWN
    asked = {"status": "answered", "clarify": {"ask_for": ["period"]}}
    assert effect(["status: ..."], asked, shown) == SAFE_MISS
    assert effect(["refusal: ..."], {"status": "refused"}, none) == SAFE_MISS


def test_a_breakdown_by_week_is_said_to_be_missing_not_dropped(bot):
    """h11: "theo tuần" cannot be given yet; Ask says so before the whole-period number."""
    from app.ask.assistant import Form

    form = Form(
        metric="net_price",
        date_from="2026-10-12",
        date_to="2026-11-08",
        filters={"channel": "MT", "sku": "PWD-BAG285"},
    )
    a = bot.ask("giá TB bột bịch 285 MT, tuần 12/10 tới 8/11, theo tuần nha", form=form)
    assert a["text"].startswith("Mình chưa tách được theo từng tuần, nên đây là số của cả kỳ. ")
    b = bot.ask("giá TB bột bịch 285 MT, tuần 12/10 tới 8/11", form=form)
    assert "chưa tách được" not in b["text"]


def test_a_number_read_on_one_day_with_no_time_is_the_latest_day(bot):
    """q06 rule (Bảo, 16/11): stock, days of stock and distribution asked with no time are
    the latest day, and the answer says so. Other numbers still ask which period."""
    from app.ask.assistant import Form

    form = Form(metric="numeric_distribution", filters={"channel": "TT", "sku": "RTD-180LS"})
    a = bot.ask("hộp 180 ít đường TT bây h có mặt ở bn % điểm bán", form=form)
    assert a["text"].startswith("Mình lấy ngày mới nhất có số liệu. ")
    assert "15/11/2026" in a["text"]
    b = bot.ask("doanh số miền tây", form=Form(metric="sales", filters={"region": "Mekong"}))
    assert b["text"].endswith("Bạn muốn xem kỳ nào?")


def test_a_province_in_the_question_is_refused_whatever_the_model_read(bot):
    """h19: the data stops at regions. A named province or city is refused by code, even
    when the model filled in an answer form."""
    from app.ask.assistant import Form, place_named

    form = Form(metric="sales", period="last_week", filters={"sku": "RTD-180"})
    a = bot.ask("sales hop 180 o Can Tho tuan roi sao a, NPP ben do bao ban cham", form=form)
    assert a["status"] == "refused" and a["refusal"]["kind"] == "finer_than_data"
    assert place_named("doanh số Miền Tây tuần rồi") is None
    assert place_named("share TT Hà Nội T9") is None  # Hà Nội is a region of the data
    assert place_named("đà nẵng tháng 10") == "Đà Nẵng"


def test_several_brands_are_one_row_each_never_added_up(bot):
    """Found 16/11 on h15: "milo vs đối thủ B" showed Milo's and B's share added up."""
    from app.ask.assistant import Form

    one = dict(metric="value_share", period="2026-09", filters={"channel": "TT", "region": "HCMC"})
    milo = bot.ask("x", form=Form(**one))
    both = Form(**{**one, "filters": {**one["filters"], "brand": ["Milo", "Competitor B"]}})
    a = bot.ask("thị phần milo vs đối thủ B TT HCM T9", form=both)
    assert a["table"]["rows"] and {r[0] for r in a["table"]["rows"]} == {"Milo", "Đối thủ B"}
    milo_row = next(r for r in a["table"]["rows"] if r[0] == "Milo")
    assert f"{milo_row[1]:.1f}".replace(".", ",") + "%" in milo["text"]


def test_rows_needed_twice_ask_to_pick_one_of_the_named(bot):
    """h15: a share for "miền Nam" over Q3 for two brands cannot be shown at once. Ask has
    the user pick one of what the question named, never a dimension it did not name."""
    from app.ask.assistant import Form

    form = Form(
        metric="volume_share",
        period="2026-Q3",
        filters={"channel": "TT", "region": "South", "segment": "Powder", "brand": ["Milo"]},
    )
    a = bot.ask("vol share milo TT miền nam bột Q3", form=form)
    assert a["clarify"] == {"ask_for": ["region"]}
    assert sorted(a["suggestions"]) == ["Miền Tây", "TP.HCM", "Đông Nam Bộ"]
    form.filters = {**form.filters, "region": "HCMC", "brand": ["Milo", "Competitor B"]}
    b = bot.ask("vol share milo vs B TT HCM bột Q3", form=form)
    assert b["clarify"] == {"ask_for": ["brand"]}
    assert sorted(b["suggestions"]) == ["Milo", "Đối thủ B"]


def test_a_region_channel_or_product_the_question_names_must_be_filtered(bot):
    """If the model drops or changes what the question names, Ask confirms instead of
    showing a number for something else."""
    from app.ask.assistant import Form, members_said

    dropped = Form(metric="sales", period="last_week", filters={"region": "Mekong"})
    a = bot.ask("doanh số Milo MT miền Tây tuần rồi", form=dropped)
    assert a["clarify"] and a["text"].startswith("Câu hỏi nhắc tới Kênh hiện đại")
    assert "Doanh số Miền Tây Kênh hiện đại" in a["suggestions"][0]
    changed = Form(metric="sales", period="last_week", filters={"region": "Hanoi"})
    b = bot.ask("doanh số miền tây tuần rồi", form=changed)
    assert b["text"].startswith("Câu hỏi nhắc tới Miền Tây")
    right = Form(metric="sales", period="last_week", filters={"region": "Mekong"})
    assert not bot.ask("doanh số miền tây tuần rồi", form=right).get("clarify")
    # No false alarms: accents kept, a typed-plain "day", sizes written with units.
    assert members_said("sản lượng tháng 9 cho anh") == {}
    assert members_said("OOH HN lon 240 ROS 3 thang gan day") == {
        "channel": {"OOH"},
        "region": {"Hanoi"},
        "sku": {"RTD-CAN240"},
    }
    assert members_said("số ngày tồn kho bột lon 400g")["sku"] == {"PWD-TIN400"}
    assert members_said("ROS bot goi 22g mien bac ngoai HN")["region"] == {"North"}


def test_ask_still_answers_when_rows_were_left_out_and_says_so(bot):
    from app.ask.assistant import Form

    form = Form(metric="sales", period="last_week", filters={"region": "HCMC"})
    a = bot.ask("doanh số HCMC tuần trước", form=form)
    assert a["status"] == "answered"
    assert "Số liệu đã loại NPP-HCMC-01 (TP.HCM, Kênh truyền thống)" in a["text"]
    assert a["notes"] and a["notes"][0] in a["text"]
    b = bot.ask("how much did HCMC sell last week", form=form)
    assert b["lang"] == "en" and b["status"] == "answered"
    assert "sell-out data is missing on 14–15 Nov 2026." in b["text"]


def test_ask_refuses_when_most_of_the_figure_is_left_out_and_says_why(bot):
    from app.ask.assistant import Form

    # NPP-HCMC-01 usually makes more than half of HCMC TT: without it, no figure is given.
    form = Form(metric="sales", period="last_week", filters={"region": "HCMC", "channel": "TT"})
    a = bot.ask("doanh số TT HCMC tuần trước", form=form)
    assert a["status"] == "refused" and a["refusal"]["kind"] == "too_much_left_out"
    assert "NPP-HCMC-01" in a["text"] and "%" in a["text"]
    assert a["refusal"]["suggestions"]


def test_two_metrics_say_what_was_left_out_once(bot):
    from app.ask.assistant import Form

    form = Form(metric=["sales", "volume"], period="last_week", filters={"region": "HCMC"})
    a = bot.ask("doanh số và sản lượng HCMC tuần trước", form=form)
    assert a["text"].count("Số liệu đã loại NPP-HCMC-01") == 1


def test_the_second_comparison_says_what_it_left_out_once(bot):
    from app.ask.assistant import Form

    # 17-23 Aug: NPP-Hanoi-02 sent no sales 20/07-15/08 (Q5), so only the week before holds
    # bad days. Whichever comparison reads it leaves the distributor out, and the answer says so.
    form = Form(
        kind="why", metric="sales", date_from="2026-08-17", date_to="2026-08-23",
        filters={"region": "Hanoi"}, claimed="down",
    )  # fmt: skip
    a = bot.ask("sao sales Hà Nội tuần 17-23/8 tụt", form=form)
    assert a["status"] == "answered" and len(a["table"]["columns"]) == 8
    assert a["text"].count("Số liệu đã loại NPP-Hanoi-02") == 1
