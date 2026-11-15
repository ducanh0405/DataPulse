from datetime import date

import pytest

from app.periods import Period, compare_periods, iso_week, month, resolve, touches_tet

LATEST = date(2026, 11, 12)  # Thursday; last day in the synthetic data
TET = [date(2024, 2, 10), date(2025, 1, 29), date(2026, 2, 17)]


def test_this_week_is_partial_up_to_latest_day():
    p = resolve("this_week", LATEST)
    assert (p.start, p.end, p.days, p.partial) == (date(2026, 11, 9), LATEST, 4, True)
    assert p.label() == "Tuần 46/2026 (09/11–12/11/2026, 4 ngày)"


def test_last_week_is_latest_complete_week():
    p = resolve("last_week", LATEST)
    assert (p.start, p.end, p.partial) == (date(2026, 11, 2), date(2026, 11, 8), False)
    assert p.label() == "Tuần 45/2026 (02/11–08/11/2026)"


def test_this_week_and_last_week_differ():
    assert resolve("this_week", LATEST) != resolve("last_week", LATEST)


def test_on_a_sunday_last_week_is_the_week_just_finished():
    sunday = date(2026, 11, 8)
    assert resolve("last_week", sunday) == Period(date(2026, 11, 2), sunday, "week")
    assert resolve("this_week", sunday).partial is False


def test_months_and_year():
    assert resolve("this_month", LATEST) == Period(date(2026, 11, 1), LATEST, "month", True)
    assert resolve("last_month", LATEST) == month(2026, 10)
    assert resolve("last_month", date(2026, 3, 1)) == month(2026, 2)
    assert resolve("this_year", LATEST) == Period(date(2026, 1, 1), LATEST, "year", True)
    assert resolve("yesterday", LATEST) == Period(LATEST, LATEST, "day")


def test_unknown_word_is_rejected():
    with pytest.raises(ValueError):
        resolve("next_week", LATEST)


def test_yoy_of_a_normal_week_keeps_weekdays():
    [p] = compare_periods(resolve("last_week", LATEST), "yoy", TET)
    assert (p.start, p.end) == (date(2025, 11, 3), date(2025, 11, 9))
    assert p.start.weekday() == 0


def test_yoy_of_a_partial_week_is_the_same_days():
    [p] = compare_periods(resolve("this_week", LATEST), "yoy", TET)
    assert p.days == 4 and p.partial
    assert p.start.weekday() == 0 and p.end.weekday() == 3


def test_yoy_of_a_tet_week_is_lined_up_with_last_years_tet():
    tet_week = iso_week(2026, 8)  # 16-22 Feb 2026, Tết on 17 Feb
    assert touches_tet(tet_week, TET) == date(2026, 2, 17)
    [p] = compare_periods(tet_week, "yoy", TET)
    assert p.start - date(2025, 1, 29) == tet_week.start - date(2026, 2, 17)


def test_yoy_of_a_month_and_partial_month():
    assert compare_periods(month(2026, 10), "yoy") == [month(2025, 10)]
    [p] = compare_periods(resolve("this_month", LATEST), "yoy")
    assert (p.start, p.end, p.partial) == (date(2025, 11, 1), date(2025, 11, 12), True)


def test_previous_month_clamps_to_month_end():
    mtd_march = Period(date(2026, 3, 1), date(2026, 3, 31), "month")
    assert compare_periods(mtd_march, "previous") == [month(2026, 2)]
    partial = Period(date(2026, 3, 1), date(2026, 3, 30), "month", partial=True)
    [p] = compare_periods(partial, "previous")
    assert p.end == date(2026, 2, 28)


def test_yoy_of_year_to_date_handles_leap_day():
    ytd = Period(date(2028, 1, 1), date(2028, 2, 29), "year", partial=True)
    [p] = compare_periods(ytd, "yoy")
    assert p.end == date(2027, 2, 28)


def test_l4w_is_four_earlier_weeks_on_the_same_weekdays():
    weeks = compare_periods(resolve("this_week", LATEST), "l4w")
    assert len(weeks) == 4
    assert [w.start for w in weeks] == [
        date(2026, 11, 2),
        date(2026, 10, 26),
        date(2026, 10, 19),
        date(2026, 10, 12),
    ]
    assert all(w.days == 4 for w in weeks)
    with pytest.raises(ValueError):
        compare_periods(month(2026, 10), "l4w")


def test_none_and_unknown_comparison():
    assert compare_periods(month(2026, 10), "none") == []
    with pytest.raises(ValueError):
        compare_periods(month(2026, 10), "last_decade")


def test_period_must_not_end_before_it_starts():
    with pytest.raises(ValueError):
        Period(date(2026, 11, 2), date(2026, 11, 1), "range")
