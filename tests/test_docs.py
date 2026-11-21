"""Search over the company documents (app/ask/docs.py): how a document is cut into sections,
and which sections a question finds. No model and no data files are needed."""

import pytest

from app.ask import docs


def titles(question: str) -> list[str]:
    return [h.section.title for h in docs.search(question)]


def test_a_document_is_cut_by_its_headings(tmp_path):
    p = tmp_path / "so-tay.md"
    p.write_text(
        "TÀI LIỆU GIẢ LẬP CHO DEMO\n\n# Sổ tay\n\nMở đầu.\n\n## Phần A\n\n### Mục 1\n\nMột.\n\n"
        "### Mục 2\n\nHai.\n\n## Phần B\n\nBa.\n",
        encoding="utf-8",
    )
    got = [(s.document, s.path, s.title, s.text) for s in docs.read_sections(p)]
    assert got == [
        ("Sổ tay", (), "Sổ tay", "Mở đầu."),  # the opening lines, without the banner
        ("Sổ tay", ("Phần A",), "Mục 1", "Một."),
        ("Sổ tay", ("Phần A",), "Mục 2", "Hai."),
        ("Sổ tay", (), "Phần B", "Ba."),  # "Phần A" has no text of its own: no section
    ]


def test_every_section_of_kb_keeps_its_document_and_text():
    all_sections = docs.sections()
    assert {s.file for s in all_sections} == {"dinh-nghia-chi-so.md", "lich-khuyen-mai-2026.md"}
    assert all(s.text and "GIẢ LẬP CHO DEMO" not in s.text for s in all_sections)
    ros = next(s for s in all_sections if s.title == "Sản lượng mỗi lượt điểm bán")
    assert ros.document == "Định nghĩa chỉ số"
    assert ros.text.startswith("Sản lượng chia cho lượt điểm bán có mua hàng")


@pytest.mark.parametrize(
    ("question", "first"),
    [
        # Another name from the metric list finds the section that never writes it (q32).
        ("ROS tính sao vậy em, chia cho điểm bán hoạt động hả", "Sản lượng mỗi lượt điểm bán"),
        ("penetration là gì", "Tỷ lệ hộ mua"),
        ("sell-in khác gì doanh số", "Doanh số bán vào nhà phân phối (sell-in)"),
        ("thị phần tính thế nào", "Thị phần"),
        ("số ngày tồn kho tính như thế nào", "Số ngày tồn kho"),  # not "Tồn kho nhà phân phối"
        ("miền nam gồm những vùng nào", "Quy ước chung"),
        ("tháng 6 có khuyến mãi gì", "Tháng 6/2026"),
        ("khuyến mãi tháng 3 trên sàn", "Tháng 3/2026"),
        # Typed without accents.
        ("do phu la gi", "Độ phủ điểm bán"),
        ("thang 10 co khuyen mai gi cho sua bot kenh MT", "Tháng 10/2026"),
        # Said aloud, as speech to text writes it: the year as "năm 2026", the month as
        # a word (19/11, voice). The heading written in full wins over the region words.
        ("Chương trình khuyến mãi Milo tháng 11 năm 2026 là gì?", "Tháng 11/2026"),
        ("khuyến mãi tháng mười một năm 2026", "Tháng 11/2026"),
        ("khuyen mai thang muoi mot nam 2026", "Tháng 11/2026"),
        ("khuyến mãi tháng 3 năm 2026 ở miền Bắc", "Tháng 3/2026"),
        ("tháng năm có khuyến mãi gì", "Tháng 5/2026"),
        # q29: the calendar has no December; its opening lines say where it ends.
        ("tháng 12 có chương trình khuyến mãi nào cho kênh MT ko em", "Lịch khuyến mãi Milo 2026"),
    ],
)
def test_a_question_finds_its_section_first(question, first):
    assert titles(question)[0] == first


@pytest.mark.parametrize(
    "question",
    [
        "hôm nay thời tiết thế nào",
        "giá cổ phiếu Nestlé hôm nay",
        "ngân sách marketing năm 2026 là bao nhiêu",  # the brand plan is not written
        "ai phụ trách vùng Miền Tây",  # nor the region list
        "em ơi",
        "",
    ],
)
def test_a_question_no_document_covers_finds_nothing(question):
    assert docs.search(question) == []


def test_no_more_sections_than_the_setting_and_best_first():
    hits = docs.search("khuyến mãi kênh hiện đại sữa bột")
    assert 1 <= len(hits) <= 3
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)
    assert len(docs.search("khuyến mãi kênh hiện đại sữa bột", limit=1)) == 1


def test_a_name_with_accents_is_not_read_into_words_typed_without():
    # "san luong" is "sản lượng", not "sàn" (eCommerce).
    hits = docs.search("san luong la gi")
    assert hits and hits[0].section.title.startswith("Sản lượng")


@pytest.mark.parametrize(
    ("said", "written"),
    [
        ("khuyến mãi tháng 11 năm 2026", "khuyến mãi tháng 11/2026"),
        ("Tháng 11, năm 2026 có gì", "Tháng 11/2026 có gì"),
        ("tháng mười một năm 2026", "tháng 11/2026"),
        ("tháng mười có gì", "tháng 10 có gì"),
        ("tháng hai năm 2026", "tháng 2/2026"),
        ("tháng năm 2026", "tháng 5 2026"),  # May: no number before "năm"
        ("thang tu nam 2026", "thang 4/2026"),
        ("ngân sách năm 2026", "ngân sách năm 2026"),  # no month, unchanged
    ],
)
def test_a_month_said_aloud_is_written_as_the_documents_write_it(said, written):
    assert docs.written_dates(said) == written
