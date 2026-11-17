"""Watch brief: scopes that pass the confidence gate become at most 3 incidents, ranked by money."""

from __future__ import annotations

import shutil
from datetime import date, timedelta

import pytest

from app.share.settings import config
from app.share.store import RAW, TABLES, Store
from app.watch.brief import _cause, build_brief
from app.watch.cause import _ACTIONS, explain_change

CFG = {
    "run_date": date(2026, 11, 16),
    "lam": 2,
    "min_pct": 0.10,
    "k_sigma": 2.0,
    "sigma_weeks": 52,
    "clear_share": 0.6,
}
RUN = CFG["run_date"]
pytestmark = pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="data/raw missing")
LAST_WEEK = date(2026, 11, 9)  # Monday of the week 09-15/11/2026
SALES = (
    "date,region,channel,sku,active_outlets_28d,buying_outlets,units,net_value_vnd,"
    "list_price_vnd,promo_id,npp_id\n"
)
PROMO = "promo_id,start_date,end_date,channel,regions,skus,mechanic,depth_pct,funded_by\n"
# scopes: (region, channel) -> (VND a day, last week's value factor, last week's outlet factor)
FLAT = (1_000_000, 1.0, 1.0)


def make_store(
    tmp_path,
    scopes,
    promo="",
    drop_day=None,
    dup_day=None,
    gap_day=None,
    skus=("RTD-180",),
    down_weeks=1,
    price=None,
    sku_factors=None,
    last_week=LAST_WEEK,
    until=RUN,
    sku_weeks=None,
) -> Store:
    """Real dim tables, flat daily sales per scope and SKU since 2024-01-01, one real row for the
    rest. The factors hold from `down_weeks` weeks before `last_week`, to the day before `until`;
    units follow the value factor, so the net price stays flat unless `price` ({scope: factor})
    changes it. `sku_factors` ({sku: (value factor, outlet factor)}) overrides the scope's
    factors for one SKU. `dup_day` loads Central MT twice that day; `drop_day` leaves
    NPP-HCMC-01 out; `gap_day` leaves Central MT out; `sku_weeks` ({sku: down_weeks}) sets
    `down_weeks` for one SKU."""
    for table in TABLES:
        src = RAW / f"{table}.csv"
        if table.startswith("dim_"):
            shutil.copy(src, tmp_path / src.name)
        else:
            head = src.read_text(encoding="utf-8").splitlines()[:2]  # a row gives columns types
            (tmp_path / src.name).write_text("\n".join(head) + "\n", encoding="utf-8")
    rows = []
    first = date(2024, 1, 1)
    for day in (first + timedelta(days=i) for i in range((until - first).days)):
        for (region, channel), (value, v_factor, o_factor) in scopes.items():
            if (region, channel) == ("HCMC", "TT"):
                npp = "NPP-HCMC-01"
                if day == drop_day:
                    continue
            else:
                npp = ""
                if day == gap_day and (region, channel) == ("Central", "MT"):
                    continue
            for sku in skus:
                weeks = (sku_weeks or {}).get(sku, down_weeks)
                last = day >= last_week - timedelta(weeks=weeks - 1)
                p_factor = (price or {}).get((region, channel), 1.0) if last else 1.0
                v_f, o_f = (sku_factors or {}).get(sku, (v_factor, o_factor))
                units = 10 * (v_f if last else 1) / p_factor
                row = (
                    f"{day},{region},{channel},{sku},150,{100 * (o_f if last else 1):.0f},"
                    f"{units:.4f},{value * (v_f if last else 1):.0f},7000,,{npp}"
                )
                twice = (day, region, channel) == (dup_day, "Central", "MT")
                rows += [row, row] if twice else [row]
    (tmp_path / "sales_daily.csv").write_text(SALES + "\n".join(rows) + "\n", encoding="utf-8")
    (tmp_path / "promotions.csv").write_text(PROMO + promo, encoding="utf-8")
    return Store(raw_dir=tmp_path)


def test_planted_drop_becomes_one_incident_with_cause(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.5), ("Hanoi", "MT"): FLAT})
    brief = build_brief(store, RUN, CFG)

    assert (brief.week_start, brief.week_end) == (LAST_WEEK, date(2026, 11, 15))
    (inc,) = brief.incidents
    assert (inc.region, inc.channel, inc.metric, inc.direction) == ("Central", "MT", "value", -1)
    assert inc.actual == pytest.approx(3_500_000)
    assert inc.baseline == pytest.approx(7_000_000)
    assert inc.change_pct == pytest.approx(-0.5)
    assert inc.gap_vnd == pytest.approx(3_500_000)
    assert inc.cause.main == "outlets" and inc.cause.clear
    assert "giảm 50,0%" in inc.text and "Central MT" in inc.text
    assert "09/11–15/11" in inc.text
    assert "chủ yếu do số điểm bán có mua giảm" in inc.text
    assert inc.cause.action in inc.text and "(gửi RSM/ASM vùng)" in inc.text
    assert "1." in brief.text and inc.text in brief.text
    assert "Bản tin sáng 16/11/2026 — tuần 09/11–15/11/2026" in brief.text


def test_flat_scope_gives_no_incident(tmp_path):
    brief = build_brief(make_store(tmp_path, {("Central", "MT"): FLAT}), RUN, CFG)
    assert brief.incidents == () and brief.expected == () and brief.data_lines == ()
    assert "Không có sự cố nào qua cổng tin cậy." in brief.text
    assert "Tuần Tết" not in brief.text


def test_at_most_three_incidents_ranked_by_gap(tmp_path):
    scopes = {
        ("Central", "MT"): (1_000_000, 0.5, 0.5),  # gap 3.5M
        ("Hanoi", "MT"): (4_000_000, 0.5, 0.5),  # gap 14M
        ("Hanoi", "OOH"): (3_000_000, 0.5, 0.5),  # gap 10.5M
        ("Central", "OOH"): (2_000_000, 0.5, 0.5),  # gap 7M
    }
    brief = build_brief(make_store(tmp_path, scopes), RUN, CFG)
    assert [(i.region, i.channel) for i in brief.incidents] == [
        ("Hanoi", "MT"),
        ("Hanoi", "OOH"),
        ("Central", "OOH"),
    ]
    assert [i.gap_vnd for i in brief.incidents] == sorted(
        (i.gap_vnd for i in brief.incidents), reverse=True
    )


def test_rise_during_a_promotion_is_expected_not_an_incident(tmp_path):
    promo = "P1,2026-11-05,2026-11-12,MT,Central|North,RTD-180,buy_x_get_y,13,nestle\n"
    scopes = {("Central", "MT"): (1_000_000, 1.5, 1.5), ("Hanoi", "MT"): (1_000_000, 1.5, 1.5)}
    brief = build_brief(make_store(tmp_path, scopes, promo), RUN, CFG)
    assert [(i.region, i.direction) for i in brief.incidents] == [("Hanoi", 1)]  # no promotion
    assert "tăng 50,0%" in brief.incidents[0].text
    (line,) = brief.expected
    assert "Central MT" in line and "khuyến mãi" in line
    assert line in brief.text


def test_main_cause_is_named_only_when_clear(tmp_path):
    # Sales halve, outlets fall to 70%, units follow sales: log(0.7) / log(0.5) = 0.51, neither
    # outlets nor units per outlet leads.
    unclear = make_store(tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.7)})
    (inc,) = build_brief(unclear, RUN, CFG).incidents
    assert not inc.cause.clear and inc.cause.main is None
    assert "chủ yếu do" not in inc.text and "Việc gợi ý" not in inc.text
    assert inc.text.endswith("Nguyên nhân chưa đủ chắc để kết luận.")
    assert "Việc gợi ý" not in build_brief(unclear, RUN, CFG).text
    # Sales halve, outlets unchanged: all of it is units per outlet.
    (tmp_path / "b").mkdir()
    clear = make_store(tmp_path / "b", {("Central", "MT"): (1_000_000, 0.5, 1.0)})
    (inc,) = build_brief(clear, RUN, CFG).incidents
    assert inc.cause.clear and "sản lượng mỗi điểm bán giảm" in inc.text
    assert "Việc gợi ý:" in inc.text


def test_factors_moving_against_each_other_give_no_cause(tmp_path):
    # Sales +40% while outlets -20%: units per outlet rise by 75%, outlets pull the other way.
    store = make_store(tmp_path, {("Central", "MT"): (1_000_000, 1.4, 0.8)})
    (inc,) = build_brief(store, RUN, CFG).incidents
    assert inc.direction == 1 and not inc.cause.clear and inc.cause.main is None
    assert "Việc gợi ý" not in inc.text and "Nguyên nhân chưa đủ chắc" in inc.text


def test_data_problem_is_one_line_and_clean_scopes_still_run(tmp_path):
    scopes = {("HCMC", "TT"): FLAT, ("Central", "MT"): (1_000_000, 0.5, 0.5)}
    store = make_store(tmp_path, scopes, drop_day=date(2026, 11, 12))
    brief = build_brief(store, RUN, CFG)
    (line,) = brief.data_lines
    assert "NPP-HCMC-01" in line and line in brief.text
    assert [(i.region, i.channel) for i in brief.incidents] == [("Central", "MT")]


def test_older_data_problems_are_one_summary_line(tmp_path):
    scopes = {("HCMC", "TT"): FLAT, ("Central", "MT"): FLAT}
    store = make_store(tmp_path, scopes, drop_day=date(2026, 11, 3))  # the week before
    brief = build_brief(store, RUN, CFG)
    assert brief.data_lines == ("Ngoài ra 1 lỗi dữ liệu cũ hơn đã được loại khỏi phép tính.",)


def test_scope_with_a_bad_day_this_week_is_not_assessed(tmp_path):
    scopes = {("Central", "MT"): (1_000_000, 0.5, 0.5), ("Hanoi", "MT"): (1_000_000, 0.5, 0.5)}
    store = make_store(tmp_path, scopes, gap_day=date(2026, 11, 12))
    brief = build_brief(store, RUN, CFG)
    assert "Central MT: chưa đánh giá được tuần này vì lỗi dữ liệu." in brief.data_lines
    assert [(i.region, i.channel) for i in brief.incidents] == [("Hanoi", "MT")]


def test_a_day_loaded_twice_is_counted_once_and_the_scope_still_assessed(tmp_path):
    scopes = {("Central", "MT"): (1_000_000, 0.5, 0.5), ("Hanoi", "MT"): (1_000_000, 0.5, 0.5)}
    store = make_store(tmp_path, scopes, dup_day=date(2026, 11, 12))
    brief = build_brief(store, RUN, CFG)
    assert any("chỉ tính một bản" in line for line in brief.data_lines)
    assert sorted((i.region, i.channel) for i in brief.incidents) == [
        ("Central", "MT"),
        ("Hanoi", "MT"),
    ]


def test_skus_of_one_scope_are_one_incident(tmp_path):
    skus = ("RTD-180", "RTD-110", "PWD-BAG285")
    store = make_store(tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.5)}, skus=skus)
    (inc,) = build_brief(store, RUN, CFG).incidents
    assert inc.skus == tuple(sorted(skus))
    assert "Central MT (3 SKU)" in inc.text
    assert inc.actual == pytest.approx(3 * 3_500_000)
    assert inc.baseline == pytest.approx(3 * 7_000_000)
    assert inc.gap_vnd == pytest.approx(3 * 3_500_000)
    assert inc.change_pct == pytest.approx(-0.5)


# Two SKUs of one scope, both down 50%: A through outlets alone, B through units per outlet alone.
SPLIT = {"RTD-180": (0.5, 0.5), "RTD-110": (0.5, 1.0)}


def test_skus_with_different_causes_are_still_one_incident(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): FLAT}, skus=tuple(SPLIT), sku_factors=SPLIT)
    (inc,) = build_brief(store, RUN, CFG).incidents
    assert inc.skus == ("RTD-110", "RTD-180") and "Central MT (2 SKU)" in inc.text


def test_the_cause_is_the_groups_not_one_skus(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): FLAT}, skus=tuple(SPLIT), sku_factors=SPLIT)
    (inc,) = build_brief(store, RUN, CFG).incidents
    # per week, summed over both SKUs: value 14M -> 7M, outlet-days 1400 -> 1050, units 140 -> 70
    group = explain_change(
        "net_value_vnd",
        {"net_value_vnd": 7e6, "buying_outlets": 1050, "units": 70},
        {"net_value_vnd": 14e6, "buying_outlets": 1400, "units": 140},
        clear_share=CFG["clear_share"],
    )
    assert not group.clear  # outlets 41%, units per outlet 59%: neither leads
    assert inc.cause == group
    assert inc.text.endswith("Nguyên nhân chưa đủ chắc để kết luận.")
    assert "Việc gợi ý" not in inc.text and "chủ yếu do" not in inc.text


def test_too_few_weeks_with_every_sku_says_the_cause_is_not_clear(tmp_path):
    # RTD-110 has no sales in the 11 weeks before last week: only one week of the 12 before has
    # both SKUs, fewer than the l4w baseline needs, so the group has no cause split. The figures
    # of the incident do not depend on it.
    skus = ("RTD-180", "RTD-110")
    make_store(tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.5)}, skus=skus)
    sales = tmp_path / "sales_daily.csv"
    gone = tuple(str(LAST_WEEK - timedelta(days=d)) + "," for d in range(8, 8 + 7 * 11))
    kept = [
        line
        for line in sales.read_text(encoding="utf-8").splitlines(keepends=True)
        if not (",RTD-110," in line and line.startswith(gone))
    ]
    sales.write_text("".join(kept), encoding="utf-8")
    (inc,) = build_brief(Store(raw_dir=tmp_path), RUN, CFG).incidents  # read the edited file
    assert inc.skus == tuple(sorted(skus)) and inc.cause is None
    assert inc.actual == pytest.approx(2 * 3_500_000)
    assert inc.baseline == pytest.approx(2 * 7_000_000)
    assert inc.gap_vnd == pytest.approx(2 * 3_500_000)
    assert "Nguyên nhân chưa đủ chắc" in inc.text
    assert "Việc gợi ý" not in inc.text and "chủ yếu do" not in inc.text


def test_a_price_led_drop_names_the_price(tmp_path):
    # Value falls to 70%, units and outlets stay flat: all of the drop is the net price per unit.
    store = make_store(
        tmp_path, {("Central", "MT"): (1_000_000, 0.7, 1.0)}, price={("Central", "MT"): 0.7}
    )
    value = next(i for i in build_brief(store, RUN, CFG).incidents if i.metric == "value")
    assert value.cause.main == "price" and value.cause.clear
    assert "chủ yếu do giá bán thuần mỗi đơn vị giảm" in value.text
    action, recipient = _ACTIONS["price"]
    assert f"Việc gợi ý: {action} (gửi {recipient})." in value.text


def test_an_unclear_sku_and_a_clear_sku_give_one_cause_line(tmp_path):
    # RTD-180 alone: outlets 70%, no cause. RTD-110 alone: units per outlet. Together: per outlet.
    mixed = {"RTD-180": (0.5, 0.7), "RTD-110": (0.5, 1.0)}
    store = make_store(tmp_path, {("Central", "MT"): FLAT}, skus=tuple(mixed), sku_factors=mixed)
    (inc,) = build_brief(store, RUN, CFG).incidents
    assert inc.cause.main == "per_outlet" and inc.cause.clear
    assert inc.text.count("Việc gợi ý") == 1 and inc.text.count("chủ yếu do") == 1
    assert "chưa đủ chắc" not in inc.text


def _week(outlets, units, value):
    return {"net_value_vnd": value, "buying_outlets": outlets, "units": units}


def test_the_cause_is_split_against_clean_weeks_not_the_dirty_ones_just_before():
    now = date(2026, 11, 9)
    ago = lambda i: now - timedelta(weeks=i)  # noqa: E731
    normal, hurt = _week(100, 1000, 100_000), _week(50, 500, 50_000)  # outlets halve
    # an incident open for 4 weeks: the weeks before are as low as this one
    weeks = {ago(i): hurt if i <= 4 else normal for i in range(0, 13)}
    clean = frozenset(ago(i) for i in range(5, 13))
    split, rose = _cause(weeks, now, clean, 0.6)
    assert split.main == "outlets" and split.clear and not rose
    assert split.outlets_share == pytest.approx(1.0)


def test_the_cause_needs_two_clean_weeks_in_the_twelve_before():
    now = date(2026, 11, 9)
    weeks = {now - timedelta(weeks=i): _week(100, 1000, 100_000) for i in range(0, 13)}
    one = frozenset({now - timedelta(weeks=12)})
    two = frozenset({now - timedelta(weeks=12), now - timedelta(weeks=1)})
    assert _cause(weeks, now, one, 0.6) is None
    assert _cause(weeks, now, two, 0.6) is not None
    assert _cause({k: v for k, v in weeks.items() if k != now}, now, two, 0.6) is None


def test_a_zero_week_is_not_computable_so_there_is_no_cause():
    now = date(2026, 11, 9)
    weeks = {now - timedelta(weeks=i): _week(100, 1000, 100_000) for i in range(1, 13)}
    weeks[now] = _week(0, 0, 0)  # nothing sold this week
    assert _cause(weeks, now, frozenset(weeks), 0.6) is None


def test_two_regions_are_two_incidents(tmp_path):
    scopes = {("Central", "MT"): FLAT, ("Hanoi", "MT"): FLAT}
    store = make_store(tmp_path, scopes, skus=tuple(SPLIT), sku_factors=SPLIT)
    brief = build_brief(store, RUN, CFG)
    assert sorted((i.region, i.skus) for i in brief.incidents) == [
        ("Central", ("RTD-110", "RTD-180")),
        ("Hanoi", ("RTD-110", "RTD-180")),
    ]


def test_incident_says_which_week_it_has_been_open_since(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.5)}, down_weeks=3)
    (inc,) = build_brief(store, RUN, CFG).incidents
    assert inc.start_week == date(2026, 10, 26)
    assert "đang mở từ tuần 26/10" in inc.text
    (tmp_path / "b").mkdir()
    just_now = make_store(tmp_path / "b", {("Central", "MT"): (1_000_000, 0.5, 0.5)})
    (new,) = build_brief(just_now, RUN, CFG).incidents
    assert new.start_week == LAST_WEEK


def test_net_price_drop_is_a_price_incident_ranked_by_money(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): FLAT}, price={("Central", "MT"): 0.7})
    (inc,) = build_brief(store, RUN, CFG).incidents
    assert (inc.metric, inc.direction, inc.skus) == ("price", -1, ("RTD-180",))
    assert inc.actual == pytest.approx(7_000_000)  # the week's units at the actual price
    assert inc.baseline == pytest.approx(10_000_000)  # the same units at the baseline price
    assert inc.change_pct == pytest.approx(-0.3, abs=1e-4)  # units are rounded to 4 places
    assert inc.gap_vnd == pytest.approx(3_000_000, rel=1e-4)  # |baseline price - price| x units
    assert inc.cause is None
    assert inc.text == (
        "Giá bán thuần Central MT (RTD-180) tuần 09/11–15/11 giảm 30,0% so với mức nền, "
        "ngoài lịch khuyến mãi, đang mở từ tuần 09/11. Việc gợi ý: Kiểm tra giá niêm yết, mức "
        "chiết khấu và khuyến mãi đang chạy (gửi ASM, brand team)."
    )


def test_price_drop_during_a_promotion_is_expected_not_an_incident(tmp_path):
    promo = "P1,2026-11-05,2026-11-12,MT,Central,RTD-180,buy_x_get_y,13,nestle\n"
    store = make_store(
        tmp_path, {("Central", "MT"): FLAT, ("Hanoi", "MT"): FLAT}, promo,
        price={("Central", "MT"): 0.7, ("Hanoi", "MT"): 0.7},
    )  # fmt: skip
    brief = build_brief(store, RUN, CFG)
    assert [(i.region, i.metric) for i in brief.incidents] == [("Hanoi", "price")]
    (line,) = brief.expected
    assert "Central MT" in line and "giá bán thuần giảm 30,0%" in line and "khuyến mãi" in line


def test_promotion_matches_with_different_open_weeks_are_one_recorded_line(tmp_path):
    # Both SKUs rise through the promotion, RTD-180 for two weeks and RTD-110 for one: two groups
    # that differ only by start week. The printed line has no start week, so it must be one line.
    promo = "P1,2026-10-26,2026-11-12,MT,Central,RTD-180|RTD-110,buy_x_get_y,13,nestle\n"
    store = make_store(
        tmp_path, {("Central", "MT"): FLAT}, promo, skus=("RTD-180", "RTD-110"),
        sku_factors={"RTD-180": (1.5, 1.0), "RTD-110": (2.0, 1.0)},
        sku_weeks={"RTD-180": 2, "RTD-110": 1},
    )  # fmt: skip
    brief = build_brief(store, RUN, CFG)
    assert brief.incidents == ()
    (line,) = brief.expected
    assert "Central MT" in line and "doanh số tăng 75,0%" in line  # (10.5M + 14M) / 14M - 1


def test_a_promotion_for_another_sku_does_not_excuse_the_series(tmp_path):
    promo = "P1,2026-11-05,2026-11-12,MT,Central,RTD-110,buy_x_get_y,13,nestle\n"
    scopes = {("Central", "MT"): (1_000_000, 1.5, 1.5)}
    brief = build_brief(make_store(tmp_path, scopes, promo), RUN, CFG)
    assert [(i.region, i.metric, i.direction) for i in brief.incidents] == [("Central", "value", 1)]
    assert brief.expected == ()


def test_a_tet_week_has_no_incidents_and_says_so(tmp_path):
    tet_week = date(2026, 2, 16)  # holds 17/02
    run = tet_week + timedelta(days=7)
    store = make_store(
        tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.5)}, last_week=tet_week, until=run
    )
    brief = build_brief(store, run, CFG | {"run_date": run})
    assert (brief.week_start, brief.incidents) == (tet_week, ())
    assert "Tuần Tết: không so sánh doanh số tuần này." in brief.text
    assert "Không có sự cố nào qua cổng tin cậy." not in brief.text


def test_runs_on_the_real_data():
    cfg = config()["watch"]
    brief = build_brief(Store(), cfg["run_date"], cfg)
    assert len(brief.incidents) <= 3
    assert brief.text
