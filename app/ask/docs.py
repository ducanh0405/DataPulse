"""Search over the company documents in kb/ (work item C7, feature F9).

Each document is cut into sections by its headings; a question gets the few sections
whose words match it best. Plain code: no model call, no outside service, so it gives the
same result whatever model Ask runs on. Matching is on words (BM25), helped by the other
names in app/metrics.yaml ("ROS", "MT"), so a question that uses words neither the
document nor the metric list knows finds nothing. This file is the one place to swap for
a search service (Azure AI Search) when the documents are many.

ALL DOCUMENTS ARE FICTIONAL: each starts with "TÀI LIỆU GIẢ LẬP CHO DEMO".
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from app.share import settings
from app.share.tools import metric_list

K1, B = 1.5, 0.75  # the usual BM25 constants
TITLE_WEIGHT = 3  # a word in a heading counts as three in the text
NAMED_BOOST = 2.0  # the question writes the section's heading in full


@dataclass(frozen=True)
class Section:
    file: str  # "dinh-nghia-chi-so.md"
    document: str  # the document's title: "Định nghĩa chỉ số"
    path: tuple[str, ...]  # the headings above it, below the title
    title: str  # its own heading; the document's title for the opening lines
    text: str  # the section as written, without its heading


@dataclass(frozen=True)
class Hit:
    section: Section
    score: float
    coverage: float  # share of the question's words (by rarity) the section has


def folder() -> Path:
    return settings.ROOT / settings.config()["docs"]["folder"]


def read_sections(path: Path) -> list[Section]:
    """One section per heading that has text of its own, plus the document's opening
    lines. The first line (the "fictional" banner) is not part of any section."""
    document, trail, title, body = path.stem, [], None, []
    out: list[Section] = []

    def close() -> None:
        text = "\n".join(body).strip()
        if text:
            above = tuple(trail[:-1]) if title is not None else ()
            out.append(Section(path.name, document, above, title or document, text))

    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        m = re.match(r"(#{1,6})\s+(.*\S)", line)
        if not m:
            body.append(line)
            continue
        close()
        level, heading = len(m[1]), m[2]
        body = []
        if level == 1:
            document, trail, title = heading, [], None
        else:
            trail = [*trail[: level - 2], heading]
            title = heading
    close()
    # The title may come after the first lines were read: give every section the same.
    return [
        Section(s.file, document, s.path, document if s.title == path.stem else s.title, s.text)
        for s in out
    ]


@cache
def sections() -> tuple[Section, ...]:
    files = sorted(p for p in folder().glob("*.md") if p.name != "README.md")
    return tuple(s for p in files for s in read_sections(p))


def search(question: str, limit: int | None = None) -> list[Hit]:
    """The sections that match the question best, best first; none when no section has
    enough of the question's words (`min_coverage` in config/demo.toml)."""
    cfg = settings.config()["docs"]
    question = written_dates(question)
    plain = _typed_without_accents(question)
    index = _index(plain)
    filler = frozenset(_fold(w) if plain else w for w in cfg["filler_words"])
    terms, said = _question_terms(question, plain, filler)
    written = f" {' '.join(_words(question, plain))} "
    if not terms:
        return []
    weight = {t: index.idf(t) for t in terms}
    # Coverage counts single words only: a pair of neighbours the documents never write
    # ("mãi kênh") is no sign that the subject is missing.
    singles = [t for t in terms if " " not in t]
    total = sum(weight[t] for t in singles) or 1.0
    hits = []
    for section, counts, length in index.entries:
        found = [t for t in terms if counts.get(t)]
        if not found:
            continue
        score = sum(
            weight[t] * counts[t] * (K1 + 1) / (counts[t] + K1 * (1 - B + B * length / index.mean))
            for t in found
        )
        coverage = sum(weight[t] for t in found if " " not in t) / total
        heading = f" {' '.join(_words(section.title, plain))} "
        if heading in said:
            score *= NAMED_BOOST  # "số ngày tồn kho" is that section, not "tồn kho"
        if heading in written:
            # Written in full by the asker (not read in through another name: "giá" is
            # not "Giá bán bình quân"), it is the subject even when the rest of the
            # question is words it lacks: "tháng 3/2026 ở miền Bắc" is the March table.
            coverage = 1.0
        hits.append(Hit(section, score, coverage))
    hits.sort(key=lambda h: -h.score)
    if not hits or hits[0].coverage < cfg["min_coverage"]:
        return []
    near = [h for h in hits if h.score >= cfg["keep_within"] * hits[0].score]
    return near[: limit or cfg["max_sections"]]


# -- words -------------------------------------------------------------------------------

# Month names as said aloud, longest first so "mười một" is not read as "một".
_SPOKEN_MONTHS = {
    "mười hai": 12, "mười một": 11, "mười": 10, "chạp": 12, "giêng": 1,
    "một": 1, "hai": 2, "ba": 3, "tư": 4, "bốn": 4, "năm": 5, "sáu": 6, "bảy": 7,
    "tám": 8, "chín": 9,
}  # fmt: skip


def written_dates(question: str) -> str:
    """A month as it is said written as the documents write it, so a spoken question finds
    the same section as a typed one: "tháng mười một năm 2026" -> "tháng 11/2026". Speech
    to text writes out what was said, and "năm" with "11 năm" and "năm 2026" would otherwise
    pull the question towards the calendar's opening lines. Without accents too."""
    s = unicodedata.normalize("NFC", question)
    for word, n in _SPOKEN_MONTHS.items():
        for w in {word, _fold(word)}:
            # "năm" is a month only when no number follows: "tháng năm 2026" is May, but
            # "tháng 11 năm 2026" keeps its 11 (the number comes before "năm" there).
            s = re.sub(rf"(?i)\b(th[aá]ng)\s+{w}\b(?!\s*\d)", rf"\g<1> {n}", s)
            s = re.sub(rf"(?i)\b(th[aá]ng)\s+{w}(\s+(?:n[aă]m\s+)?\d{{4}})", rf"\g<1> {n}\2", s)
    return re.sub(r"(?i)\b(th[aá]ng\s+\d{1,2})\s*,?\s*n[aă]m\s+(\d{4})\b", r"\1/\2", s)


def _fold(text: str) -> str:
    """Lower case, without Vietnamese accents: "Độ phủ" -> "do phu"."""
    s = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _typed_without_accents(text: str) -> bool:
    return _fold(text) == text.lower().replace("đ", "d")


def _words(text: str, plain: bool) -> list[str]:
    s = _fold(text) if plain else unicodedata.normalize("NFC", text.lower())
    return re.findall(r"\w+", s)


def _terms(words: list[str]) -> list[str]:
    """Single words and pairs of neighbours: "điểm bán" is rarer than "điểm" or "bán"."""
    return words + [f"{a} {b}" for a, b in zip(words, words[1:], strict=False)]


@cache
def _other_names() -> tuple[tuple[str, str], ...]:
    """(a name people use, the name the documents use) for every metric, region, channel,
    product and brand in the metric list, longest first."""
    spec = metric_list()
    things = list(spec["metrics"].values())
    for dim in spec["dimensions"].values():
        things += [*dim["members"].values(), *dim.get("groups", {}).values()]
    # A label stands for itself, so a shorter name inside it is not swapped:
    # "số ngày tồn kho" is not "tồn kho".
    pairs = {
        (n.lower(), t["label"]["vi"])
        for t in things
        for n in [t["label"]["vi"], *t.get("synonyms", [])]
    }
    return tuple(sorted(pairs, key=lambda p: -len(p[0])))


def _question_terms(question: str, plain: bool, filler: frozenset[str]) -> tuple[list[str], str]:
    """The question's words, each name from the metric list swapped for the name the
    documents use ("ROS" -> "sản lượng mỗi lượt điểm bán"), without filler words; and the
    question as one line with those names swapped. Typed
    without accents, a one-word name that has accents is not swapped ("san" is not "sàn")."""
    s = " " + " ".join(_words(question, plain)) + " "
    labels: list[str] = []
    for name, label in _other_names():
        if plain and " " not in name and _fold(name) != name:
            continue
        key = " ".join(_words(name, plain))
        if re.search(rf"(?<= ){re.escape(key)}(?= )", s):
            # A marker, not the label yet: a shorter name must not match inside it.
            s = re.sub(rf"(?<= ){re.escape(key)}(?= )", f"|{len(labels)}|", s)
            labels.append(" ".join(_words(label, plain)))
    parts = [labels[int(x)] if i % 2 else x for i, x in enumerate(s.split("|"))]
    terms: list[str] = []
    for part in parts:
        terms += _terms([w for w in part.split() if w not in filler])
    return list(dict.fromkeys(terms)), f" {' '.join(' '.join(parts).split())} "


# -- index -------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Index:
    entries: tuple[tuple[Section, Counter, int], ...]
    seen_in: Counter  # term -> number of sections that have it
    mean: float  # mean section length in words

    def idf(self, term: str) -> float:
        n = self.seen_in.get(term, 0)
        return math.log(1 + (len(self.entries) - n + 0.5) / (n + 0.5))


@cache
def _index(plain: bool) -> _Index:
    entries = []
    for s in sections():
        heading = " ".join([s.document, *s.path, s.title])
        counts = Counter(_terms(_words(s.text, plain)))
        for t in _terms(_words(heading, plain)):
            counts[t] += TITLE_WEIGHT
        entries.append((s, counts, len(_words(s.text, plain))))
    seen_in = Counter(t for _, counts, _ in entries for t in counts)
    mean = sum(n for _, _, n in entries) / max(len(entries), 1)
    return _Index(tuple(entries), seen_in, mean)
