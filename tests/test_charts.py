"""Chart rules: `waterfall`. (`number`, `bar_h` and `line` are checked in test_answer.py.)"""

from app.share import charts


def test_the_contract_example_is_built_exactly():
    c = charts.waterfall(
        "Vì sao độ phủ giảm",
        "điểm bán",
        "Mức nền",
        100,
        [("NPP-CT-01", -30), ("NPP khác", -3), ("SKU khác", -2)],
        "Thực tế",
        "Tổng",
        "Thay đổi",
    )
    assert c == {
        "type": "waterfall",
        "title": "Vì sao độ phủ giảm",
        "unit": "điểm bán",
        "categories": ["Mức nền", "NPP-CT-01", "NPP khác", "SKU khác", "Thực tế"],
        "series": [
            {"name": "Tổng", "values": [100, None, None, None, 65], "role": "total"},
            {"name": "Thay đổi", "values": [None, -30, -3, -2, None], "role": "delta"},
        ],
    }


def test_no_steps_ends_where_it_started():
    c = charts.waterfall("x", "u", "Start", 40, [], "End", "Total", "Change")
    assert c["categories"] == ["Start", "End"]
    assert c["series"][0]["values"] == [40, 40]
    assert c["series"][1]["values"] == [None, None]


def test_a_rise_ends_above_the_start():
    c = charts.waterfall("x", "u", "Start", 10, [("a", 4), ("b", 1)], "End", "Total", "Change")
    assert c["series"][0]["values"] == [10, None, None, 15]
