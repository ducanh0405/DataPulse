"""The safety net for answers in two languages (plan-english step E2).

`golden/answers_vi.json` holds the Vietnamese answer to every test question, given the
right form (no model). Every answer must stay the same, character for character, while
English is added. A wanted change to a Vietnamese sentence is made on purpose:
    DATAPULSE_WRITE_GOLDEN=1 uv run pytest tests/test_wording.py
then the diff of the golden file is read before it is committed.
"""

import json
import os
import re
from pathlib import Path

import pytest
import yaml

from tests.test_tools import RAW

HERE = Path(__file__).resolve().parent
GOLDEN = HERE / "golden" / "answers_vi.json"
ITEMS = [
    q
    for name in ("ask_questions", "holdout_questions", "document_questions")
    for q in yaml.safe_load((HERE / "eval" / f"{name}.yaml").read_text(encoding="utf-8"))
]
RUN_KEYS = ("conversation_id", "log_id", "speech")  # differ from run to run

pytestmark = pytest.mark.skipif(
    not (RAW / "sales_daily.csv").exists(),
    reason="data/raw not generated; run: uv run python scripts/gendata.py",
)


def answers_one_by_one(tmp_path, lang: str | None = None):
    """(id, answer) for every test question answered with its expected form, follow-ups
    in the same conversation as the question they follow. `lang` forces the language."""
    from app.ask.assistant import Assistant
    from scripts.eval_ask import expected_form

    bot = Assistant(log_dir=tmp_path)
    conversation: dict[str, str] = {}
    for q in ITEMS:
        cid = conversation.get(q["follows"]) if q["follows"] else None
        if lang and cid is None:  # a new conversation in that language
            cid = f"C-{q['id']}"
            bot.languages[cid] = lang
        text = q["text"] if lang is None else "?"  # "?" is too short to tell: keeps `lang`
        a = bot.ask(text, cid, form=expected_form(q["expected"]))
        conversation[q["id"]] = a["conversation_id"]
        kept = {k: v for k, v in a.items() if k not in RUN_KEYS}
        yield q["id"], kept | {"speech_text": a["speech"]["text"]}


def answers(tmp_path, lang: str | None = None) -> dict[str, dict]:
    return dict(answers_one_by_one(tmp_path, lang))


def test_every_vietnamese_answer_is_unchanged(tmp_path):
    got = json.loads(json.dumps(answers(tmp_path), ensure_ascii=False))
    if os.environ.get("DATAPULSE_WRITE_GOLDEN"):
        GOLDEN.write_text(
            json.dumps(got, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8"
        )
    want = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert got.keys() == want.keys()
    for qid in want:
        assert got[qid] == want[qid], qid


def test_the_english_answer_carries_the_same_numbers(tmp_path, monkeypatch):
    """Every figure written in an answer goes through wording.number. The same question
    answered in English writes the same figures, in the same order, as in Vietnamese."""
    from app.share import wording

    written: list[tuple[float, int]] = []
    plain = wording.number

    def recording(x: float, decimals: int) -> str:
        written.append((round(x, 6), decimals))
        return plain(x, decimals)

    monkeypatch.setattr(wording, "number", recording)
    per_language = {}
    for lang in ("vi", "en"):
        (tmp_path / lang).mkdir()
        figures = {}
        for qid, a in answers_one_by_one(tmp_path / lang, lang):
            rows = a["table"] and [
                [c for c in r if not isinstance(c, str)] for r in a["table"]["rows"]
            ]
            figures[qid] = (list(written), rows, a["status"])  # the cells without the names
            written.clear()
        per_language[lang] = figures
    assert sum(len(f[0]) for f in per_language["vi"].values()) > 100  # the recorder works
    for qid, want in per_language["vi"].items():
        assert per_language["en"][qid] == want, qid


def test_english_answers_write_numbers_and_dates_the_english_way(tmp_path):
    en = answers(tmp_path, lang="en")
    q22 = en["q22"]  # sales by region, October against the year before
    assert q22["lang"] == "en"
    assert "Sales value, Oct 2026: 1,062.03 billion VND." in q22["text"]
    assert "vs same period last year" in q22["text"]
    assert q22["table"]["columns"][:3] == ["Region", "Oct 2026", "Same period last year"]
    assert "Ho Chi Minh City" in q22["chart"]["categories"]
    q01 = en["q01"]
    assert "Week 46 2026 (9 Nov–15 Nov 2026)" in q01["text"]  # no 09/11, which reads as Sep 11
    assert "(synthetic data)" in q01["sources"][0]["detail"]


VIETNAMESE_LETTER = re.compile(
    "[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]", re.IGNORECASE
)


def _strings(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _strings(v, f"{path}.{k}")
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v, f"{path}[]")
    elif isinstance(x, str):
        yield path, x


def test_an_english_answer_has_no_vietnamese_left(tmp_path):
    """Every string of every English answer: text, spoken text, table headings, chart
    labels, sources, suggestions, refusals. The one exception is the titles of the
    company documents, which are Vietnamese documents."""
    from app.ask.doc_answer import document_titles

    for qid, a in answers(tmp_path, lang="en").items():
        for path, s in _strings(a):
            for title in document_titles():
                s = s.replace(title, "")
            assert not VIETNAMESE_LETTER.search(s), (qid, path, s)


def test_what_ask_says_around_an_answer_in_english(tmp_path):
    from app.ask.assistant import Assistant, Form

    en = answers(tmp_path, lang="en")
    assert en["q06"]["text"].startswith("Days of cover needs one region and one product.")
    assert en["q06"]["suggestions"][0] == "Ho Chi Minh City"
    assert en["q09"]["text"].startswith("I have no forecast data")
    assert en["q09"]["refusal"]["suggestions"] == [
        "Trend over the last 8 weeks",
        "Compared with the same period last year",
    ]
    assert en["q12"]["text"].startswith("It depends on the comparison: sales value went down")
    assert "4.0 percent" in en["q01"]["speech_text"]
    assert en["h05"]["suggestions"][0].endswith("last week")  # a question to tap, in English

    bot = Assistant(log_dir=tmp_path)
    a = bot.ask("Sales in MT last week?", form=Form(metric="sales", period="last_week"))
    assert a["lang"] == "en" and a["clarify"] == {"ask_for": ["channel"]}
    assert a["text"] == (
        "The question mentions Modern trade, but I have not filtered on it. "
        "Which channel would you like?"
    )
    b = bot.ask("sales in Can Tho last week", form=Form(metric="sales", period="last_week"))
    assert b["refusal"]["kind"] == "finer_than_data" and b["text"].startswith("The data goes")
    c = bot.ask("thị phần tính thế nào", form=Form(kind="document"))  # Vietnamese stays
    assert c["lang"] == "vi" and c["text"].startswith('Theo tài liệu "Định nghĩa chỉ số"')
    # A language asked for by name stays, also for a question typed in Vietnamese.
    cid = c["conversation_id"]
    assert bot.ask("trả lời bằng tiếng Anh nhé", cid, form=Form(kind="document"))["lang"] == "en"
    d = bot.ask("thị phần tính thế nào", cid, form=Form(kind="document"))
    assert d["lang"] == "en"
    assert d["text"].startswith('From the document "Định nghĩa chỉ số", section "Thị phần"')
    assert "(fictional document, in Vietnamese)" in d["text"]
    assert bot.ask("tra loi tieng Viet", cid, form=Form(kind="document"))["lang"] == "vi"
    assert bot.ask("How is share calculated?", cid, form=Form(kind="document"))["lang"] == "vi"


def test_english_names_in_a_question_are_read_by_the_filter_check():
    from app.ask.assistant import members_said

    said = members_said("sales in the Mekong Delta for modern trade, carton 180")
    assert said == {"region": {"Mekong"}, "channel": {"MT"}, "sku": {"RTD-180"}}
    assert members_said("stock in Hanoi for the 400g tin") == {
        "region": {"Hanoi"},
        "sku": {"PWD-TIN400"},
    }
    assert members_said("share in HCMC, supermarkets, ready to drink") == {
        "region": {"HCMC"},
        "channel": {"MT"},
        "segment": {"RTD"},
    }
    assert members_said("urban vs rural penetration") == {"area": {"Urban 4 cities", "Rural"}}
    assert members_said("sales in the North excluding Hanoi") == {"region": {"North"}}
