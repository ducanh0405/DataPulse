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

from dataclasses import dataclass
from datetime import date, timedelta

# Days around Tết that behave differently, matching dim_date.tet_window in the data.
TET_WINDOW = (-28, 10)

WORDS = ("yesterday", "this_week", "last_week", "this_month", "last_month", "this_year")
COMPARES = ("yoy", "previous", "l4w", "none")


@dataclass(frozen=True)
class Period:
    start: date
    end: date  # inclusive
    kind: str  # day, week, month, year or range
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
