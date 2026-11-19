"""What is read aloud: the answer's text made short and speakable (voice, step V1).

Built from the final `text` of an answer, after every check has rewritten it, so the voice
never says something the screen does not. It adds nothing and computes nothing: it keeps the
first sentences, leaves the data notes on screen (one short pointer instead), drops tables
and document lists, and writes dates, units, codes and long numbers the way a voice says
them. A number is only ever shortened (1.062,03 -> 1.062), never changed.

In the language being written (wording.use), like every sentence of an answer.
"""

from __future__ import annotations

import re
import unicodedata

from app.share.wording import lang, say

MAX_SENTENCES = 3
MAX_CHARS = 300  # about 20 seconds of speech; the screen holds the rest

MONTHS_EN = {
    "Jan": "January", "Feb": "February", "Mar": "March", "Apr": "April", "May": "May",
    "Jun": "June", "Jul": "July", "Aug": "August", "Sep": "September", "Oct": "October",
    "Nov": "November", "Dec": "December",
}  # fmt: skip
_MON = "|".join(MONTHS_EN)


def aloud(answer: dict) -> str:
    """The spoken version of `answer` (an Ask answer as returned to the client)."""
    notes = [n for n in answer.get("notes") or [] if n]
    text = answer.get("text") or ""
    for n in notes:
        text = text.replace(n, " ")
    text = _first_paragraph(text)
    sentences: list[str] = []
    for s in _sentences(text)[:MAX_SENTENCES]:
        if sentences and len(" ".join([*sentences, s])) > MAX_CHARS:
            break
        sentences.append(s)
    if notes:
        sentences.append(
            say("Có ghi chú về dữ liệu trên màn hình.", "There is a data note on screen.")
        )
    if lang() == "en":  # the English voice cannot read Vietnamese (documents are Vietnamese)
        sentences = list(dict.fromkeys(
            "Part of this answer is in Vietnamese; it is on screen." if _vietnamese(s) else s
            for s in sentences
        ))  # fmt: skip
    spoken = " ".join(sentences).replace("`", "")  # code marks in a quoted document
    spoken = _vi(spoken) if lang() == "vi" else _en(spoken)
    return re.sub(r"\s+", " ", spoken).strip()


def _vietnamese(text: str) -> bool:
    """Whether `text` holds Vietnamese letters (an accent or "đ")."""
    plain = unicodedata.normalize("NFD", text.lower())
    return "đ" in plain or any(unicodedata.category(c) == "Mn" for c in plain)


def _first_paragraph(text: str) -> str:
    """The prose before any table, list or "see also" line of a document answer."""
    lines = [ln.strip() for ln in text.splitlines()]
    kept = []
    for ln in lines:
        if not ln:
            continue
        if ln.startswith(("|", "-", "*", "#")) or ln.startswith(("Xem thêm", "See also")):
            break
        kept.append(ln)
    out = " ".join(kept)
    return out.replace("bảng ở bên dưới", "bảng trên màn hình").replace(
        "the table is below", "the table is on screen"
    )


def _sentences(text: str) -> list[str]:
    """Split after ". ", "? " or "! " only when a capital letter follows: "TP.HCM",
    "1.062,03" and "Tuần 46/2026" stay whole."""
    out, start = [], 0
    for m in re.finditer(r"[.!?]\s+", text):
        nxt = text[m.end() : m.end() + 1]
        if nxt.isupper() or nxt in '"“(':
            out.append(text[start : m.end()].strip())
            start = m.end()
    tail = text[start:].strip()
    return [s for s in [*out, tail] if s]


def _short_number(m: re.Match, dec: str) -> str:
    """ "1.062,03" -> "1.062" and "1.041,73" -> "1.042" (vi); "1,062.03" -> "1,062" (en):
    with three digits or more before the decimal sign, the number is rounded to a whole one.
    Smaller numbers are said as shown."""
    whole, frac = m.group(1), m.group(2)
    digits = re.sub(r"\D", "", whole)
    if len(digits) < 3:
        return f"{whole}{dec}{frac}"
    n = round(float(f"{digits}.{frac}"))
    sep = "." if dec == "," else ","
    return f"{n:,}".replace(",", sep)


def _codes(text: str, word: str) -> str:
    """ "NPP-HCMC-01" -> "nhà phân phối HCMC 01"."""
    return re.sub(r"\bNPP-([A-Za-z]+)-(\d+)\b", rf"{word} \1 \2", text)


def _vi(s: str) -> str:
    # A week or month label says its dates in brackets: the voice keeps the label only.
    s = re.sub(r"(Tuần \d+/\d{4}|Tháng \d+/\d{4}|Quý \d/\d{4}|Năm \d{4}) \([^)]*\)", r"\1", s)
    s = re.sub(
        r"\b(Tuần|Tháng|Quý) (\d+)/(\d{4})\b", lambda m: f"{m[1].lower()} {m[2]} năm {m[3]}", s
    )
    # 09/11–15/11/2026, 17/08–06/09/2026, 14–15/11/2026, 13/11/2026, 13/11
    s = re.sub(
        r"\b(\d{1,2})/(\d{1,2})–(\d{1,2})/(\d{1,2})/(\d{4})\b",
        lambda m: (
            f"{int(m[1])} đến {int(m[3])} tháng {int(m[4])} năm {m[5]}"
            if m[2] == m[4]
            else f"{int(m[1])} tháng {int(m[2])} đến {int(m[3])} tháng {int(m[4])} năm {m[5]}"
        ),
        s,
    )
    s = re.sub(
        r"\b(\d{1,2})–(\d{1,2})/(\d{1,2})/(\d{4})\b",
        lambda m: f"{int(m[1])} đến {int(m[2])} tháng {int(m[3])} năm {m[4]}",
        s,
    )
    s = re.sub(
        r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b",
        lambda m: f"{int(m[1])} tháng {int(m[2])} năm {m[3]}",
        s,
    )
    s = re.sub(r"\b(\d{1,2})/(\d{1,2})\b", lambda m: f"{int(m[1])} tháng {int(m[2])}", s)
    s = re.sub(r"(\d[\d.]*),(\d+)", lambda m: _short_number(m, ","), s)
    s = _codes(s, "nhà phân phối")
    s = s.replace("TP.HCM", "Thành phố Hồ Chí Minh")
    s = s.replace("%", " phần trăm").replace(" / ", " trên ")
    s = re.sub(r"(\d) ?ml\b", r"\1 mi li lít", s)
    s = re.sub(r"(\d) ?g\b", r"\1 gam", s)
    s = s.replace("–", " đến ")
    return s.replace('"', "").replace("“", "").replace("”", "")


def _en(s: str) -> str:
    s = re.sub(rf"(Week \d+ \d{{4}}|(?:{_MON}) \d{{4}}|Q\d \d{{4}}) \([^)]*\)", r"\1", s)
    s = re.sub(r"\bWeek (\d+) (\d{4})\b", r"week \1 of \2", s)
    # 9 Nov–15 Nov 2026, 17 Aug–6 Sep 2026, 14–15 Nov 2026, 13 Nov 2026
    s = re.sub(
        rf"\b(\d{{1,2}}) ({_MON})–(\d{{1,2}}) ({_MON})( \d{{4}})?",
        lambda m: (
            f"{m[1]} to {m[3]} {MONTHS_EN[m[4]]}{m[5] or ''}"
            if m[2] == m[4]
            else f"{m[1]} {MONTHS_EN[m[2]]} to {m[3]} {MONTHS_EN[m[4]]}{m[5] or ''}"
        ),
        s,
    )
    s = re.sub(
        rf"\b(\d{{1,2}})–(\d{{1,2}}) ({_MON})\b", lambda m: f"{m[1]} to {m[2]} {MONTHS_EN[m[3]]}", s
    )
    s = re.sub(rf"\b(\d{{1,2}}) ({_MON})\b", lambda m: f"{m[1]} {MONTHS_EN[m[2]]}", s)
    s = re.sub(rf"\b({_MON}) (\d{{4}})\b", lambda m: f"{MONTHS_EN[m[1]]} {m[2]}", s)
    s = re.sub(r"(\d[\d,]*)\.(\d+)", lambda m: _short_number(m, "."), s)
    s = _codes(s, "distributor")
    s = s.replace("%", " percent").replace("VND / unit", "dong per unit").replace(" VND", " dong")
    s = s.replace(" / ", " per ")
    s = s.replace(" vs ", " compared with ")
    s = re.sub(r"(\d) ?ml\b", r"\1 milliliters", s)
    s = re.sub(r"(\d) ?g\b", r"\1 grams", s)
    s = s.replace("–", " to ")
    return s.replace('"', "").replace("“", "").replace("”", "")
