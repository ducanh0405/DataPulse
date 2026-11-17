"""The morning brief (scripts/dac-ta-ban-tin-sang.md, section 3): the last full week of sales,
every (region, channel, SKU) series tested against the three baselines on two metrics (net
value and net price), the confidence gate applied, the flagged series grouped into incidents and
the 3 with the most money at stake shown. Sentences are templates; the numbers come from the
functions of this package, never from a language model.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import date, timedelta

from app.gate import load_promotions, promo_expected, promo_overlaps
from app.share.wording import day, number, say, use
from app.watch.baseline import NAMES, WATCHED, is_tet_week, run_series, scope_weeks
from app.watch.cause import _ACTIONS, CauseSplit, explain_change

MAX_INCIDENTS = 3
YEARS_BACK = 2 * 52  # the seasonal baseline looks up to two years back
MAX_OPEN_WEEKS = 12  # how far back "open since" looks
PHRASE = {"outlets": "số điểm bán có mua", "per_outlet": "doanh số mỗi điểm bán"}
TET_LINE = "Tuần Tết: không so sánh doanh số tuần này."
# tu-dien-chi-so.md section 4, the row for a price move: no cause split, so no new action text
PRICE_ACTION = _ACTIONS["per_outlet"]


@dataclass(frozen=True)
class Incident:
    region: str
    channel: str
    metric: str  # "value" | "price"
    week_start: date
    direction: int  # -1 drop, +1 rise
    actual: float  # VND, the week, summed over the SKUs (price: the week's units at the price)
    baseline: float  # mean of the baselines that agreed with the gate's direction, summed
    change_pct: float  # actual / baseline - 1
    gap_vnd: float  # sum over the SKUs of abs(actual - baseline): the week's money at stake
    agreed: tuple[str, ...]  # names of the baselines that agreed for at least one SKU
    cause: CauseSplit | None  # None for price, or when the 4 weeks before are missing
    skus: tuple[str, ...]
    start_week: date  # Monday of the first week of the run of flagged weeks ending at week_start
    text: str  # the Vietnamese sentence


@dataclass(frozen=True)
class Brief:
    run_date: date
    week_start: date
    week_end: date
    data_lines: tuple[str, ...]  # data problems of the week, scopes not assessed, one summary
    incidents: tuple[Incident, ...]  # at most 3, by gap_vnd descending
    expected: tuple[str, ...]  # moves matched to a promotion: recorded, not alerted
    text: str  # the whole brief, ready to print


@dataclass(frozen=True)
class _Hit:
    """One (region, channel, SKU) series that passed the gate on one metric."""

    region: str
    channel: str
    sku: str
    metric: str
    weeks: dict
    direction: int
    actual: float  # VND (price: the week's units at the actual price)
    baseline: float
    agreed: tuple[str, ...]
    start_week: date
    main: str | None  # the cause of this series alone, only to decide what is grouped


def _span(start: date) -> str:
    return f"{day(start, False)}–{day(start + timedelta(days=6), False)}"


def _cause(weeks: dict, week_start: date, clear_share: float) -> tuple[CauseSplit, bool] | None:
    """The cause split against the mean of the 4 weeks before, and whether sales rose."""
    prior = [weeks.get(week_start - timedelta(weeks=i)) for i in range(1, 5)]
    if None in prior or week_start not in weeks:
        return None
    # shortcut: the split uses the l4w level; upgrade when ADR 0006 is decided
    base = {k: statistics.fmean(p[k] for p in prior) for k in ("net_value_vnd", "buying_outlets")}
    now = {k: weeks[week_start][k] for k in base}
    try:
        split = explain_change("net_value_vnd", now, base, clear_share=clear_share)
    except ValueError:  # a zero or negative value: no cause line rather than a crash
        return None
    return split, now["net_value_vnd"] > base["net_value_vnd"]


def _hit(key: tuple, metric: str, weeks: dict, evals: dict, week_start: date, cfg: dict):
    """The series' hit on `metric` in `week_start`, or None when it did not pass the gate."""
    this = evals[week_start].metrics[metric]
    if this.direction == 0:
        return None
    agreed = [f for f in this.flags if f.direction == this.direction]
    start = week_start
    for i in range(1, MAX_OPEN_WEEKS + 1):  # back, while the same series still passes the gate
        before = evals.get(week_start - timedelta(weeks=i))
        if (
            before is None
            or (m := before.metrics.get(metric)) is None
            or m.direction != this.direction
        ):
            break
        start = week_start - timedelta(weeks=i)
    actual, baseline = this.actual, statistics.fmean(f.baseline for f in agreed)
    main = None
    if metric == "price":  # a price in VND, times the week's units, is money
        units = weeks[week_start]["units"]
        actual, baseline = actual * units, baseline * units
    elif found := _cause(weeks, week_start, cfg["clear_share"]):
        main = found[0].main
    return _Hit(
        *key, metric, weeks, this.direction, actual, baseline,
        tuple(f.name for f in agreed), start, main,
    )  # fmt: skip


def _sentence(region, channel, skus, week_start, start_week, direction, change_pct, found) -> str:
    word = lambda up: "tăng" if up else "giảm"  # noqa: E731
    which = f"{len(skus)} SKU" if len(skus) > 1 else skus[0]
    text = (
        f"Doanh số {region} {channel} ({which}) tuần {_span(week_start)} {word(direction > 0)} "
        f"{number(abs(change_pct) * 100, 1)}% so với mức nền"
    )
    if found is not None and found[0].clear:
        text += f", chủ yếu do {PHRASE[found[0].main]} {word(found[1])}"
    text += f", đang mở từ tuần {day(start_week, False)}"
    if found is None:
        return text + "."
    return f"{text}. Việc gợi ý: {found[0].action} (gửi {found[0].recipient})."


def _price_sentence(region, channel, skus, week_start, start_week, direction, change_pct) -> str:
    which = f"{len(skus)} SKU" if len(skus) > 1 else skus[0]
    action, recipient = PRICE_ACTION
    return (
        f"Giá bán thuần {region} {channel} ({which}) tuần {_span(week_start)} "
        f"{'tăng' if direction > 0 else 'giảm'} {number(abs(change_pct) * 100, 1)}% so với mức "
        f"nền, ngoài lịch khuyến mãi, đang mở từ tuần {day(start_week, False)}. "
        f"Việc gợi ý: {action} (gửi {recipient})."
    )


def _in_week(days: list, week_start: date, week_end: date) -> bool:
    return any(isinstance(d, date) and week_start <= d <= week_end for d in days)


def _data_lines(report, week_start: date, week_end: date) -> list[str]:
    """The data problems of the week; the older ones only as a count. A scope (region and
    channel) with a bad day this week cannot be compared with its weeks and gets its own line."""
    shown, older = [], 0
    # store.quality_gate builds `lines` from `excluded` in one loop: same length, same order
    for line, e in zip(report.lines, report.excluded, strict=True):
        if not e.days or _in_week(e.days, week_start, week_end):
            shown.append(line)
        else:
            older += 1
    scopes = dict.fromkeys(
        " ".join(e.series.values()) or say("Toàn bộ dữ liệu bán hàng", "All sales data")
        for e in report.excluded
        if e.source == "sales_daily" and not e.by_distributor and e.spoils(WATCHED)
        and _in_week(e.days, week_start, week_end)
    )  # fmt: skip
    shown += [
        say(
            f"{who}: chưa đánh giá được tuần này vì lỗi dữ liệu.",
            f"{who}: this week cannot be assessed because of a data problem.",
        )
        for who in scopes
    ]
    if older:
        shown.append(
            say(
                f"Ngoài ra {older} lỗi dữ liệu cũ hơn đã được loại khỏi phép tính.",
                f"Also, {older} older data problems were left out of the figures.",
            )
        )
    return shown


def _hits(series: dict, week_start: date, tet, promos, cfg: dict) -> list[_Hit]:
    out = []
    for key, weeks in series.items():
        if week_start not in weeks:  # left out: every distributor, or a bad day this week
            continue

        def promo(monday: date, key=key) -> bool:
            return promo_overlaps(promos, *key, monday, monday + timedelta(days=6))

        evals = run_series(
            weeks, promo, tet, week_start,
            min_pct=cfg["min_pct"], k_sigma=cfg["k_sigma"], sigma_weeks=cfg["sigma_weeks"],
            lam=cfg["lam"],
        )  # fmt: skip
        for metric in evals[week_start].metrics:
            if hit := _hit(key, metric, weeks, evals, week_start, cfg):
                out.append(hit)
    return out


def build_brief(store, run_date: date, cfg: dict) -> Brief:
    week_end = run_date - timedelta(days=run_date.weekday() + 1)  # the Sunday before run_date
    week_start = week_end - timedelta(days=6)
    report = store.quality_gate()
    tet = store.tet_dates()
    tet_week = is_tet_week(week_start, tet)

    groups: dict[tuple, list[_Hit]] = {}
    expected_groups: dict[tuple, list[_Hit]] = {}
    if not tet_week:  # no alerts in a Tết week: nothing to compare
        start = week_start - timedelta(weeks=cfg["sigma_weeks"] + MAX_OPEN_WEEKS + YEARS_BACK + 4)
        series = scope_weeks(store, start, week_end, report.excluded)
        promos = load_promotions(store)  # once per build
        for hit in _hits(series, week_start, tet, promos, cfg):
            excused = promo_expected(
                promos, hit.metric, hit.direction, hit.region, hit.channel, hit.sku,
                week_start, week_end,
            )  # fmt: skip
            into = expected_groups if excused else groups
            into.setdefault(
                (hit.region, hit.channel, hit.metric, hit.direction, hit.start_week, hit.main), []
            ).append(hit)

    incidents, expected = [], []
    with use("vi"):
        for (region, channel, metric, *_), hits in expected_groups.items():
            change_pct = sum(h.actual for h in hits) / sum(h.baseline for h in hits) - 1
            what = "doanh số tăng" if metric == "value" else "giá bán thuần giảm"
            expected.append(
                f"{region} {channel} tuần {_span(week_start)}: {what} "
                f"{number(abs(change_pct) * 100, 1)}% khớp với khuyến mãi đang chạy, chỉ ghi nhận."
            )
        for (region, channel, metric, direction, start_week, _), hits in groups.items():
            actual = sum(h.actual for h in hits)
            baseline = sum(h.baseline for h in hits)
            change_pct = actual / baseline - 1
            skus = tuple(sorted(h.sku for h in hits))
            found = None
            if metric == "value":
                needed = [week_start - timedelta(weeks=i) for i in range(5)]
                summed = {  # the group's weeks: a week every SKU has, summed
                    w: {k: sum(h.weeks[w][k] for h in hits) for k in hits[0].weeks[w]}
                    for w in needed
                    if all(w in h.weeks for h in hits)
                }
                found = _cause(summed, week_start, cfg["clear_share"])
                text = _sentence(
                    region, channel, skus, week_start, start_week, direction, change_pct, found
                )
            else:
                text = _price_sentence(
                    region, channel, skus, week_start, start_week, direction, change_pct
                )
            incidents.append(
                Incident(
                    region, channel, metric, week_start, direction, actual, baseline, change_pct,
                    sum(abs(h.actual - h.baseline) for h in hits),
                    tuple(n for n in NAMES if any(n in h.agreed for h in hits)),
                    found[0] if found else None, skus, start_week, text,
                )
            )  # fmt: skip
        incidents = sorted(incidents, key=lambda i: i.gap_vnd, reverse=True)[:MAX_INCIDENTS]

        data_lines = _data_lines(report, week_start, week_end)
        lines = [f"Bản tin sáng {day(run_date)} — tuần {_span(week_start)}/{week_end.year}", ""]
        lines += [*data_lines, ""] if data_lines else []
        if tet_week:
            lines.append(TET_LINE)
        else:
            lines += [f"{n}. {i.text}" for n, i in enumerate(incidents, 1)] or [
                "Không có sự cố nào qua cổng tin cậy."
            ]
        if expected:  # at the end, under its own heading: not alerts
            lines += ["", "Đã ghi nhận, không cảnh báo (khớp khuyến mãi):", *expected]
    return Brief(
        run_date, week_start, week_end, tuple(data_lines), tuple(incidents),
        tuple(expected), "\n".join(lines),
    )  # fmt: skip
