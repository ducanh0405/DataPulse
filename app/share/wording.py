"""The language an answer is written in, and the small things that depend on it: which
of two sentences is used, how a number and a date are written, the unit words.

The language is set once per question (`use`) and read wherever text is made, so the
lookups and the sentence code stay one piece of logic for both languages: the numbers
cannot differ between Vietnamese and English, only the words around them.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date

LANGUAGES = ("vi", "en")
_lang: ContextVar[str] = ContextVar("lang", default="vi")

MONTHS_EN = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# Units as app/metrics.yaml writes them (Vietnamese), in English.
UNITS_EN = {
    "đơn vị bán lẻ": "retail units",
    "lượt điểm bán": "outlet purchases",
    "điểm bán": "outlets",
    "đơn vị / lượt điểm bán": "units / outlet purchase",
    "đơn vị": "unit",
    "ngày": "days",
    "% hộ": "% of households",
    "lần / hộ mua": "times / buying household",
    "hộ mua": "buying household",
    "VND / đơn vị": "VND / unit",
    "VND / hộ mua": "VND / buying household",
}


def lang() -> str:
    return _lang.get()


@contextmanager
def use(code: str) -> Iterator[None]:
    """Write everything inside in language `code` ("vi" or "en")."""
    token = _lang.set(code)
    try:
        yield
    finally:
        _lang.reset(token)


def say(vi: str, en: str) -> str:
    """The sentence in the current language."""
    return vi if lang() == "vi" else en


def label(node: dict) -> str:
    """The display name of a metric, member, dimension or comparison from metrics.yaml."""
    return node["label"][lang()]


def number(x: float, decimals: int) -> str:
    """Vietnamese: dot between thousands, comma before decimals (1.066,54). English: the
    reverse (1,066.54)."""
    s = f"{x:,.{decimals}f}"
    if lang() == "vi":
        return s.replace(",", " ").replace(".", ",").replace(" ", ".")
    return s


def unit(vi_unit: str) -> str:
    """A unit from metrics.yaml in the current language."""
    return vi_unit if lang() == "vi" else UNITS_EN.get(vi_unit, vi_unit)


def day(d: date, year: bool = True) -> str:
    """ "08/11/2026"; in English "8 Nov 2026", so day and month cannot be swapped."""
    if lang() == "vi":
        return f"{d:%d/%m/%Y}" if year else f"{d:%d/%m}"
    return f"{d.day} {MONTHS_EN[d.month - 1]}" + (f" {d.year}" if year else "")
