"""to_answer: the Answer shape, and that every figure in it is the lookup's figure."""

from datetime import date

import pytest

from tests.test_tools import RAW

pytestmark = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/gendata.py",
)


@pytest.fixture(scope="module")
def store():
    from app.share.store import Store

    return Store()


def ask(store, *args, **kwargs):
    from app.ask.answer import to_answer
    from app.share.tools import query_metric

    lookup = query_metric(*args, store=store, **kwargs)
    return lookup, to_answer(lookup)


# -- number formatting: no data needed ------------------------------------------------


@pytest.mark.parametrize(
    ("value", "unit", "shown"),
    [
        (1_840_000_000, "VND", "1,84 tỷ đồng"),
        (512_340_000, "VND", "512,3 triệu đồng"),
        (7250, "VND", "7.250 đồng"),
        (7012.4, "VND / đơn vị", "7.012 đồng / đơn vị"),
        (57.54, "%", "57,5%"),
        (31.2, "% hộ", "31,2%"),
        (13825, "điểm bán", "13.825 điểm bán"),
        (10.84, "ngày", "10,8 ngày"),
    ],
)
def test_numbers_are_written_the_vietnamese_way(value, unit, shown):
    from app.ask.answer import fmt

    assert fmt(value, unit) == shown


# -- answers ----------------------------------------------------------------------------


def test_single_total_gives_a_number_chart(store):
    from app.ask.answer import fmt, shown_row

    lookup, a = ask(store, "sales", "last_week", filters={"region": "Mekong"})
    t = shown_row(lookup.total, lookup.unit)  # figures as shown, changes worked out from them
    assert a["status"] == "answered" and a["refusal"] is None
    assert a["understood"]["metric"] == {"key": "sales", "label": "Doanh số"}
    assert a["understood"]["period"]["from"] == "2026-11-09"
    assert a["understood"]["period"]["to"] == "2026-11-15"
    assert a["understood"]["filters"] == {"region": "Miền Tây"}
    assert a["understood"]["compare"].startswith("Cùng kỳ năm trước: Tuần 46/2025")
    assert a["chart"]["type"] == "number"
    assert a["chart"]["value"] == t.value_now
    assert a["chart"]["deviation_pct"] == t.change_pct
    # The before value is shown too, in the table and in the sentence.
    assert a["table"]["rows"] == [["Doanh số", t.value_now, t.value_before, t.change, t.change_pct]]
    assert fmt(t.value_now, "VND") in a["text"]
    assert fmt(t.value_before, "VND") in a["text"]
    assert "dữ liệu mô phỏng" in a["sources"][0]["detail"]


def test_per_member_rows_give_bars_largest_first(store):
    lookup, a = ask(store, "sales", "last_week", by="channel")
    chart = a["chart"]
    assert chart["type"] == "bar_h"
    actual = chart["series"][0]["values"]
    assert actual == sorted(actual, reverse=True)
    from app.ask.answer import shown

    assert {shown(r.value_now, lookup.unit) for r in lookup.rows} == set(actual)
    assert chart["series"][1]["role"] == "baseline"
    assert a["table"]["columns"][0] == "Kênh"
    assert a["table"]["rows"][-1][0] == "Tổng"  # channels add up


def test_changes_are_worked_out_from_the_figures_as_shown():
    from app.ask.answer import change_sentence, fmt, shown_row
    from app.share.tools import Row

    # Exact 4,52 -> 4,64 is -2,6%; as shown, 4,52 and 4,64 give the same: 3 digits.
    assert fmt(4.5213, "lần / hộ mua") == "4,52 lần / hộ mua"
    assert fmt(10.94, "ngày") == "10,9 ngày" and fmt(0.4567, "lần / hộ mua") == "0,457 lần / hộ mua"
    assert fmt(5.34e6, "VND") == "5,34 triệu đồng" and fmt(22.25, "%") == "22,2%"
    # h01: exact -4,5%, but 7,58 against 7,93 tỷ is -4,4%, which the reader can check.
    row = Row(None, "Doanh số", 7_575_900_000, 7_931_800_000, -355_900_000, -4.487)
    said = change_sentence(shown_row(row, "VND"), "VND", "kỳ trước")
    assert said == "Giảm 4,4% so với kỳ trước (7,93 tỷ đồng)."


def test_rows_without_a_total_say_why(store):
    _, a = ask(store, "days_of_cover", "last_week", filters={"sku": "RTD-180"})
    assert "không gộp được giữa các vùng" in a["text"]
    # NPP-HCMC-01 sent nothing 14-15/11 (Q1): read on the latest clean day, and said why
    assert "tại ngày 13/11/2026" in a["text"]
    assert "Ngày 14–15/11/2026 thiếu dữ liệu của NPP-HCMC-01 (TP.HCM)" in a["text"]
    assert a["sources"][0]["detail"].startswith("Ngày 13/11/2026; so với 06/11/2026")
    assert all(row[0] != "Tổng" for row in a["table"]["rows"])


def test_a_percent_changes_by_points(store):
    from app.ask.answer import fmt

    lookup, a = ask(store, "value_share", None, filters={"region": "South"})
    t = lookup.total
    # The points are the difference of the two figures as shown, e.g. 61,6 - 60,7 = 0,9.
    now, before = float(f"{t.value_now:.1f}"), float(f"{t.value_before:.1f}")
    points = fmt(abs(round(now - before, 1)), "%")[:-1]
    assert f"{points} điểm phần trăm" in a["text"]
    assert fmt(t.value_now, "%") in a["text"] and fmt(t.value_before, "%") in a["text"]
    assert a["table"]["columns"][3] == "Thay đổi (điểm %)"
    assert a["text"].startswith("Thị phần Milo, Miền Nam")
    # Defaults are shown in "what I understood", not in the sentence.
    assert a["understood"]["filters"]["category_basis"] == "Thức uống lúa mạch và cacao"
    assert "lúa mạch" not in a["text"]


def test_a_percent_that_looks_the_same_is_called_the_same():
    from app.ask.answer import change_sentence
    from app.share.tools import Row

    row = Row(None, "x", 20.14, 20.11, 0.03, 0.15)  # both shown as 20,1%
    assert change_sentence(row, "%", "cùng kỳ năm trước") == "Bằng cùng kỳ năm trước (20,1%)."


def test_latest_month_offers_other_months(store):
    _, a = ask(store, "penetration", None, filters={"area": "Rural"})
    assert "tháng mới nhất đã có số liệu" in a["text"]
    assert a["suggestions"][:2] == [
        "Tỷ lệ hộ mua Nông thôn tháng 8/2026",
        "Tỷ lệ hộ mua Nông thôn tháng 9/2025",
    ]
    assert a["sources"][0]["detail"].startswith("Tính đến Tháng 9/2026")


def test_no_rows_has_no_chart(store):
    _, a = ask(store, "sales", "last_week", filters={"channel": "OOH", "sku": "PWD-SACH22"})
    assert a["chart"] is None
    assert a["text"].startswith("Không có số liệu")


def test_volume_across_products_says_packs_are_mixed(store):
    _, a = ask(store, "volume", "last_week")
    assert "cộng gộp các cỡ bao bì khác nhau" in a["text"]


def test_why_is_suggested_for_sales(store):
    _, a = ask(store, "sales", "last_week", filters={"region": "Mekong"})
    assert any(s.startswith("Vì sao doanh số Miền Tây") for s in a["suggestions"])


def test_audit_holds_the_queries(store):
    from app.ask.answer import audit

    lookup, _ = ask(store, "numeric_distribution", "last_week", filters={"sku": "RTD-180"})
    rec = audit(lookup)
    assert rec["params"]["period"] == ["2026-11-09", "2026-11-15"]
    assert rec["result"]["total"]["value_now"] == lookup.total.value_now
    assert rec["queries"] == lookup.queries and len(rec["queries"]) == 4
    assert date(2026, 11, 13).isoformat() in str(rec["queries"])  # the latest clean day


def test_a_level_on_one_day_names_the_day_once(store):
    _, a = ask(
        store, "distributor_stock", "yesterday", filters={"region": "Mekong", "sku": "RTD-110"}
    )
    assert a["text"].count("15/11/2026") == 1


def test_a_time_axis_gives_a_line_in_time_order():
    from app.share import charts

    c = charts.line("x", "%", [("T8", 3, 2), ("T9", 1, 2)], "Thực tế", "Cùng kỳ")
    assert c["type"] == "line" and c["categories"] == ["T8", "T9"]
    assert c["series"][0]["values"] == [3, 1] and c["series"][1]["role"] == "baseline"


# -- what the gate left out, said in the answer (case Q1) --


def test_the_answer_says_which_distributor_was_left_out_and_why(store):
    from app.share import wording

    vi = (
        "Số liệu đã loại NPP-HCMC-01 (TP.HCM, Kênh truyền thống) do thiếu dữ liệu bán ra "
        "ngày 14–15/11/2026."
    )
    _, a = ask(store, "sales", "last_week", filters={"region": "HCMC"})
    assert a["text"].endswith(vi) and a["notes"] == [vi]
    with wording.use("en"):
        _, a = ask(store, "sales", "last_week", filters={"region": "HCMC"})
    assert a["text"].endswith(
        "The figures leave out NPP-HCMC-01 (Ho Chi Minh City, Traditional trade) because its "
        "sell-out data is missing on 14–15 Nov 2026."
    )


def test_a_clean_answer_has_no_such_sentence(store):
    _, a = ask(store, "sales", "last_week", filters={"region": "Central"})
    assert "loại" not in a["text"]


def test_one_sentence_per_problem_not_per_product(store):
    from app.share.periods import Period

    # Q3: seven products of one distributor, one problem (it spoils units, so volume)
    march = Period(date(2026, 3, 1), date(2026, 3, 31), "month")
    _, a = ask(store, "volume", march, filters={"region": "Southeast"})
    assert a["text"].count("Sản lượng của NPP-Southeast-02") == 1
    assert len(a["notes"]) == 1 and "Milo bột bịch 285 g" in a["notes"][0]
    _, a = ask(store, "sales", march, filters={"region": "Southeast"})
    assert a["notes"] == []  # the value is right: nothing to say
