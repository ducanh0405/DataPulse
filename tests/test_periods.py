from datetime import date

import pytest

from app.share import periods
from app.share.periods import Period, compare_periods, iso_week, month, resolve, touches_tet

LATEST = date(2026, 11, 12)  # a Thursday inside the data (it ends 15/11/2026); pinned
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


def test_named_dates_become_a_week_a_month_a_day_or_a_range():
    from app.share.periods import span

    week = span(date(2026, 11, 2), date(2026, 11, 8))  # "tuần 2-8/11"
    assert (week.kind, week.partial) == ("week", False)
    assert week.label() == "Tuần 45/2026 (02/11–08/11/2026)"
    assert compare_periods(week, "previous")[0].start == date(2026, 10, 26)
    so_far = span(date(2026, 11, 9), date(2026, 11, 12))  # Monday to Thursday
    assert (so_far.kind, so_far.partial) == ("week", True)
    mtd = span(date(2026, 11, 1), date(2026, 11, 12))  # "1-12/11": the month so far
    assert (mtd.kind, mtd.partial) == ("month", True)
    assert compare_periods(mtd, "previous")[0] == Period(
        date(2026, 10, 1), date(2026, 10, 12), "month", partial=True
    )
    assert span(date(2026, 10, 1), date(2026, 10, 31)) == month(2026, 10)
    assert span(date(2026, 11, 12), date(2026, 11, 12)).kind == "day"
    assert span(date(2026, 10, 15), date(2026, 10, 25)).kind == "range"


@pytest.mark.parametrize(
    "text, found",
    [
        ("doanh so tuan 2-8/11 mien tay", [("2026-11-02", "2026-11-08", "week")]),
        ("từ 26/10 đến 1/11", [("2026-10-26", "2026-11-01", "week")]),
        ("share value T9 MT vs TT", [("2026-09-01", "2026-09-30", "month")]),
        (
            "tháng 10 so với tháng 9/2025",
            [("2026-10-01", "2026-10-31", "month"), ("2025-09-01", "2025-09-30", "month")],
        ),
        ("doanh số tuần 45", [("2026-11-02", "2026-11-08", "week")]),
        (
            "Q3 nay so vs 2025",
            [("2026-07-01", "2026-09-30", "quarter"), ("2025-01-01", "2025-12-31", "year")],
        ),
        ("quý 2/2025", [("2025-04-01", "2025-06-30", "quarter")]),
        ("tồn kho tới 12/11", [("2026-11-12", "2026-11-12", "day")]),
        ("ROS 3 thang gan day", [("2026-08-01", "2026-10-31", "months")]),
        ("28/12-3/1", [("2025-12-28", "2026-01-03", "range")]),
        # Not times: products, sizes, channels, and things that only look like dates.
        ("Milo hộp 180 lon 240 bột gói 22g kênh TT MT", []),
        ("tháng 13 hay 31/2", []),
    ],
)
def test_times_named_in_a_question(text, found):
    from app.share.periods import times_in

    got = [(f"{p.start}", f"{p.end}", p.kind) for _, p in times_in(text, LATEST)]
    assert got == found


def test_a_named_time_must_be_a_period_used():
    from app.share.periods import span, time_matches

    week45 = span(date(2026, 11, 2), date(2026, 11, 8))
    mtd = resolve("this_month", LATEST)  # 01–12/11, partial
    assert time_matches(week45, [resolve("last_week", LATEST)])
    assert not time_matches(week45, [mtd, *compare_periods(mtd, "previous")])  # h01
    assert time_matches(month(2026, 11), [mtd])  # "tháng 11" answered so far
    assert time_matches(month(2026, 9), [month(2026, 10), month(2026, 9)])  # the comparison
    assert not time_matches(month(2026, 9), [month(2026, 10)])
    day = Period(date(2026, 11, 12), date(2026, 11, 12), "day")
    assert time_matches(day, [resolve("this_week", LATEST)])
    year = Period(date(2025, 1, 1), date(2025, 12, 31), "year")
    assert time_matches(year, [month(2026, 9), month(2025, 9)])
    q3 = Period(date(2026, 7, 1), date(2026, 9, 30), "quarter")
    assert not time_matches(q3, [month(2026, 9)])
    assert time_matches(q3, [month(2026, 9)], same_end=True)  # 12 weeks to 30/09


def test_the_last_three_complete_months():
    from app.share.periods import months_in, span

    p = resolve("last_3_months", LATEST)  # Bảo, 15/11: on 12/11, August to October
    assert (p.start, p.end, p.kind) == (date(2026, 8, 1), date(2026, 10, 31), "months")
    assert p.label() == "3 tháng, tháng 8–10/2026 (01/08–31/10/2026)"
    assert compare_periods(p, "yoy") == [Period(date(2025, 8, 1), date(2025, 10, 31), "months")]
    assert compare_periods(p, "previous") == [Period(date(2026, 5, 1), date(2026, 7, 31), "months")]
    assert span(date(2026, 8, 1), date(2026, 10, 31)) == p  # "tháng 8 đến tháng 10"
    so_far = months_in(resolve("this_year", LATEST))
    assert len(so_far) == 11 and so_far[-1].partial and so_far[-1].end == LATEST


def test_quarters_and_their_comparisons():
    from app.share.periods import quarter, span

    q3 = quarter(2026, 3)
    assert (q3.start, q3.end, q3.label()) == (
        date(2026, 7, 1),
        date(2026, 9, 30),
        "Quý 3/2026 (01/07–30/09/2026)",
    )
    assert compare_periods(q3, "yoy")[0] == quarter(2025, 3)
    assert compare_periods(q3, "previous")[0] == quarter(2026, 2)
    assert resolve("last_quarter", LATEST) == q3
    so_far = resolve("this_quarter", LATEST)  # 01/10–12/11, like for like
    assert (so_far.start, so_far.end, so_far.partial) == (date(2026, 10, 1), LATEST, True)
    assert compare_periods(so_far, "previous")[0].end == date(2026, 8, 12)
    assert span(date(2026, 7, 1), date(2026, 9, 30)) == q3  # a tapped "01/07–30/09/2026"


def test_a_period_word_must_be_said_outside_a_comparison():
    from app.share.periods import period_word_said

    last_week = ["tuần rồi", "tuần qua", "tuần trước", "tuần trc", "last week"]
    assert period_word_said("ROS tuần rồi tăng hay giảm em", last_week)
    assert period_word_said("doanh so tuan truoc mien tay", last_week)  # no diacritics
    assert period_word_said("doanh số tuần trước", last_week)  # "số", not the comparison "so"
    assert period_word_said("chi so tuan roi", last_week)
    assert period_word_said("sell-in tuần trc", last_week)  # abbreviation
    assert not period_word_said("độ phủ tuần này so tuần trước", last_week)  # a comparison
    assert not period_word_said("doanh số vs tuần trước", last_week)
    assert not period_word_said("còn MT thì s, cùng kỳ năm ngoái nữa", last_week)  # h06


def test_a_breakdown_by_a_time_unit_is_found_but_not_a_date():
    from app.share.periods import unit_breakdown_asked

    assert unit_breakdown_asked("giá TB MT tuần 12/10 tới 8/11, theo tuần nha") == "week"
    assert unit_breakdown_asked("doanh so tung ngay tuan roi") == "day"
    assert unit_breakdown_asked("sales by week last month") == "week"
    assert unit_breakdown_asked("tồn kho theo ngày 12/11") is None
    assert unit_breakdown_asked("sales theo tuần 45") is None
    assert unit_breakdown_asked("doanh số tuần trước") is None


# -- English times (plan-english E3) ----------------------------------------------------

ENGLISH_DAY = date(2026, 11, 12)  # a Thursday


@pytest.mark.parametrize(
    ("text", "start", "end"),
    [
        ("sales Nov 2-8 in Mekong", (2026, 11, 2), (2026, 11, 8)),
        ("sales from 2/11 to 8/11", (2026, 11, 2), (2026, 11, 8)),  # a/b is day/month
        ("2 to 8 Nov 2026 volume", (2026, 11, 2), (2026, 11, 8)),
        ("Oct 28 to Nov 3 sales", (2026, 10, 28), (2026, 11, 3)),
        ("Dec 28 to Jan 3", (2025, 12, 28), (2026, 1, 3)),  # the start is the year before
        ("share in Sep", (2026, 9, 1), (2026, 9, 30)),
        ("share for September 2025", (2025, 9, 1), (2025, 9, 30)),
        ("ROS week 45", (2026, 11, 2), (2026, 11, 8)),
        ("ROS wk 44 2025", (2025, 10, 27), (2025, 11, 2)),
        ("Q3 2025 penetration", (2025, 7, 1), (2025, 9, 30)),
        ("stock on 12 Nov", (2026, 11, 12), (2026, 11, 12)),
        ("stock on November 12, 2026", (2026, 11, 12), (2026, 11, 12)),
        ("ROS last 3 months", (2026, 8, 1), (2026, 10, 31)),  # complete months
        ("sales past 4 weeks", (2026, 10, 12), (2026, 11, 8)),  # complete weeks
        ("sales last 7 days", (2026, 11, 6), (2026, 11, 12)),
        ("may I see sales in May", (2026, 5, 1), (2026, 5, 31)),
    ],
)
def test_english_times_are_read(text, start, end):
    found = periods.times_in(text, ENGLISH_DAY)
    assert [(p.start, p.end) for _, p in found] == [(date(*start), date(*end))]


@pytest.mark.parametrize(
    "text",
    [
        "may I see the sales",  # a verb, not the month
        "đạt mấy % rồi",  # "mấy" is not May
        "dat may % roi",  # nor typed without accents
        "sales vs the last 4 weeks average",  # a comparison, not the period
        "which SKU sells best in MT",
    ],
)
def test_words_that_only_look_like_an_english_time(text):
    assert periods.times_in(text, ENGLISH_DAY) == []


def test_english_comparison_phrases():
    said = periods.time_comparison_said
    assert said("sales vs last year", []) and said("volume compared to Q2", [])
    assert said("sales week on week", []) and said("share YoY", [])
    assert not said("sell-in vs sell-out", [])  # two numbers, not a comparison of time
    last_week = ["last week", "past week", "previous week"]
    assert periods.period_word_said("sales last week", last_week)
    # In "this week vs last week", last week is what it is compared with.
    assert not periods.period_word_said("sales this week vs last week", last_week)
    assert not periods.period_word_said("this week compared to the previous week", last_week)


def test_english_breakdown_by_week_or_day():
    assert periods.unit_breakdown_asked("average price by week") == "week"
    assert periods.unit_breakdown_asked("weekly sales in October") == "week"
    assert periods.unit_breakdown_asked("daily stock") == "day"
    assert periods.unit_breakdown_asked("sales last week") is None
