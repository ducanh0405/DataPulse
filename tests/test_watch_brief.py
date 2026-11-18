"""Watch brief: scopes that pass the confidence gate become at most 3 incidents, ranked by money."""

from __future__ import annotations

import shutil
from datetime import date, timedelta

import pytest

from app.share import audit, settings
from app.share.settings import config
from app.share.store import RAW, TABLES, Store
from app.share.wording import number, use
from app.watch.brief import _cause, build_brief
from app.watch.cause import _actions, explain_change
from tests.test_wording import VIETNAMESE_LETTER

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
    brief = build_brief(store, RUN, CFG, tmp_path)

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
    # MT has no distributor: the step does not name one
    assert "Kiểm tra tồn kho và giao hàng tại đầu mối kênh (gửi RSM/ASM vùng)." in inc.text
    assert "NPP" not in inc.text
    assert "1." in brief.text and inc.text in brief.text
    assert "Bản tin sáng 16/11/2026 — tuần 09/11–15/11/2026" in brief.text


def add_second_npp(tmp_path, factor):
    """HCMC TT gets NPP-HCMC-02: the rows of NPP-HCMC-01 (itself down to half in the last week),
    with the last week's figures times `factor`."""
    sales = tmp_path / "sales_daily.csv"
    lines = sales.read_text(encoding="utf-8").splitlines()
    extra = []
    for line in lines[1:]:
        if line.endswith(",NPP-HCMC-01"):
            f = line.split(",")
            if date.fromisoformat(f[0]) >= LAST_WEEK:
                f[5], f[6], f[7] = (f"{float(x) * factor:.4f}" for x in f[5:8])
            extra.append(",".join(f[:-1]) + ",NPP-HCMC-02")
    sales.write_text("\n".join([*lines, *extra]) + "\n", encoding="utf-8")
    return Store(raw_dir=tmp_path)  # read the edited file


@pytest.mark.parametrize(
    ("factor", "npp"),
    [(1.2, "NPP-HCMC-01"), (0.8, "NPP-HCMC-02")],  # outlets 50 vs 60 a day, then 50 vs 40
)
def test_tt_outlets_step_names_the_distributor_that_lost_most_outlets(tmp_path, factor, npp):
    make_store(tmp_path, {("HCMC", "TT"): (1_000_000, 0.5, 0.5)})
    (inc,) = build_brief(add_second_npp(tmp_path, factor), RUN, CFG, tmp_path).incidents
    assert inc.cause.main == "outlets" and inc.cause.clear
    assert f"Việc gợi ý: Kiểm tra tồn kho và giao hàng của {npp} (gửi RSM/ASM vùng)." in inc.text
    assert "NPP đó" not in inc.text and "đầu mối kênh" not in inc.text


def test_tt_outlets_step_without_a_distributor_does_not_name_one(tmp_path):
    make_store(tmp_path, {("HCMC", "TT"): (1_000_000, 0.5, 0.5)})
    sales = tmp_path / "sales_daily.csv"
    sales.write_text(sales.read_text(encoding="utf-8").replace(",NPP-HCMC-01", ","), "utf-8")
    (inc,) = build_brief(Store(raw_dir=tmp_path), RUN, CFG, tmp_path).incidents
    assert inc.cause.main == "outlets" and inc.cause.clear
    assert "Kiểm tra tồn kho và giao hàng tại đầu mối kênh (gửi RSM/ASM vùng)." in inc.text
    assert "NPP" not in inc.text


def test_flat_scope_gives_no_incident(tmp_path):
    brief = build_brief(make_store(tmp_path, {("Central", "MT"): FLAT}), RUN, CFG, tmp_path)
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
    brief = build_brief(make_store(tmp_path, scopes), RUN, CFG, tmp_path)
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
    brief = build_brief(make_store(tmp_path, scopes, promo), RUN, CFG, tmp_path)
    assert [(i.region, i.direction) for i in brief.incidents] == [("Hanoi", 1)]  # no promotion
    assert "tăng 50,0%" in brief.incidents[0].text
    (line,) = brief.expected
    assert "Central MT" in line and "khuyến mãi" in line
    assert line in brief.text


def test_main_cause_is_named_only_when_clear(tmp_path):
    # Sales halve, outlets fall to 70%, units follow sales: log(0.7) / log(0.5) = 0.51, neither
    # outlets nor units per outlet leads.
    unclear = make_store(tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.7)})
    (inc,) = build_brief(unclear, RUN, CFG, tmp_path).incidents
    assert not inc.cause.clear and inc.cause.main is None
    assert "chủ yếu do" not in inc.text and "Việc gợi ý" not in inc.text
    assert "Nguyên nhân chưa đủ chắc để kết luận (" in inc.text
    assert "Việc gợi ý" not in build_brief(unclear, RUN, CFG, tmp_path).text
    # Sales halve, outlets unchanged: all of it is units per outlet.
    (tmp_path / "b").mkdir()
    clear = make_store(tmp_path / "b", {("Central", "MT"): (1_000_000, 0.5, 1.0)})
    (inc,) = build_brief(clear, RUN, CFG, tmp_path).incidents
    assert inc.cause.clear and "sản lượng mỗi điểm bán giảm" in inc.text
    assert "Việc gợi ý:" in inc.text


def test_factors_moving_against_each_other_give_no_cause(tmp_path):
    # Sales +40% while outlets -20%: units per outlet rise by 75%, outlets pull the other way.
    store = make_store(tmp_path, {("Central", "MT"): (1_000_000, 1.4, 0.8)})
    (inc,) = build_brief(store, RUN, CFG, tmp_path).incidents
    assert inc.direction == 1 and not inc.cause.clear and inc.cause.main is None
    assert "Việc gợi ý" not in inc.text and "Nguyên nhân chưa đủ chắc" in inc.text


def test_unclear_cause_shows_the_share_of_each_factor(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.7)})
    (inc,) = build_brief(store, RUN, CFG, tmp_path).incidents
    assert not inc.cause.clear
    with use("vi"):
        pct = lambda share: number(share * 100, 1) + "%"  # noqa: E731
        expected = (
            "Nguyên nhân chưa đủ chắc để kết luận "
            f"(số điểm bán có mua {pct(inc.cause.outlets_share)}, "
            f"sản lượng mỗi điểm bán {pct(inc.cause.per_outlet_share)}, "
            f"giá thuần {pct(inc.cause.price_share)})."
        )
    assert inc.text.endswith(expected)
    assert "Việc gợi ý" not in inc.text


def test_data_problem_is_one_line_and_clean_scopes_still_run(tmp_path):
    scopes = {("HCMC", "TT"): FLAT, ("Central", "MT"): (1_000_000, 0.5, 0.5)}
    store = make_store(tmp_path, scopes, drop_day=date(2026, 11, 12))
    brief = build_brief(store, RUN, CFG, tmp_path)
    (line,) = brief.data_lines
    assert "NPP-HCMC-01" in line and line in brief.text
    assert [(i.region, i.channel) for i in brief.incidents] == [("Central", "MT")]


def test_older_data_problems_are_one_summary_line(tmp_path):
    scopes = {("HCMC", "TT"): FLAT, ("Central", "MT"): FLAT}
    store = make_store(tmp_path, scopes, drop_day=date(2026, 11, 3))  # the week before
    brief = build_brief(store, RUN, CFG, tmp_path)
    assert brief.data_lines == ("Ngoài ra 1 lỗi dữ liệu cũ hơn đã được loại khỏi phép tính.",)


def test_scope_with_a_bad_day_this_week_is_not_assessed(tmp_path):
    scopes = {("Central", "MT"): (1_000_000, 0.5, 0.5), ("Hanoi", "MT"): (1_000_000, 0.5, 0.5)}
    store = make_store(tmp_path, scopes, gap_day=date(2026, 11, 12))
    brief = build_brief(store, RUN, CFG, tmp_path)
    assert "Central MT: chưa đánh giá được tuần này vì lỗi dữ liệu." in brief.data_lines
    assert [(i.region, i.channel) for i in brief.incidents] == [("Hanoi", "MT")]


def test_a_day_loaded_twice_is_counted_once_and_the_scope_still_assessed(tmp_path):
    scopes = {("Central", "MT"): (1_000_000, 0.5, 0.5), ("Hanoi", "MT"): (1_000_000, 0.5, 0.5)}
    store = make_store(tmp_path, scopes, dup_day=date(2026, 11, 12))
    brief = build_brief(store, RUN, CFG, tmp_path)
    assert any("chỉ tính một bản" in line for line in brief.data_lines)
    assert sorted((i.region, i.channel) for i in brief.incidents) == [
        ("Central", "MT"),
        ("Hanoi", "MT"),
    ]


def test_skus_of_one_scope_are_one_incident(tmp_path):
    skus = ("RTD-180", "RTD-110", "PWD-BAG285")
    store = make_store(tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.5)}, skus=skus)
    (inc,) = build_brief(store, RUN, CFG, tmp_path).incidents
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
    (inc,) = build_brief(store, RUN, CFG, tmp_path).incidents
    assert inc.skus == ("RTD-110", "RTD-180") and "Central MT (2 SKU)" in inc.text


def test_the_cause_is_the_groups_not_one_skus(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): FLAT}, skus=tuple(SPLIT), sku_factors=SPLIT)
    (inc,) = build_brief(store, RUN, CFG, tmp_path).incidents
    # per week, summed over both SKUs: value 14M -> 7M, outlet-days 1400 -> 1050, units 140 -> 70
    group = explain_change(
        "net_value_vnd",
        {"net_value_vnd": 7e6, "buying_outlets": 1050, "units": 70},
        {"net_value_vnd": 14e6, "buying_outlets": 1400, "units": 140},
        clear_share=CFG["clear_share"],
    )
    assert not group.clear  # outlets 41%, units per outlet 59%: neither leads
    assert inc.cause == group
    assert "Nguyên nhân chưa đủ chắc để kết luận (" in inc.text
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
    (inc,) = build_brief(
        Store(raw_dir=tmp_path), RUN, CFG, tmp_path
    ).incidents  # read the edited file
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
    value = next(i for i in build_brief(store, RUN, CFG, tmp_path).incidents if i.metric == "value")
    assert value.cause.main == "price" and value.cause.clear
    assert "chủ yếu do giá bán thuần mỗi đơn vị giảm" in value.text
    action, recipient = _actions()["price"]
    assert f"Việc gợi ý: {action} (gửi {recipient})." in value.text


def test_an_unclear_sku_and_a_clear_sku_give_one_cause_line(tmp_path):
    # RTD-180 alone: outlets 70%, no cause. RTD-110 alone: units per outlet. Together: per outlet.
    mixed = {"RTD-180": (0.5, 0.7), "RTD-110": (0.5, 1.0)}
    store = make_store(tmp_path, {("Central", "MT"): FLAT}, skus=tuple(mixed), sku_factors=mixed)
    (inc,) = build_brief(store, RUN, CFG, tmp_path).incidents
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
    brief = build_brief(store, RUN, CFG, tmp_path)
    assert sorted((i.region, i.skus) for i in brief.incidents) == [
        ("Central", ("RTD-110", "RTD-180")),
        ("Hanoi", ("RTD-110", "RTD-180")),
    ]


def test_incident_says_which_week_it_has_been_open_since(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.5)}, down_weeks=3)
    (inc,) = build_brief(store, RUN, CFG, tmp_path).incidents
    assert inc.start_week == date(2026, 10, 26)
    assert "đang mở từ tuần 26/10" in inc.text
    (tmp_path / "b").mkdir()
    just_now = make_store(tmp_path / "b", {("Central", "MT"): (1_000_000, 0.5, 0.5)})
    (new,) = build_brief(just_now, RUN, CFG, tmp_path).incidents
    assert new.start_week == LAST_WEEK


def test_net_price_drop_is_a_price_incident_ranked_by_money(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): FLAT}, price={("Central", "MT"): 0.7})
    (inc,) = build_brief(store, RUN, CFG, tmp_path).incidents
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
    brief = build_brief(store, RUN, CFG, tmp_path)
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
    brief = build_brief(store, RUN, CFG, tmp_path)
    assert brief.incidents == ()
    (line,) = brief.expected
    assert "Central MT" in line and "doanh số tăng 75,0%" in line  # (10.5M + 14M) / 14M - 1


def test_a_promotion_for_another_sku_does_not_excuse_the_series(tmp_path):
    promo = "P1,2026-11-05,2026-11-12,MT,Central,RTD-110,buy_x_get_y,13,nestle\n"
    scopes = {("Central", "MT"): (1_000_000, 1.5, 1.5)}
    brief = build_brief(make_store(tmp_path, scopes, promo), RUN, CFG, tmp_path)
    assert [(i.region, i.metric, i.direction) for i in brief.incidents] == [("Central", "value", 1)]
    assert brief.expected == ()


def test_a_tet_week_has_no_incidents_and_says_so(tmp_path):
    tet_week = date(2026, 2, 16)  # holds 17/02
    run = tet_week + timedelta(days=7)
    store = make_store(
        tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.5)}, last_week=tet_week, until=run
    )
    brief = build_brief(store, run, CFG | {"run_date": run}, tmp_path)
    assert (brief.week_start, brief.incidents) == (tet_week, ())
    assert "Tuần Tết: không so sánh doanh số tuần này." in brief.text
    assert "Không có sự cố nào qua cổng tin cậy." not in brief.text


def test_runs_on_the_real_data(tmp_path):
    cfg = config()["watch"]
    brief = build_brief(Store(), cfg["run_date"], cfg, tmp_path)
    assert len(brief.incidents) <= 3
    assert brief.text


def spike_last_year(tmp_path, region, channel, factor=1.15):
    """Raise the week a year before LAST_WEEK for one scope: only the yoy baseline moves, so
    this week is below one baseline (-13%) and in line with the other two."""
    sales = tmp_path / "sales_daily.csv"
    days = tuple(f"2025-11-{d}," for d in range(10, 17))  # 10-16/11/2025
    rows = []
    for line in sales.read_text(encoding="utf-8").splitlines(keepends=True):
        if line.startswith(days) and f",{region},{channel}," in line:
            f = line.split(",")
            f[6], f[7] = f"{float(f[6]) * factor:.4f}", f"{float(f[7]) * factor:.0f}"
            line = ",".join(f)
        rows.append(line)
    sales.write_text("".join(rows), encoding="utf-8")


def weak_store(tmp_path, scopes, weak) -> Store:
    make_store(tmp_path, scopes)
    for region, channel in weak:
        spike_last_year(tmp_path, region, channel)
    return Store(raw_dir=tmp_path)  # read the edited file


def test_no_weak_signal_prints_no_line_and_the_log_holds_the_brief(tmp_path):
    brief = build_brief(make_store(tmp_path, {("Central", "MT"): FLAT}), RUN, CFG, tmp_path)
    assert brief.weak_signals == 0
    assert "tín hiệu chưa đủ chắc" not in brief.text
    (record,) = audit.read(tmp_path)
    assert (record["type"], record["log_id"]) == ("brief", brief.log_id)
    assert brief.log_id.startswith("B-") and len(brief.log_id.split("-")[-1]) == 4
    assert record["content"] == brief.text and record["passed_gate"] is True


def test_one_weak_signal_is_logged_and_named_in_the_brief_not_alerted(tmp_path):
    store = weak_store(tmp_path, {("Central", "MT"): FLAT}, [("Central", "MT")])
    brief = build_brief(store, RUN, CFG, tmp_path)
    assert brief.incidents == () and brief.weak_signals == 1
    (weak,) = (r for r in audit.read(tmp_path) if r["type"] == "weak_signal")
    assert weak["passed_gate"] is False and weak["log_id"].startswith("W-")
    assert f"1 tín hiệu chưa đủ chắc, mã nhật ký {weak['log_id']}" in brief.text
    assert "Không có sự cố nào qua cổng tin cậy." in brief.text
    assert (
        weak["params"]["key"] == ["Central", "MT", "RTD-180"]
        and weak["params"]["metric"] == "value"
    )


def test_several_weak_signals_and_an_alert_are_all_in_the_log(tmp_path):
    scopes = {
        ("Central", "MT"): (1_000_000, 0.5, 0.5),  # a real drop: an alert
        ("Hanoi", "MT"): FLAT,
        ("Hanoi", "OOH"): FLAT,
    }
    store = weak_store(tmp_path, scopes, [("Hanoi", "MT"), ("Hanoi", "OOH")])
    brief = build_brief(store, RUN, CFG, tmp_path)
    records = audit.read(tmp_path)
    by_type = {t: [r for r in records if r["type"] == t] for t in ("alert", "weak_signal", "brief")}
    (alert,) = by_type["alert"]
    (inc,) = brief.incidents
    assert (alert["log_id"], alert["passed_gate"], alert["content"]) == (inc.log_id, True, inc.text)
    assert brief.weak_signals == len(by_type["weak_signal"]) == 2
    assert all(r["passed_gate"] is False for r in by_type["weak_signal"])
    ids = [r["log_id"] for r in by_type["weak_signal"]]
    assert f"2 tín hiệu chưa đủ chắc, mã nhật ký {', '.join(ids)}" in brief.text
    assert "xem nhật ký" not in brief.text  # nothing left out: no pointer to the log
    assert not any(i in inc.text for i in ids)  # weak signals are not in the alert list
    assert [r["log_id"] for r in by_type["brief"]] == [brief.log_id]
    assert len({r["log_id"] for r in records}) == len(records)  # every record has its own code


def test_more_than_three_weak_signals_print_the_first_three_codes_only(tmp_path):
    weak = [("Central", "MT"), ("Hanoi", "MT"), ("Hanoi", "OOH"), ("Central", "OOH")]
    brief = build_brief(weak_store(tmp_path, dict.fromkeys(weak, FLAT), weak), RUN, CFG, tmp_path)
    records = audit.read(tmp_path)
    ids = [r["log_id"] for r in records if r["type"] == "weak_signal"]
    assert brief.weak_signals == len(ids) == 4
    assert f"4 tín hiệu chưa đủ chắc, mã nhật ký {', '.join(ids[:3])} … xem nhật ký" in brief.text
    assert ids[3] not in brief.text
    (brief_record,) = (r for r in records if r["type"] == "brief")
    assert brief_record["result"]["weak_signals"] == ids  # the log keeps all of them


def test_fresh_data_prints_the_source_line_and_no_warning(tmp_path):
    brief = build_brief(make_store(tmp_path, {("Central", "MT"): FLAT}), RUN, CFG, tmp_path)
    assert [(s["name"], s["label"], s["through"], s["stale"]) for s in brief.sources] == [
        ("sales_daily", "Doanh số", date(2026, 11, 15), False)
    ]
    assert "Nguồn: Doanh số đến 15/11" in brief.text
    assert "chưa cập nhật" not in brief.text
    (record,) = audit.read(tmp_path)
    assert record["params"]["sources"] == [
        {"name": "sales_daily", "label": "Doanh số", "through": "2026-11-15", "stale": False}
    ]


def test_stale_data_warns_with_the_source_and_date_and_never_says_no_incident(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): FLAT}, until=date(2026, 11, 15))
    brief = build_brief(store, RUN, CFG, tmp_path)  # data ends Saturday 14/11, a day short
    assert brief.sources[0]["through"] == date(2026, 11, 14) and brief.sources[0]["stale"]
    assert "Nguồn: Doanh số đến 14/11" in brief.text
    assert "Doanh số: dữ liệu chưa cập nhật, mới đến 14/11." in brief.text
    assert "Không có sự cố nào qua cổng tin cậy." not in brief.text


def test_stale_data_still_prints_the_real_alerts(tmp_path):
    store = make_store(
        tmp_path, {("Central", "MT"): (1_000_000, 0.5, 0.5)}, until=date(2026, 11, 15)
    )
    brief = build_brief(store, RUN, CFG, tmp_path)
    (inc,) = brief.incidents
    assert f"1. {inc.text}" in brief.text
    assert "Doanh số: dữ liệu chưa cập nhật, mới đến 14/11." in brief.text


# --- the brief in English: same data, same figures, the words and the number format differ ---


def _english(brief):
    """The text of a brief written in English, every line of it free of Vietnamese letters."""
    pieces = [brief.text, *brief.data_lines, *brief.expected, *(i.text for i in brief.incidents)]
    pieces += [s["label"] for s in brief.sources]
    for s in pieces:
        assert not VIETNAMESE_LETTER.search(s), s
    return brief.text


def test_english_brief_names_the_source_the_weak_signal_and_each_next_step(tmp_path):
    scopes = {
        ("HCMC", "TT"): (1_000_000, 0.5, 0.5),  # a distributor to name
        ("Central", "MT"): (1_000_000, 0.5, 0.5),  # none to name
        ("Hanoi", "MT"): (1_000_000, 0.5, 0.7),  # no clear cause
        ("Hanoi", "OOH"): FLAT,  # one baseline moves: a weak signal
    }
    store = weak_store(tmp_path, scopes, [("Hanoi", "OOH")])
    brief = build_brief(store, RUN, CFG, tmp_path, lang="en")
    text = _english(brief)
    assert brief.lang == "en" and len(brief.incidents) == 3
    assert "Morning brief 16 Nov 2026 — week 9 Nov–15 Nov 2026" in text
    assert "Source: Sales value through 15 Nov" in text
    by_region = {i.region: i.text for i in brief.incidents}
    assert by_region["HCMC"] == (
        "Sales value HCMC TT (RTD-180), week 9 Nov–15 Nov, fell 50.0% vs baseline, mainly "
        "because outlet purchases fell, open since the week of 9 Nov. Suggested action: Check "
        "stock and delivery for NPP-HCMC-01 (send to Regional RSM/ASM)."
    )
    assert "Check stock and delivery at the channel's focal point (send to" in by_region["Central"]
    assert "NPP" not in by_region["Central"]
    assert by_region["Hanoi"].startswith("Sales value Hanoi MT (RTD-180), week 9 Nov–15 Nov, fell")
    assert "The cause is not clear enough to conclude (outlet purchases " in by_region["Hanoi"]
    assert ", rate of sale " in by_region["Hanoi"] and ", average net price " in by_region["Hanoi"]
    (weak,) = (r for r in audit.read(tmp_path) if r["type"] == "weak_signal")
    assert f"Weak signals not alerted: 1, log IDs {weak['log_id']}" in text


def test_english_brief_with_stale_data_says_so_and_never_no_incident(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): FLAT}, until=date(2026, 11, 15))
    text = _english(build_brief(store, RUN, CFG, tmp_path, lang="en"))
    assert "Source: Sales value through 14 Nov" in text
    assert "Sales value: data not up to date, only through 14 Nov." in text
    assert "No incident passed the confidence gate." not in text


def test_english_brief_with_no_incident_and_in_a_tet_week(tmp_path):
    flat = make_store(tmp_path, {("Central", "MT"): FLAT})
    assert "No incident passed the confidence gate." in _english(
        build_brief(flat, RUN, CFG, tmp_path, lang="en")
    )
    (tmp_path / "b").mkdir()
    tet_week = date(2026, 2, 16)
    run = tet_week + timedelta(days=7)
    tet = make_store(tmp_path / "b", {("Central", "MT"): FLAT}, last_week=tet_week, until=run)
    text = _english(build_brief(tet, run, CFG | {"run_date": run}, tmp_path, lang="en"))
    assert "Tet week: no comparison of this week's sales." in text


def test_english_data_problem_lines_are_english_even_though_the_gate_runs_first(tmp_path):
    scopes = {("HCMC", "TT"): FLAT, ("Central", "MT"): FLAT}
    store = make_store(
        tmp_path, scopes, drop_day=date(2026, 11, 12), gap_day=date(2026, 11, 12),
        dup_day=date(2026, 11, 3),
    )  # fmt: skip
    brief = build_brief(store, RUN, CFG, tmp_path, lang="en")
    _english(brief)
    assert any("NPP-HCMC-01" in line for line in brief.data_lines)
    assert "Central MT: this week cannot be assessed because of a data problem." in brief.data_lines
    assert brief.data_lines[-1] == "Also, older data problems left out of the figures: 1."


def test_english_price_incident_and_promotion_line(tmp_path):
    promo = "P1,2026-11-05,2026-11-12,MT,Central,RTD-180,buy_x_get_y,13,nestle\n"
    price = {("Central", "MT"): 0.7, ("Hanoi", "MT"): 0.7}
    scopes = {("Central", "MT"): FLAT, ("Hanoi", "MT"): FLAT}
    brief = build_brief(make_store(tmp_path, scopes, promo, price=price), RUN, CFG, tmp_path, "en")
    text = _english(brief)
    (inc,) = brief.incidents
    assert inc.text == (
        "Average net price Hanoi MT (RTD-180), week 9 Nov–15 Nov, fell 30.0% vs baseline, outside "
        "the promotion calendar, open since the week of 9 Nov. Suggested action: Check list "
        "price, discount level and running promotions (send to ASM, brand team)."
    )
    assert "Recorded, not alerted (matches a running promotion):" in text
    assert brief.expected == (
        "Central MT week 9 Nov–15 Nov: average net price down 30.0% in line with a "
        "running promotion, recorded only.",
    )


def test_more_than_three_weak_signals_in_english_point_to_the_log(tmp_path):
    weak = [("Central", "MT"), ("Hanoi", "MT"), ("Hanoi", "OOH"), ("Central", "OOH")]
    store = weak_store(tmp_path, dict.fromkeys(weak, FLAT), weak)
    brief = build_brief(store, RUN, CFG, tmp_path, "en")
    ids = [r["log_id"] for r in audit.read(tmp_path) if r["type"] == "weak_signal"]
    assert f"Weak signals not alerted: 4, log IDs {', '.join(ids[:3])} … see log" in _english(brief)


def test_the_figures_are_the_same_in_both_languages(tmp_path):
    scopes = {("HCMC", "TT"): (1_000_000, 0.5, 0.5), ("Central", "MT"): (1_000_000, 0.5, 0.7)}
    store = make_store(tmp_path, scopes)
    vi = build_brief(store, RUN, CFG, tmp_path, lang="vi")
    en = build_brief(store, RUN, CFG, tmp_path, lang="en")
    assert (vi.lang, en.lang) == ("vi", "en") and vi.text != en.text
    assert len(vi.incidents) == len(en.incidents) == 2
    for v, e in zip(vi.incidents, en.incidents, strict=True):
        assert (v.region, v.channel, v.metric, v.skus) == (e.region, e.channel, e.metric, e.skus)
        assert (v.actual, v.baseline, v.change_pct, v.gap_vnd) == (
            e.actual, e.baseline, e.change_pct, e.gap_vnd,
        )  # fmt: skip
        assert (v.cause.outlets_share, v.cause.per_outlet_share, v.cause.price_share) == (
            e.cause.outlets_share, e.cause.per_outlet_share, e.cause.price_share,
        )  # fmt: skip
    assert "giảm 50,0%" in vi.incidents[0].text and "fell 50.0%" in en.incidents[0].text


def test_the_language_is_in_the_brief_and_in_its_log_record(tmp_path):
    store = make_store(tmp_path, {("Central", "MT"): FLAT})
    for lang in ("vi", "en"):
        brief = build_brief(store, RUN, CFG, tmp_path, lang=lang)
        record = next(r for r in audit.read(tmp_path) if r["log_id"] == brief.log_id)
        assert brief.lang == record["params"]["lang"] == lang


def test_without_lang_the_default_of_the_configuration_is_used(tmp_path, monkeypatch):
    store = make_store(tmp_path, {("Central", "MT"): FLAT})
    monkeypatch.setattr(settings, "config", lambda: {"language": {"default": "en"}})
    assert build_brief(store, RUN, CFG, tmp_path).lang == "en"
    assert build_brief(store, RUN, CFG, tmp_path, lang="vi").lang == "vi"  # the argument wins
    monkeypatch.setattr(settings, "config", lambda: {})  # nothing configured: Vietnamese
    assert build_brief(store, RUN, CFG, tmp_path).lang == "vi"


@pytest.mark.parametrize("configured", [False, True])
def test_an_unknown_language_is_an_error_not_vietnamese(tmp_path, monkeypatch, configured):
    store = make_store(tmp_path, {("Central", "MT"): FLAT})
    if configured:
        monkeypatch.setattr(settings, "config", lambda: {"language": {"default": "fr"}})
    with pytest.raises(ValueError, match="fr"):
        build_brief(store, RUN, CFG, tmp_path, lang=None if configured else "fr")
    assert audit.read(tmp_path) == []  # nothing was logged
