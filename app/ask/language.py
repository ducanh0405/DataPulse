"""Which language a question is in: Vietnamese or English (plan-english step E1).

Plain code, no model call, so it is the same whatever model Ask runs on. Vietnamese
accents, or Vietnamese words typed without them, mean Vietnamese, even next to English
jargon ("share value T9 MT vs TT theo kênh"). English words that are not jargon mean
English. A question with neither ("Q3?", "MT?") keeps the conversation's language, or the
default in config/demo.toml. "answer in English" / "trả lời tiếng Việt" switches it.

Names of places, channels and products (app/metrics.yaml) are set aside first, with or
without accents: an English question names "Miền Tây" or "bột 285g" the way the business
does, so a Vietnamese name says nothing about the language (fix after the English score
of 16/11: 4 of 10 English answers came back in Vietnamese for that reason).
"""

from __future__ import annotations

import re
import unicodedata
from functools import cache

import yaml

from app.share import settings
from app.share.tools import metric_list
from app.share.wording import LANGUAGES

# Dimensions whose members are names: set aside before the language is told.
NAME_DIMENSIONS = ("region", "area", "channel", "segment", "sku", "brand", "panel_segment")
WORDS_FILE = settings.ROOT / "config" / "language.yaml"


@cache
def _words() -> dict:
    data = yaml.safe_load(WORDS_FILE.read_text(encoding="utf-8"))
    return {
        "vi": frozenset(data["vietnamese_plain"]),
        "en": frozenset(data["english"]),
        "switch_to": data["switch_to"],
    }


@cache
def _names() -> list[tuple[str, ...]]:
    """Every name and synonym of a place, channel or product, folded (no accents) and split
    into words, longest first, so "hop 180 it duong" is taken before "hop 180"."""
    dims = metric_list()["dimensions"]
    out: set[tuple[str, ...]] = set()
    for dim in NAME_DIMENSIONS:
        d = dims.get(dim, {})
        for member in {**d.get("members", {}), **d.get("groups", {})}.values():
            for name in [*member.get("synonyms", []), *member.get("label", {}).values()]:
                if words := tuple(re.findall(r"\w+", _fold(name))):
                    out.add(words)
    return sorted(out, key=len, reverse=True)


def _without_names(words: list[str]) -> list[str]:
    """`words` with the names (as runs of whole words) left out."""
    folded = [_fold(w) for w in words]
    kept, i = [], 0
    while i < len(words):
        name = next((n for n in _names() if tuple(folded[i : i + len(n)]) == n), None)
        if name:
            i += len(name)
        else:
            kept.append(words[i])
            i += 1
    return kept


def default() -> str:
    return settings.default_language()


def switch_asked(text: str) -> str | None:
    """The language the user asks Ask to answer in, when the text says so."""
    plain = " ".join(_fold(text).split())
    for lang in LANGUAGES:
        if any(
            re.search(rf"(?<!\w){re.escape(p)}(?!\w)", plain) for p in _words()["switch_to"][lang]
        ):
            return lang
    return None


def detect(text: str) -> str | None:
    """ "vi", "en", or None when the text is too short or all jargon to tell."""
    low = unicodedata.normalize("NFC", text.lower())
    rest = " ".join(_without_names(re.findall(r"\w+", low)))
    if _fold(rest) != rest:  # an accent or "đ" outside a name: nobody types those in English
        return "vi"
    tokens = re.findall(r"[a-z]+", rest)
    if any(t in _words()["vi"] for t in tokens):
        return "vi"
    if any(t in _words()["en"] for t in tokens):
        return "en"
    return None


def language_of(text: str, previous: str | None = None) -> str:
    """The language to answer in: a switch the text asks for, else the text's own
    language, else the conversation's (`previous`), else the default."""
    return switch_asked(text) or detect(text) or previous or default()


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")
