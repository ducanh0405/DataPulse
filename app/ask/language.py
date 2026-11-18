"""Which language a question is in: Vietnamese or English (plan-english step E1).

Plain code, no model call, so it is the same whatever model Ask runs on. Vietnamese
accents, or Vietnamese words typed without them, mean Vietnamese, even next to English
jargon ("share value T9 MT vs TT theo kênh"). English words that are not jargon mean
English. A question with neither ("Q3?", "MT?") keeps the conversation's language, or the
default in config/demo.toml. "answer in English" / "trả lời tiếng Việt" switches it.
"""

from __future__ import annotations

import re
import unicodedata
from functools import cache

import yaml

from app.share import settings
from app.share.wording import LANGUAGES

WORDS_FILE = settings.ROOT / "config" / "language.yaml"


@cache
def _words() -> dict:
    data = yaml.safe_load(WORDS_FILE.read_text(encoding="utf-8"))
    return {
        "vi": frozenset(data["vietnamese_plain"]),
        "en": frozenset(data["english"]),
        "switch_to": data["switch_to"],
    }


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
    if _fold(low) != low:  # an accent or "đ": nobody types those in English
        return "vi"
    tokens = re.findall(r"[a-z]+", low)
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
