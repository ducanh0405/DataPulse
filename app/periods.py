"""Turn words about time into exact date ranges, and find the period to compare with.

Rules come from app/metrics.yaml (`periods`):
- Weeks are ISO weeks, Monday to Sunday.
- "This week", "this month" and "this year" are partial: they run up to the latest
  loaded day, and are compared like for like (same number of days, same weekdays).
- Same period last year is 364 days back, so weekdays line up, except when the period
  touches a Tết window: then it is shifted by the gap between the two Tết dates, so
  Tết is compared with Tết (lunar calendar), not with an ordinary week.

Nothing here reads files or configuration; the caller passes the latest loaded day and
the Tết dates.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

# Days around Tết that behave differently, matching dim_date.tet_window in the data.
TET_WINDOW = (-28, 10)

WORDS = (
    "yesterday",
    "this_week",
    "last_week",
    "this_month",
    "last_month",
    "this_quarter",
    "last_quarter",
    "this_year",
)
COMPARES = ("yoy", "previous", "l4w", "none")


@dataclass(frozen=True)
class Period:
    start: date
    end: date  # inclusive
    kind: str  # day, week, month, months (several whole months), quarter, year or range
    partial: bool = False

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError(f"period ends before it starts: {self.start} to {self.end}")

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def shifted(self, delta: timedelta) -> Period:
        return Period(self.start + delta, self.end + delta, self.kind, self.partial)

    def label(self, lang: str = "vi") -> str:
        """Display label that always shows the exact dates, e.g. 'Tuần 45/2026 (02/11–08/11)'."""
        span = date_span(self.start, self.end)
        extra = ""
        if self.partial:
            extra = f", {self.days} ngày" if lang == "vi" else f", {self.days} days"
        if self.kind == "day":
            return f"{_ddmmyyyy(self.start)}"
        if self.kind == "week":
            year, week, _ = self.start.isocalendar()
            name = f"Tuần {week}/{year}" if lang == "vi" else f"Week {week} {year}"
            return f"{name} ({span}{extra})"
        if self.kind == "month":
            name = f"Tháng {self.start.month}/{self.start.year}"
            if lang != "vi":
                name = f"{self.start:%b} {self.start.year}"
            return f"{name} ({span}{extra})" if self.partial else name
        if self.kind == "months":  # "3 tháng, tháng 8–10/2026 (01/08–31/10/2026)"
            n = (self.end.year - self.start.year) * 12 + self.end.month - self.start.month + 1
            a, b = self.start, self.end
            if a.year == b.year:
                which = f"tháng {a.month}–{b.month}/{b.year}"
            else:
                which = f"tháng {a.month}/{a.year}–{b.month}/{b.year}"
            if lang != "vi":
                return f"{n} months ({span}{extra})"
            return f"{n} tháng, {which} ({span}{extra})"
        if self.kind == "quarter":  # "Quý 3/2026 (01/07–30/09/2026)"
            q = (self.start.month - 1) // 3 + 1
            name = f"Quý {q}/{self.start.year}" if lang == "vi" else f"Q{q} {self.start.year}"
            return f"{name} ({span}{extra})"
        if self.kind == "year":
            name = f"Năm {self.start.year}" if lang == "vi" else f"Year {self.start.year}"
            return f"{name} ({span}{extra})" if self.partial else name
        return f"{span} ({self.days} ngày)" if lang == "vi" else f"{span} ({self.days} days)"


def _ddmmyyyy(d: date) -> str:
    return f"{d:%d/%m/%Y}"


def date_span(start: date, end: date) -> str:
    """Dates for display, e.g. "02/11–08/11/2026"."""
    if start == end:
        return _ddmmyyyy(start)
    if start.year == end.year:
        return f"{start:%d/%m}–{end:%d/%m/%Y}"
    return f"{_ddmmyyyy(start)}–{_ddmmyyyy(end)}"


def _week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _month_end(d: date) -> date:
    nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return nxt - timedelta(days=1)


def resolve(word: str, latest: date) -> Period:
    """Read a period word from metrics.yaml against the latest loaded day."""
    if word == "yesterday":
        return Period(latest, latest, "day")
    if word == "this_week":
        start = _week_start(latest)
        end = start + timedelta(days=6)
        return Period(start, latest, "week", partial=latest < end)
    if word == "last_week":
        this_start = _week_start(latest)
        if latest == this_start + timedelta(days=6):  # the current week is already complete
            return Period(this_start, latest, "week")
        start = this_start - timedelta(days=7)
        return Period(start, start + timedelta(days=6), "week")
    if word == "this_month":
        start = latest.replace(day=1)
        return Period(start, latest, "month", partial=latest < _month_end(latest))
    if word == "last_month":
        if latest == _month_end(latest):
            return Period(latest.replace(day=1), latest, "month")
        end = latest.replace(day=1) - timedelta(days=1)
        return Period(end.replace(day=1), end, "month")
    if m := re.fullmatch(r"last_(\d{1,2})_months", word):  # "3 tháng gần đây"
        return _last_months(int(m[1]), latest)
    if word in ("this_quarter", "last_quarter"):
        q = (latest.month - 1) // 3 + 1
        this = _quarter(q, latest.year)
        if word == "this_quarter":
            if latest == this.end:
                return this
            return Period(this.start, latest, "quarter", partial=True)
        if latest == this.end:  # the current quarter is already complete
            return this
        return _quarter(q - 1, latest.year) if q > 1 else _quarter(4, latest.year - 1)
    if word == "this_year":
        return Period(
            date(latest.year, 1, 1), latest, "year", partial=latest < date(latest.year, 12, 31)
        )
    raise ValueError(f"unknown period word: {word!r}; expected one of {WORDS}")


def iso_week(year: int, week: int) -> Period:
    start = date.fromisocalendar(year, week, 1)
    return Period(start, start + timedelta(days=6), "week")


def month(year: int, month_number: int) -> Period:
    start = date(year, month_number, 1)
    return Period(start, _month_end(start), "month")


def months_in(period: Period) -> list[Period]:
    """The calendar months a period touches, each cut to the period ("01–12/11" is the
    month so far, marked partial)."""
    out, y, m = [], period.start.year, period.start.month
    while (y, m) <= (period.end.year, period.end.month):
        whole = month(y, m)
        start, end = max(whole.start, period.start), min(whole.end, period.end)
        out.append(Period(start, end, "month", partial=(start, end) != (whole.start, whole.end)))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def span(start: date, end: date) -> Period:
    """The period for two dates the user named ("2-8/11"). From a Monday to the Sunday is
    that ISO week, and from a Monday to an earlier day of the same week is the week so far;
    from the 1st to the month's end is that month, and to an earlier day the month so far
    (compared like for like). One day is a day, anything else a range. The lookup cuts a
    span that runs past the data and marks it partial."""
    if start == end:
        return Period(start, end, "day")
    week_end = start + timedelta(days=6)
    if start.weekday() == 0 and end <= week_end:
        return Period(start, end, "week", partial=end < week_end)
    if start.day == 1 and end <= _month_end(start):
        return Period(start, end, "month", partial=end < _month_end(start))
    if start.day == 1 and end == _month_end(end):  # "tháng 8 đến tháng 10"
        q = (start.month - 1) // 3 + 1
        if start.month % 3 == 1 and end == _quarter(q, start.year).end:  # "01/07–30/09"
            return Period(start, end, "quarter")
        return Period(start, end, "months")
    return Period(start, end, "range")


def touches_tet(period: Period, tet_dates: list[date]) -> date | None:
    """The Tết date whose window overlaps the period, or None."""
    lo, hi = TET_WINDOW
    for tet in tet_dates:
        if period.start <= tet + timedelta(days=hi) and period.end >= tet + timedelta(days=lo):
            return tet
    return None


def _year_back(d: date) -> date:
    """Same day one year earlier; 29 February becomes 28 February."""
    if d.month == 2 and d.day == 29:
        return date(d.year - 1, 2, 28)
    return d.replace(year=d.year - 1)


def _same_days_months_back(period: Period, months: int) -> Period:
    """Same day numbers, `months` calendar months earlier; clamps to the month's end."""
    y, m = period.start.year, period.start.month - months
    while m < 1:
        y, m = y - 1, m + 12
    first = date(y, m, 1)
    last = _month_end(first)
    if period.partial:
        end = min(first + timedelta(days=period.end.day - 1), last)
        return Period(first, end, period.kind, partial=True)
    return Period(first, last, period.kind)


def compare_periods(period: Period, how: str, tet_dates: list[date] | None = None) -> list[Period]:
    """Periods to compare with. One for yoy and previous, four for l4w, none for none.

    l4w is the same weekdays in each of the 4 weeks before (for a day: the same weekday).
    """
    tet_dates = tet_dates or []
    if how == "none":
        return []
    if period.kind in ("months", "quarter"):  # the same months a year back, or just before
        if how == "l4w":
            raise ValueError("the 4-week average applies to a day or a week only")
        n = 3 if period.kind == "quarter" else len(months_in(period))
        back = 12 if how == "yoy" else n
        first = _same_days_months_back(month(period.start.year, period.start.month), back)
        last_month = month(period.end.year, period.end.month)
        if period.partial:  # the quarter so far: the same days of its last month
            last_month = Period(last_month.start, period.end, "month", partial=True)
        last = _same_days_months_back(last_month, back)
        return [Period(first.start, last.end, period.kind, partial=period.partial)]
    if how == "yoy":
        if period.kind == "month":
            return [_same_days_months_back(period, 12)]
        if period.kind == "year":
            return [
                Period(_year_back(period.start), _year_back(period.end), "year", period.partial)
            ]
        tet = touches_tet(period, tet_dates)
        if tet is not None:
            earlier = [t for t in tet_dates if t.year == tet.year - 1]
            if earlier:
                return [period.shifted(earlier[0] - tet)]
        return [period.shifted(timedelta(days=-364))]
    if how == "previous":
        if period.kind == "year":
            return compare_periods(period, "yoy", tet_dates)
        if period.kind == "month":
            return [_same_days_months_back(period, 1)]
        if period.kind == "week":
            return [period.shifted(timedelta(days=-7))]
        return [period.shifted(timedelta(days=-period.days))]
    if how == "l4w":
        if period.kind not in ("day", "week"):
            raise ValueError("the 4-week average applies to a day or a week only")
        return [period.shifted(timedelta(days=-7 * i)) for i in range(1, 5)]
    raise ValueError(f"unknown comparison: {how!r}; expected one of {COMPARES}")


# -- times named in the question (the time check, fix 1 after the honest score) ---------
#
# The model chooses the period; code checks it against every time the question itself
# writes out. Only times written with numbers are found here ("2-8/11", "T9", "tuần 45",
# "Q3", "2025", "3 tháng gần đây"); words like "tuần rồi" are the model's job. A day or a
# month without a year is in the latest day's year, as the model is told.


# A breakdown by a time unit Ask cannot give yet (h11: "theo tuần nha"). "theo ngày 12/11"
# is a date, not a breakdown.
_UNIT_BREAKDOWN = {
    "week": r"\b(?:theo|tung|chia theo)\s+tuan\b(?!\s*\d)|\b(?:by|per) week\b|\bweek by week\b",
    "day": r"\b(?:theo|tung|chia theo)\s+ngay\b(?!\s*\d)|\b(?:by|per) day\b|\bday by day\b",
}


# A comparison of time: "so vs T9", "so với cùng kỳ", "vs tháng trước", "YoY". Not "so vs
# sales": there the second thing is another number (h12).
_TIME_COMPARISON = (
    r"\b(?:so\s+voi|so\s+vs|vs|so)\s+(?:cung\s+ky|ky|tuan|thang|quy|nam|t\d|q\d|w\d|\d)"
    r"|\b(?:yoy|mom|wow|qoq|ly|l4w)\b"
)


def time_comparison_said(text: str, synonyms: list[str]) -> bool:
    """Whether the question names a comparison of time, in general or by one of
    `synonyms` (the words for the comparison the form holds)."""
    s = " ".join(_plain_text(text).split())
    if re.search(_TIME_COMPARISON, s):
        return True
    return any(re.search(rf"\b{re.escape(_plain_text(w))}\b", s) for w in synonyms)


def unit_breakdown_asked(text: str) -> str | None:
    """ "week" or "day" when the question asks for rows by a time unit Ask cannot break
    down by yet; None otherwise."""
    s = " ".join(_plain_text(text).split())
    return next((u for u, pattern in _UNIT_BREAKDOWN.items() if re.search(pattern, s)), None)


def _plain_text(text: str) -> str:
    """Lower case, without Vietnamese diacritics, so "tháng" and "thang" read the same."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


def _year(y: str | None, latest: date) -> int:
    if not y:
        return latest.year
    return 2000 + int(y) if len(y) == 2 else int(y)


def _last_months(n: int, latest: date) -> Period:
    """The last n complete months before the latest day (Bảo, 15/11: on 12/11/2026,
    "3 tháng gần đây" is August to October)."""
    end = latest if latest == _month_end(latest) else latest.replace(day=1) - timedelta(days=1)
    y, m = end.year, end.month - n + 1
    while m < 1:
        y, m = y - 1, m + 12
    return Period(date(y, m, 1), end, "months")


def _day_month(d: str, m: str, y: str | None, latest: date) -> date:
    return date(_year(y, latest), int(m), int(d))


def quarter(year: int, q: int) -> Period:
    """A named quarter, e.g. quarter(2026, 3) is 01/07–30/09/2026."""
    return _quarter(q, year)


def _quarter(q: int, year: int) -> Period:
    start = date(year, 3 * q - 2, 1)
    return Period(start, _month_end(date(year, 3 * q, 1)), "quarter")


# (pattern, how to turn the match into a period). Tried in this order; each match is
# blanked out before the next pattern, so "tuần 2-8/11" is a range, not week 2.
_TIME_PATTERNS: list[tuple[str, Callable[[re.Match, date], Period]]] = [
    (
        r"\b(\d{1,2})\s*thang\s*(?:gan\s*(?:day|nhat)|vua\s*qua|qua)\b",
        lambda m, latest: _last_months(int(m[1]), latest),
    ),
    (
        r"\b(\d{1,2})(?:/(\d{1,2}))?\s*(?:-|–|den|toi)\s*(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b",
        lambda m, latest: _range(m, latest),
    ),
    (
        r"\b(?:thang|thg|t)\s*(\d{1,2})(?:\s*/\s*(\d{4}))?\b",
        lambda m, latest: month(_year(m[2], latest), int(m[1])),
    ),
    (
        r"\b(?:tuan|week|w)\s*(\d{1,2})(?:\s*/\s*(\d{4}))?\b",
        lambda m, latest: iso_week(_year(m[2], latest), int(m[1])),
    ),
    (
        r"\b(?:q|quy)\s*([1-4])(?:\s*/\s*(\d{4}))?\b",
        lambda m, latest: _quarter(int(m[1]), _year(m[2], latest)),
    ),
    # After weeks and quarters, so "quý 2/2025" is a quarter, not the month 2/2025.
    (r"\b(\d{1,2})/(\d{4})\b", lambda m, latest: month(int(m[2]), int(m[1]))),
    (
        r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b",
        lambda m, latest: Period(d := _day_month(m[1], m[2], m[3], latest), d, "day"),
    ),
    (
        r"\b(20\d{2})\b",
        lambda m, latest: Period(date(int(m[1]), 1, 1), date(int(m[1]), 12, 31), "year"),
    ),
]


def _range(m: re.Match, latest: date) -> Period:
    end = _day_month(m[3], m[4], m[5], latest)
    start = date(end.year, int(m[2] or m[4]), int(m[1]))
    if start > end:  # "28/12-3/1": the start is in the year before
        start = start.replace(year=start.year - 1)
    return span(start, end)


def times_in(text: str, latest: date) -> list[tuple[str, Period]]:
    """Every time the question writes out with numbers, as (the words, the period).
    Something that only looks like a time ("tháng 13", "31/2") is skipped."""
    s = _plain_text(text)
    found: list[tuple[str, Period]] = []
    for pattern, make in _TIME_PATTERNS:

        def take(m: re.Match, make=make) -> str:
            try:
                found.append((m[0].strip(), make(m, latest)))
            except ValueError:
                return m[0]
            return " " * len(m[0])

        s = re.sub(pattern, take, s)
    return found


def time_matches(named: Period, used: list[Period], same_end: bool = False) -> bool:
    """Whether a time the question names is one of the periods Ask used (the period it
    answers for and the ones it compares with).

    - A day: inside one of them ("tồn kho tới 12/11").
    - A year: one of them lies inside it ("so với 2025").
    - Anything else: one of them starts on the same day and ends on the same day, or
      earlier when it is a period so far ("tháng 11" answered as 01–12/11).
    - `same_end`: for a 12-week household figure, ending on the same day is enough
      ("Q3" answered with the 12 weeks to 30/09).
    """
    for u in used:
        if named.kind == "day":
            if u.start <= named.start and named.end <= u.end:
                return True
        elif named.kind == "year":
            if named.start <= u.start and u.end <= named.end:
                return True
        elif u.start == named.start and (u.end == named.end or (u.partial and u.end < named.end)):
            return True
        if same_end and u.end == named.end:
            return True
    return False


# A comparison phrase is not the period: in "tuần này so với tuần trước", "tuần trước" is
# what the period is compared with.
# A bare "so" after "doanh", "chỉ" or "con" is "số" typed without diacritics (doanh số
# tuần trước), not a comparison.
_COMPARISON_PHRASE = (
    r"(?<!doanh )(?<!chi )(?<!con )"
    r"\b(?:so(?:\s+voi|\s+vs)?|vs)\s+(?:tuan|thang|quy|nam)\s+"
    r"(?:truoc|trc|roi|qua|vua\s+roi|vua\s+qua)\b"
)


def period_word_said(text: str, synonyms: list[str]) -> bool:
    """Whether the question says a period word itself, outside a comparison phrase
    ("so với tuần trước"). `synonyms` are the word's synonyms from metrics.yaml. The
    check behind "the model never chooses a time the question does not say"."""
    s = re.sub(_COMPARISON_PHRASE, " ", " ".join(_plain_text(text).split()))
    return any(re.search(rf"\b{re.escape(_plain_text(w))}\b", s) for w in synonyms)
