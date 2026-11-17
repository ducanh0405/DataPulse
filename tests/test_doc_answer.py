"""Answers from the company documents (app/ask/doc_answer.py): the best section quoted word
for word with its document named, a table kept as written, and "not found" said."""

import json

import pytest

from app.ask import docs
from app.ask.doc_answer import document_answer, split_table
from tests.test_tools import RAW

needs_data = pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="no data/raw")


def section(title: str) -> docs.Section:
    return next(s for s in docs.sections() if s.title == title)


def test_the_best_section_is_quoted_word_for_word_and_named():
    a = document_answer("ROS tính sao vậy em, chia cho điểm bán hoạt động hả")  # q32
    wanted = section("Sản lượng mỗi lượt điểm bán")
    assert a["status"] == "answered" and a["table"] is None
    assert wanted.text in a["text"]
    assert a["text"].startswith(
        'Theo tài liệu "Định nghĩa chỉ số", mục "Sản lượng mỗi lượt điểm bán" (tài liệu giả lập):'
    )
    assert a["sources"] == [
        {
            "kind": "doc",
            "name": "dinh-nghia-chi-so.md",
            "detail": "Định nghĩa chỉ số › Sản lượng mỗi lượt điểm bán",
        }
    ]


def test_other_sections_are_named_not_quoted():
    a = document_answer("khuyến mãi tháng 3 trên sàn")
    assert 'mục "Tháng 3/2026"' in a["text"].splitlines()[0]
    assert a["text"].splitlines()[-1].startswith("Xem thêm: mục ")
    assert len(a["sources"]) == 1  # the source is what was quoted


def test_a_table_stays_as_the_document_writes_it():
    a = document_answer("tháng 6 có khuyến mãi gì")
    wanted = section("Tháng 6/2026")
    assert a["table"]["columns"][:3] == ["Mã", "Từ ngày", "Đến ngày"]
    assert len(a["table"]["rows"]) == wanted.text.count("| P")
    for row in a["table"]["rows"]:
        assert "| " + " | ".join(row) + " |" in wanted.text
    assert "|" not in a["text"]


def test_the_calendar_says_where_it_ends_for_a_month_it_does_not_have():
    a = document_answer("tháng 12 có chương trình khuyến mãi nào cho kênh MT ko em")  # q29
    assert "Sau ngày đó chưa có chương trình nào trong lịch." in a["text"]
    assert a["sources"][0]["name"] == "lich-khuyen-mai-2026.md"


def test_split_table_leaves_text_without_a_table_alone():
    assert split_table("Một dòng.\n- hai") == ("Một dòng.\n- hai", None)
    prose, table = split_table("Ghi chú.\n\n| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |")
    assert prose == "Ghi chú."
    assert table == {"columns": ["A", "B"], "rows": [["1", "2"], ["3", "4"]]}


def test_nothing_found_gives_none():
    assert document_answer("ngân sách marketing năm 2026 là bao nhiêu") is None


@needs_data
def test_ask_says_it_found_nothing_and_names_the_documents_it_has(tmp_path):
    from app.ask.assistant import Assistant, Form

    bot = Assistant(log_dir=tmp_path)
    a = bot.ask("ngân sách marketing năm 2026 là bao nhiêu", form=Form(kind="document"))
    assert a["status"] == "refused" and a["refusal"]["kind"] == "no_document"
    assert "Định nghĩa chỉ số, Lịch khuyến mãi Milo 2026" in a["text"]
    assert a["refusal"]["suggestions"] and a["sources"] == []


@needs_data
def test_the_audit_log_keeps_the_document_and_section(tmp_path):
    from app.ask.assistant import Assistant, Form

    bot = Assistant(log_dir=tmp_path)
    bot.ask("thị phần tính thế nào", form=Form(kind="document"))
    record = json.loads(next(tmp_path.glob("*.jsonl")).read_text(encoding="utf-8").splitlines()[-1])
    assert record["result"]["sources"][0]["detail"] == "Định nghĩa chỉ số › Thị phần"


def test_the_model_is_never_offered_the_not_found_refusal():
    from datetime import date

    from app.ask.understand import instructions, schema

    assert "no_document" not in json.dumps(schema(date(2026, 11, 12)))
    assert "no_document" not in instructions(date(2026, 11, 12))
