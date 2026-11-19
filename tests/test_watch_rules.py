"""Watch business rules (brief spec section 3, ADR 0002, ADR 0006) on synthetic stores built here.
Gaps left by test_watch_brief.py, test_watch_baseline.py, test_watch_cause.py, test_gate.py."""

from __future__ import annotations

import ast
import itertools
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.gate import gate
from app.share import audit
from app.share.store import RAW, Store
from app.watch.brief import build_brief
from app.watch.cause import explain_change
from tests.test_watch_baseline import value_flags
from tests.test_watch_brief import CFG, FLAT, LAST_WEEK, RUN, make_store
from tests.test_watch_cause import ACTION_PER_OUTLET, BASE, RECIPIENT_PER_OUTLET, mk

needs_data = pytest.mark.skipif(not (RAW / "sales_daily.csv").exists(), reason="data/raw missing")
HALF = (1_000_000, 0.5, 0.5)  # a scope whose sales halve in the last weeks
PROMO = "P1,2026-11-05,2026-11-12,MT,Central,RTD-180,buy_x_get_y,13,nestle\n"
WEEK = timedelta(weeks=1)


# --- 1. a move against the promotion is not excused by it ---------------------------------------


@needs_data
@pytest.mark.parametrize(
    ("scope", "price", "metric", "direction"),
    [(HALF, None, "value", -1), (FLAT, {("Central", "MT"): 1.3}, "price", 1)],
)
def test_a_move_against_the_promotion_is_still_an_incident(
    tmp_path, scope, price, metric, direction
):
    store = make_store(tmp_path, {("Central", "MT"): scope}, PROMO, price=price)
    brief = build_brief(store, RUN, CFG, tmp_path)
    assert [(i.region, i.metric, i.direction) for i in brief.incidents] == [
        ("Central", metric, direction)
    ]
    assert brief.expected == ()


# --- 2. incidents merge on the start week -------------------------------------------------------


@needs_data
@pytest.mark.parametrize(
    ("down_weeks", "incidents"),
    [
        (
            {"RTD-180": 3, "RTD-110": 1},
            [(("RTD-110",), LAST_WEEK), (("RTD-180",), LAST_WEEK - 2 * WEEK)],
        ),
        ({"RTD-180": 2, "RTD-110": 2}, [(("RTD-110", "RTD-180"), LAST_WEEK - WEEK)]),
    ],
)  # fmt: skip
def test_skus_merge_into_one_incident_only_when_they_started_in_the_same_week(
    tmp_path, down_weeks, incidents
):
    both = {"RTD-180": (0.5, 0.5), "RTD-110": (0.5, 0.5)}
    store = make_store(
        tmp_path, {("Central", "MT"): FLAT}, skus=tuple(both), sku_factors=both,
        sku_weeks=down_weeks,
    )  # fmt: skip
    brief = build_brief(store, RUN, CFG, tmp_path)
    assert sorted((i.skus, i.start_week) for i in brief.incidents) == incidents


# --- 3. the suggested step of a rate-of-sale cause ----------------------------------------------


@needs_data
@pytest.mark.parametrize("scope", [("Central", "MT"), ("HCMC", "TT")])  # TT has a distributor
def test_a_rate_of_sale_cause_sends_the_competitor_check_to_asm_and_names_no_distributor(
    tmp_path, scope
):
    store = make_store(tmp_path, {scope: (1_000_000, 0.5, 1.0)})  # outlets unchanged
    (inc,) = build_brief(store, RUN, CFG, tmp_path).incidents
    assert inc.cause.main == "per_outlet" and inc.cause.clear
    assert (inc.cause.action, inc.cause.recipient) == (ACTION_PER_OUTLET, RECIPIENT_PER_OUTLET)
    assert f"Việc gợi ý: {ACTION_PER_OUTLET} (gửi {RECIPIENT_PER_OUTLET})." in inc.text
    assert "NPP" not in inc.text


# --- 4. the log holds every decision (F13, ADR 0002) --------------------------------------------


@needs_data
@pytest.mark.xfail(
    strict=True,
    reason="every alert has a log record: only the 3 shown incidents are written (4 qualify, "
    "3 'alert' records) vs one record per decision; source ADR 0002 'Consequences', "
    "app/watch/brief.py:415-434",
)
def test_every_qualifying_incident_is_logged_not_only_the_three_shown(tmp_path):
    scopes = {
        ("Central", "MT"): HALF,
        ("Hanoi", "MT"): HALF,
        ("Hanoi", "OOH"): HALF,
        ("Central", "OOH"): HALF,
    }
    brief = build_brief(make_store(tmp_path, scopes), RUN, CFG, tmp_path)
    assert len(brief.incidents) == 3  # the brief shows the top 3
    assert sum(r["type"] == "alert" for r in audit.read(tmp_path)) == 4


@needs_data
@pytest.mark.xfail(
    strict=True,
    reason="a move matched to a promotion is a recorded decision: only the brief record holds it "
    "(no record of its own: 1 record, type 'brief') vs one record per decision; source ADR 0002 "
    "'Consequences', app/watch/brief.py:338-346 (a user decision: the brief text is logged)",
)
def test_a_move_matched_to_a_promotion_has_its_own_log_record(tmp_path):
    scopes = {("Central", "MT"): (1_000_000, 1.5, 1.5)}
    brief = build_brief(make_store(tmp_path, scopes, PROMO), RUN, CFG, tmp_path)
    assert len(brief.expected) == 1 and brief.incidents == ()
    assert [r for r in audit.read(tmp_path) if r["type"] != "brief"]


# --- 5. a day loaded twice -----------------------------------------------------------------------


@needs_data
def test_a_day_loaded_twice_does_not_change_the_figures_of_an_incident(tmp_path):
    clean = build_brief(make_store(tmp_path, {("Central", "MT"): HALF}), RUN, CFG, tmp_path)
    (tmp_path / "b").mkdir()
    store = make_store(tmp_path / "b", {("Central", "MT"): HALF}, dup_day=date(2026, 11, 12))
    twice = build_brief(store, RUN, CFG, tmp_path)
    (a,), (b,) = clean.incidents, twice.incidents
    assert (b.actual, b.baseline, b.gap_vnd, b.change_pct) == (
        a.actual, a.baseline, a.gap_vnd, a.change_pct,
    )  # fmt: skip


# --- 6. a SKU with no row in the compared week ----------------------------------------------------


@needs_data
@pytest.mark.xfail(
    strict=True,
    reason="a SKU is not swallowed silently: RTD-110 has no row in the week and is left out "
    "(1 incident of RTD-180 only, actual 3.5M vs baseline 7M, no data line, 0 weak signals) vs "
    "reported or counted as zero; source app/watch/brief.py:290, B1 (clean sources keep running)",
)
def test_a_sku_with_no_sales_in_the_week_is_not_silently_dropped(tmp_path):
    skus = ("RTD-180", "RTD-110")
    make_store(tmp_path, {("Central", "MT"): HALF}, skus=skus)
    sales = tmp_path / "sales_daily.csv"
    week = tuple(str(LAST_WEEK + timedelta(days=d)) + "," for d in range(7))
    kept = [
        line
        for line in sales.read_text(encoding="utf-8").splitlines(keepends=True)
        if not (",RTD-110," in line and line.startswith(week))
    ]
    sales.write_text("".join(kept), encoding="utf-8")
    brief = build_brief(Store(raw_dir=tmp_path), RUN, CFG, tmp_path)
    # accounted for: in an incident, or named in a data line
    assert any("RTD-110" in i.skus for i in brief.incidents) or any(
        "RTD-110" in line for line in brief.data_lines
    ), (brief.incidents, brief.data_lines)


# --- 7. a run date that is not a Monday ----------------------------------------------------------


@needs_data
@pytest.mark.parametrize(
    ("run", "until", "stale"),
    [
        (date(2026, 11, 18), date(2026, 11, 18), False),  # Wednesday, data to Tuesday: fresh
        (date(2026, 11, 18), date(2026, 11, 17), True),  # Wednesday, data to Monday: late
        (date(2026, 11, 22), date(2026, 11, 22), False),  # Sunday, data to Saturday: fresh
    ],
)
def test_the_compared_week_is_the_last_full_week_whatever_the_run_day(tmp_path, run, until, stale):
    store = make_store(tmp_path, {("Central", "MT"): HALF}, until=until)
    brief = build_brief(store, run, CFG | {"run_date": run}, tmp_path)
    assert (brief.week_start, brief.week_end) == (LAST_WEEK, date(2026, 11, 15))
    assert brief.sources[0]["through"] == until - timedelta(days=1)
    assert brief.sources[0]["stale"] is stale
    (inc,) = brief.incidents
    assert inc.week_start == LAST_WEEK and inc.actual == pytest.approx(3_500_000)


# --- 8. a short history --------------------------------------------------------------------------


@pytest.mark.parametrize(("past_weeks", "sigma_used"), [(9, False), (10, True)])
def test_the_spread_is_used_only_with_eight_past_ratios(past_weeks, sigma_used):
    # weeks 80, 120, 80, ...: a past ratio from the 3rd week on: 7 of them with 9 weeks, 8 with 10
    values = {
        LAST_WEEK + 7 * WEEK - i * WEEK: (80.0 if i % 2 else 120.0)
        for i in range(1, past_weeks + 1)
    }
    values[LAST_WEEK + 7 * WEEK] = 100.0
    threshold = value_flags(values, week=LAST_WEEK + 7 * WEEK, tet=[])["l4w"].threshold
    assert (threshold > 0.10) is sigma_used


@needs_data
def test_a_series_with_under_a_year_of_history_never_alerts_but_is_logged(tmp_path):
    make_store(tmp_path, {("Central", "MT"): HALF})
    sales = tmp_path / "sales_daily.csv"
    first = str(LAST_WEEK - 6 * WEEK)  # six weeks of history, then the planted drop
    lines = sales.read_text(encoding="utf-8").splitlines(keepends=True)
    sales.write_text(lines[0] + "".join(x for x in lines[1:] if x[:10] >= first), encoding="utf-8")
    brief = build_brief(Store(raw_dir=tmp_path), RUN, CFG, tmp_path)
    assert brief.incidents == () and brief.expected == ()
    assert brief.weak_signals >= 1  # only the l4w baseline flags it: logged, not alerted


# --- 9. the cause split at the 60% border --------------------------------------------------------
# Not tested: a small negative share (units per outlet about -0.5%). ADR 0006 refuses a negative
# share, but the rule for a small one waits for a decision (I17), so no test locks it.


@pytest.mark.parametrize(("share", "clear"), [(0.59, False), (0.6 + 1e-6, True)])
def test_the_largest_share_must_reach_sixty_percent_to_name_a_cause(share, clear):
    # sales halve; outlets carry `share` of the log change, units per outlet the rest. Exactly
    # 0.60 comes out as 0.5999999999999998 (clear=False): float noise, so the border is 0.6 + 1e-6.
    split = explain_change(
        "net_value_vnd", mk(outlets=0.5**share, per_outlet=0.5 ** (1 - share)), BASE
    )
    assert split.outlets_share == pytest.approx(share)
    assert split.clear is clear and split.main == ("outlets" if clear else None)


# --- 10. the gate with another lambda ------------------------------------------------------------


def test_a_larger_lambda_never_flags_more_than_a_smaller_one():
    for directions in itertools.product((-1, 0, 1), repeat=3):
        flagged = [gate(list(directions), lam) != 0 for lam in (1, 2, 3)]
        assert flagged == sorted(flagged, reverse=True), directions


# --- 11. the brief has no language model ---------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent


def _app_modules(start: Path) -> set[str]:
    """The `app.*` modules a file imports, and those they import, in turn."""
    found, todo = set(), [start]
    while todo:
        tree = ast.parse(todo.pop().read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
            else:
                continue
            for name in (n for n in names if n.startswith("app") and n not in found):
                path = ROOT / Path(*name.split("."))
                path = (
                    path.with_suffix(".py")
                    if path.with_suffix(".py").exists()
                    else path / "__init__.py"
                )
                if path.exists():
                    found.add(name)
                    todo.append(path)
    return found


def test_the_watch_modules_reach_no_language_model():
    assert (ROOT / "app/share/llm.py").exists()  # the module this test guards against
    for path in (ROOT / "app/watch").glob("*.py"):
        reached = _app_modules(path)
        assert "app.share.llm" not in reached, path.name
        assert not any(m.startswith("app.ask") for m in reached), path.name


# --- 12. the "open since" look-back stops at 12 weeks (TRACKBOARD B6) ----------------------------


@needs_data
@pytest.mark.parametrize(("down_weeks", "back"), [(12, 11), (13, 12), (20, 12)])
def test_open_since_looks_back_at_most_twelve_weeks(tmp_path, down_weeks, back):
    store = make_store(tmp_path, {("Central", "MT"): HALF}, down_weeks=down_weeks)
    (inc,) = build_brief(store, RUN, CFG, tmp_path).incidents
    assert inc.start_week == LAST_WEEK - back * WEEK
