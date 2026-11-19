"""Which language a question is in (app/ask/language.py): plain code, no model."""

from pathlib import Path

import pytest
import yaml

from app.ask import language
from tests.test_tools import RAW

EVAL = Path(__file__).resolve().parent / "eval"
VIETNAMESE = [
    q["text"]
    for name in ("ask_questions", "holdout_questions", "document_questions")
    for q in yaml.safe_load((EVAL / f"{name}.yaml").read_text(encoding="utf-8"))
]


ENGLISH = [
    q["text"] for q in yaml.safe_load((EVAL / "english_questions.yaml").read_text(encoding="utf-8"))
]


@pytest.mark.parametrize("text", VIETNAMESE)
def test_every_vietnamese_test_question_is_vietnamese(text):
    assert language.detect(text) == "vi"


@pytest.mark.parametrize("text", ENGLISH)
def test_every_english_test_question_is_english(text):
    # e01, e03, e04 and e08 were answered in Vietnamese at the honest score (16/11): a
    # Vietnamese name ("Mien Tay", "bột 285g", "Ha Noi", "hop 180 giam duong") counted as
    # Vietnamese, or nothing counted at all ("wk45").
    assert language.detect(text) == "en"


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("sales Miền Tây last week", "en"),  # a name with accents is still only a name
        ("doanh số Mien Tay tuan truoc", "vi"),  # the Vietnamese around the name decides
        ("Hà Nội?", None),  # a name alone says nothing: the conversation's language stays
    ],
)
def test_names_of_places_and_products_say_nothing_about_the_language(text, lang):
    assert language.detect(text) == lang


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("What were Milo sales last week in HCMC?", "en"),
        ("How is ROS calculated?", "en"),
        ("why did sales drop in Hanoi", "en"),
        ("And for the Mekong Delta?", "en"),
        # English jargon inside a Vietnamese sentence stays Vietnamese.
        ("share value T9 MT vs TT theo kênh", "vi"),
        ("doanh so MT tuan truoc", "vi"),  # typed without accents
        ("sales last week so voi cung ky", "vi"),  # both: Vietnamese wins
        # Jargon, codes and numbers alone say nothing.
        ("Q3?", None),
        ("MT?", None),
        ("sales MT vs TT", None),
        ("top 3 SKU", None),
        ("", None),
    ],
)
def test_detect(text, lang):
    assert language.detect(text) == lang


def test_too_short_keeps_the_conversation_then_the_default():
    assert language.language_of("Q3?", previous="en") == "en"
    assert language.language_of("Q3?", previous="vi") == "vi"
    assert language.language_of("Q3?") == language.default() == "vi"
    assert language.language_of("doanh số Q3?", previous="en") == "vi"  # the text decides


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("answer in English please", "en"),
        ("trả lời bằng tiếng Anh nhé", "en"),  # a Vietnamese sentence asking for English
        ("tra loi tieng Viet", "vi"),
        ("please reply in Vietnamese", "vi"),  # an English sentence asking for Vietnamese
        ("doanh số tuần trước", None),
    ],
)
def test_a_request_to_switch_wins_over_the_text(text, lang):
    assert language.switch_asked(text) == lang
    if lang:
        assert language.language_of(text, previous="vi" if lang == "en" else "en") == lang


def test_no_vietnamese_word_in_the_list_is_also_in_the_english_list():
    words = yaml.safe_load(language.WORDS_FILE.read_text(encoding="utf-8"))
    assert not set(words["vietnamese_plain"]) & set(words["english"])


@pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="no data/raw")
def test_ask_keeps_the_language_with_the_conversation_and_logs_it(tmp_path):
    import json

    from app.ask.assistant import Assistant, Form

    bot = Assistant(log_dir=tmp_path)
    form = Form(kind="document")  # skips the model
    a = bot.ask("How is ROS calculated?", form=form)
    assert a["lang"] == "en"
    b = bot.ask("ROS?", a["conversation_id"], form=form)  # too short: the conversation's
    assert b["lang"] == "en"
    c = bot.ask("ROS tính sao", a["conversation_id"], form=form)
    assert c["lang"] == "vi"
    assert bot.ask("ROS?", form=form)["lang"] == "vi"  # a new conversation: the default
    records = [
        json.loads(x) for x in next(tmp_path.glob("*.jsonl")).read_text("utf-8").splitlines()
    ]
    assert [r["params"]["lang"] for r in records] == ["en", "en", "vi", "vi"]
