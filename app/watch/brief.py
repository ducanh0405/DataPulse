"""The morning brief (scripts/dac-ta-ban-tin-sang.md, section 3): the last full week of sales,
every (region, channel, SKU) series tested against the three baselines on two metrics (net
value and net price), the confidence gate applied, the flagged series grouped into incidents and
the 3 with the most money at stake shown. Sentences are templates; the numbers come from the
functions of this package, never from a language model.
"""

from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass, replace
from datetime import date, timedelta
from pathlib import Path

from app.gate import load_promotions, promo_expected, promo_overlaps
from app.share import audit, settings
from app.share.tools import metric_list
from app.share.wording import LANGUAGES, day, label, number, say, use
from app.watch.baseline import (
    L4W_WEEKS,
    L4W_WINDOW,
    MIN_L4W,
    NAMES,
    WATCHED,
    is_tet_week,
    run_series,
    scope_weeks,
    weekly_scope,
)
from app.watch.cause import CauseSplit, _actions, explain_change

MAX_INCIDENTS = 3
YEARS_BACK = 2 * 52  # the seasonal baseline looks up to two years back
MAX_OPEN_WEEKS = 12  # how far back "open since" looks
TREND_POINTS = 12  # weeks in an incident's trend, the last being the week of the brief
SHOWN_WEAK = 3  # weak-signal codes printed; the brief record in the log holds all of them
# The daily tables whose numbers the brief reads (baseline.scope_weeks reads sales_daily only);
# promotions and dim_date are calendars, not data to go stale, and there is no monthly source.
# Each is named by the metric of metrics.yaml it feeds.
SOURCES = (("sales_daily", "sales"),)


@dataclass(frozen=True)
class BaselineItem:
    key: str  # "yoy" | "l4w" | "seasonal"
    expected: float | None  # the baseline's value, summed over the SKUs; None if any lacks it
    agrees: bool  # its direction is the gate's, for every SKU of the incident


@dataclass(frozen=True)
class Breakdown:
    """Where a value incident's change comes from: each member's own change in sales value, from
    the mean of the clean weeks the cause split uses (start) to the incident week (end)."""

    by: str  # "npp" (distributors) | "sku" (when the rows name no distributor)
    start: float  # VND, the members' reference levels added up
    top: str  # the member with the largest change in the incident's direction
    top_change: float
    others: float | None  # the change of all the other members; None when there are none
    end: float  # VND, equals Incident.actual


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
    cause: CauseSplit | None  # None for price, or when there are too few clean weeks or a zero
    skus: tuple[str, ...]
    start_week: date  # Monday of the first week of the run of flagged weeks ending at week_start
    text: str  # the sentence, in the language of the brief
    log_id: str = ""  # "W-..." of its record in the audit log
    # (Monday, actual, baseline) of the last TREND_POINTS weeks, oldest first; the baseline is the
    # mean of the three baselines known that week; None when any SKU lacks the week
    trend: tuple[tuple[date, float | None, float | None], ...] = ()
    baseline_items: tuple[BaselineItem, ...] = ()  # yoy, l4w, seasonal at week_start
    breakdown: Breakdown | None = None  # value incidents with a cause split only
    cause_text: str | None = None  # the cause words of `text`; None when it has no cause part
    action_text: str | None = None  # the action of `text`, with its distributor; None for price


@dataclass(frozen=True)
class Brief:
    run_date: date
    week_start: date
    week_end: date
    data_lines: tuple[str, ...]  # data problems of the week, scopes not assessed, one summary
    incidents: tuple[Incident, ...]  # at most 3, by gap_vnd descending
    expected: tuple[str, ...]  # moves matched to a promotion: recorded, not alerted
    text: str  # the whole brief, ready to print
    weak_signals: int = 0  # series one baseline flagged and the gate held back: logged, not alerted
    log_id: str = ""  # "B-..."
    sources: tuple[dict, ...] = ()  # {name, label, through, stale}: what the brief read
    lang: str = "vi"  # "vi" | "en": the language of every sentence above
    weak_signal_ids: tuple[str, ...] = ()  # "W-..." of every weak signal logged, in order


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
    clean: frozenset[date]  # Mondays of the series that are not dirty (usable as history)
    trend: tuple = ()  # (Monday, actual, baseline) of the last TREND_POINTS weeks; see Incident
    items: tuple[BaselineItem, ...] = ()


def _en(metric: str) -> str:
    """A metric's English name from metrics.yaml, so one term reads the same in every sentence."""
    return metric_list()["metrics"][metric]["label"]["en"]


def _phrase() -> dict:
    return {
        "outlets": say("số điểm bán có mua", _en("outlet_purchases").lower()),
        "per_outlet": say("sản lượng mỗi điểm bán", _en("rate_of_sale").lower()),
        "price": say("giá bán thuần mỗi đơn vị", _en("net_price").lower()),
    }


def _span(start: date) -> str:
    return f"{day(start, False)}–{day(start + timedelta(days=6), False)}"


def _recent(weeks: dict, week_start: date, clean: frozenset[date]) -> list[date]:
    """The last L4W_WEEKS clean weeks among the L4W_WINDOW before `week_start`, newest first."""
    back = (week_start - timedelta(weeks=i) for i in range(1, L4W_WINDOW + 1))
    return [w for w in back if w in clean and w in weeks][:L4W_WEEKS]


def _npp_behind(
    store, region: str, channel: str, skus: tuple[str, ...], week_start: date,
    recent: list[date], direction: int, span: list,
) -> str | None:  # fmt: skip
    """The distributor whose buying outlets (outlet-days) moved most in `direction` in
    `week_start`, against the mean of the `recent` weeks; None when the rows name none (MT,
    eCommerce, OOH). `span` is the read of scope_weeks, so a distributor it left out is left out."""
    rows = store.aggregate(
        "sales_daily", ["buying_outlets"], min(recent), week_start + timedelta(days=6),
        {"region": [region], "channel": [channel], "sku": list(skus)},
        group_by=["date", "npp_id"], span=span,
    )  # fmt: skip
    outlets: dict[str, dict[date, float]] = {}
    for r in rows:
        monday = r["date"] - timedelta(days=r["date"].weekday())
        if r["npp_id"] and (monday == week_start or monday in recent):
            weeks = outlets.setdefault(r["npp_id"], {})
            weeks[monday] = weeks.get(monday, 0) + r["buying_outlets"]
    change = {
        npp: w.get(week_start, 0) - statistics.fmean(w.get(m, 0) for m in recent)
        for npp, w in outlets.items()
    }
    return max(change, key=lambda npp: change[npp] * direction, default=None)


def _breakdown(
    store, region: str, channel: str, skus: tuple[str, ...], week_start: date,
    recent: list[date], direction: int, span: list, actual: float, reference: float,
) -> Breakdown | None:  # fmt: skip
    """The change of net value from the mean of the `recent` weeks to `week_start`, by member:
    the distributors, or the SKUs when a row names no distributor (MT, eCommerce). `span` as in
    _npp_behind. None unless it adds up to `actual` and `reference` within 1 VND."""
    rows = store.aggregate(
        "sales_daily", WATCHED, min(recent), week_start + timedelta(days=6),  # as scope_weeks
        {"region": [region], "channel": [channel], "sku": list(skus)},
        group_by=["date", "npp_id", "sku"], span=span,
    )  # fmt: skip
    by = "npp" if all(r["npp_id"] for r in rows) else "sku"
    column = "npp_id" if by == "npp" else "sku"
    weekly: dict[str, dict[date, float]] = {}
    for r in rows:
        monday = r["date"] - timedelta(days=r["date"].weekday())
        if monday == week_start or monday in recent:
            member = weekly.setdefault(r[column], {})
            member[monday] = member.get(monday, 0) + r["net_value_vnd"]
    start = {m: statistics.fmean(w.get(d, 0) for d in recent) for m, w in weekly.items()}
    change = {m: w.get(week_start, 0) - start[m] for m, w in weekly.items()}
    first, end = sum(start.values()), sum(w.get(week_start, 0) for w in weekly.values())
    if not weekly or abs(end - actual) > 1 or abs(first - reference) > 1:
        return None
    top = max(sorted(change), key=lambda m: change[m] * direction)
    rest = [c for m, c in change.items() if m != top]
    return Breakdown(by, first, top, change[top], sum(rest) if rest else None, end)


def _breakdown_of(store, i: Incident, split_inputs: dict, span: list) -> Breakdown | None:
    """The breakdown of a kept incident, when the cause split had a reference for it."""
    got = split_inputs.get((i.region, i.channel, i.metric, i.direction, i.start_week))
    return got and _breakdown(
        store,
        i.region,
        i.channel,
        i.skus,
        i.week_start,
        got[0],
        i.direction,
        span,
        i.actual,
        got[1],
    )


def _cause(
    weeks: dict, week_start: date, clean: frozenset[date], clear_share: float
) -> tuple[CauseSplit, bool] | None:
    """The cause split against the mean of the last L4W_WEEKS clean weeks among the L4W_WINDOW
    before `week_start` (the l4w rule of baseline.py), and whether sales rose. None when fewer
    than MIN_L4W such weeks exist, the week is missing, or the split is not computable."""
    recent = _recent(weeks, week_start, clean)
    if len(recent) < MIN_L4W or week_start not in weeks:
        return None
    # shortcut: the split uses the clean l4w level, not the agreed baselines of the headline;
    # upgrade when ADR 0006 is accepted
    base = {
        k: statistics.fmean(weeks[w][k] for w in recent)
        for k in ("net_value_vnd", "buying_outlets", "units")
    }
    now = {k: weeks[week_start][k] for k in base}
    split = explain_change("net_value_vnd", now, base, clear_share=clear_share)
    if split is None:
        return None
    return split, now["net_value_vnd"] > base["net_value_vnd"]


def _hit(key: tuple, metric: str, weeks: dict, evals: dict, week_start: date):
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
    if metric == "price":  # a price in VND, times the week's units, is money
        units = weeks[week_start]["units"]
        actual, baseline = actual * units, baseline * units
    return _Hit(
        *key, metric, weeks, this.direction, actual, baseline,
        tuple(f.name for f in agreed), start,
        frozenset(w for w, e in evals.items() if not e.dirty),
        _trend(metric, weeks, evals, week_start),
        tuple(
            BaselineItem(
                f.name, _money(metric, weeks, week_start, f.baseline), f.direction == this.direction
            )
            for f in this.flags
        ),
    )  # fmt: skip


def _money(metric: str, weeks: dict, week: date, value: float | None) -> float | None:
    """`value` as the headline shows it: a price is times the week's units."""
    return value * weeks[week]["units"] if value is not None and metric == "price" else value


def _trend(metric: str, weeks: dict, evals: dict, week_start: date) -> tuple:
    """(Monday, actual, baseline) for the TREND_POINTS weeks ending at `week_start`: the baseline
    is the mean of the baselines the week has; None for a week the series lacks."""
    out = []
    for i in range(TREND_POINTS - 1, -1, -1):
        week = week_start - timedelta(weeks=i)
        this = evals[week].metrics.get(metric) if week in evals else None
        if this is None:
            out.append((week, None, None))
            continue
        known = [f.baseline for f in this.flags if f.baseline is not None]
        out.append((
            week,
            _money(metric, weeks, week, this.actual),
            _money(metric, weeks, week, statistics.fmean(known) if known else None),
        ))  # fmt: skip
    return tuple(out)


def _total(values: list) -> float | None:
    """The sum, or None when any value is missing: no partial sums."""
    return None if any(v is None for v in values) else sum(values)


def _detail(hits: list[_Hit]) -> tuple[tuple, tuple[BaselineItem, ...]]:
    """The trend and the baseline items of an incident: its SKUs' hits added up."""
    trend = tuple(
        (pts[0][0], _total([p[1] for p in pts]), _total([p[2] for p in pts]))
        for pts in zip(*(h.trend for h in hits), strict=True)
    )
    items = tuple(
        BaselineItem(its[0].key, _total([i.expected for i in its]), all(i.agrees for i in its))
        for its in zip(*(h.items for h in hits), strict=True)
    )
    return trend, items


def _sentence(
    region, channel, skus, week_start, start_week, direction, change_pct, found, npp=None
) -> tuple[str, str | None, str | None]:
    """The sentence, the cause words in it and the action in it (None when it has none)."""
    word = lambda up: say("tăng", "rose") if up else say("giảm", "fell")  # noqa: E731
    which = f"{len(skus)} SKU" if len(skus) > 1 else skus[0]
    pct = number(abs(change_pct) * 100, 1)
    text = say(
        f"Doanh số {region} {channel} ({which}) tuần {_span(week_start)} {word(direction > 0)} "
        f"{pct}% so với mức nền",
        f"{_en('sales')} {region} {channel} ({which}), week {_span(week_start)}, "
        f"{word(direction > 0)} {pct}% vs baseline",
    )
    phrase = _phrase()
    cause = None
    if found is not None and found[0].clear:
        cause = say(
            f"chủ yếu do {phrase[found[0].main]} {word(found[1])}",
            f"mainly because {phrase[found[0].main]} {word(found[1])}",
        )
        text += f", {cause}"
    text += say(
        f", đang mở từ tuần {day(start_week, False)}",
        f", open since the week of {day(start_week, False)}",
    )
    not_clear = say(
        "Nguyên nhân chưa đủ chắc để kết luận", "The cause is not clear enough to conclude"
    )
    if found is None:  # too few clean weeks before, or a zero value: no split to show
        return f"{text}. {not_clear}.", not_clear, None
    if not found[0].clear:
        c = found[0]
        names = (phrase["outlets"], phrase["per_outlet"], say("giá thuần", phrase["price"]))
        shares = zip(names, (c.outlets_share, c.per_outlet_share, c.price_share), strict=True)
        parts = ", ".join(f"{name} {number(s * 100, 1)}%" for name, s in shares)
        return f"{text}. {not_clear} ({parts}).", f"{not_clear} ({parts})", None
    action = found[0].action
    if found[0].main == "outlets":  # the step is about one distributor, or has none to name
        action += (
            say(f" của {npp}", f" for {npp}")
            if npp
            else say(" tại đầu mối kênh", " at the channel's focal point")
        )
    to = say("gửi", "send to")
    suggested = say("Việc gợi ý", "Suggested action")
    return f"{text}. {suggested}: {action} ({to} {found[0].recipient}).", cause, action


def _price_sentence(region, channel, skus, week_start, start_week, direction, change_pct) -> str:
    which = f"{len(skus)} SKU" if len(skus) > 1 else skus[0]
    action, recipient = _actions()["price"]
    word = say("tăng", "rose") if direction > 0 else say("giảm", "fell")
    pct = number(abs(change_pct) * 100, 1)
    return say(
        f"Giá bán thuần {region} {channel} ({which}) tuần {_span(week_start)} {word} {pct}% so "
        f"với mức nền, ngoài lịch khuyến mãi, đang mở từ tuần {day(start_week, False)}. "
        f"Việc gợi ý: {action} (gửi {recipient}).",
        f"{_en('net_price')} {region} {channel} ({which}), week {_span(week_start)}, {word} "
        f"{pct}% vs baseline, outside the promotion calendar, open since the week of "
        f"{day(start_week, False)}. Suggested action: {action} (send to {recipient}).",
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
        " ".join(scope.values()) or say("Toàn bộ dữ liệu bán hàng", "All sales data")
        for e in report.excluded
        if (scope := weekly_scope(e)) is not None and _in_week(e.days, week_start, week_end)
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
                f"Also, older data problems left out of the figures: {older}.",
            )
        )
    return shown


def _hits(series: dict, week_start: date, tet, promos, cfg: dict) -> tuple[list[_Hit], list]:
    """The hits, and the weak signals as (key, metric, MetricEval): a baseline flagged, the gate
    did not pass."""
    out, weak = [], []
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
        for metric, this in evals[week_start].metrics.items():
            if hit := _hit(key, metric, weeks, evals, week_start):
                out.append(hit)
            elif any(f.direction for f in this.flags):
                weak.append((key, metric, this))
    return out, weak


def _log(kind: str, log_dir: Path, content: str, params: dict, result: dict, passed: bool) -> str:
    log_id = audit.new_id(kind, log_dir)  # counts the file's lines: write before the next id
    record = dict(log_id=log_id, type=kind, content=content, params=params, result=result)
    audit.write({**record, "passed_gate": passed}, log_dir)
    return log_id


def build_brief(
    store, run_date: date, cfg: dict, log_dir: Path = audit.LOG_DIR, lang: str | None = None
) -> Brief:
    """`lang`: "vi" or "en"; None takes `[language] default` of the configuration, as Ask does."""
    lang = settings.default_language() if lang is None else lang
    if lang not in LANGUAGES:
        raise ValueError(f"unknown language {lang!r}: use one of {LANGUAGES}")
    week_end = run_date - timedelta(days=run_date.weekday() + 1)  # the Sunday before run_date
    week_start = week_end - timedelta(days=6)
    excluded = store.quality_gate().excluded  # its sentences are made below, in `lang`
    tet = store.tet_dates()
    tet_week = is_tet_week(week_start, tet)

    groups: dict[tuple, list[_Hit]] = {}
    expected_groups: dict[tuple, list[_Hit]] = {}
    weak: list = []
    if not tet_week:  # no alerts in a Tết week: nothing to compare
        start = week_start - timedelta(weeks=cfg["sigma_weeks"] + MAX_OPEN_WEEKS + YEARS_BACK + 4)
        series = scope_weeks(store, start, week_end, excluded)
        promos = load_promotions(store)  # once per build
        hits, weak = _hits(series, week_start, tet, promos, cfg)
        for hit in hits:
            excused = promo_expected(
                promos, hit.metric, hit.direction, hit.region, hit.channel, hit.sku,
                week_start, week_end,
            )  # fmt: skip
            key = (hit.region, hit.channel, hit.metric, hit.direction)
            if excused:  # the recorded line shows no start week: one line per key
                expected_groups.setdefault(key, []).append(hit)
            else:
                groups.setdefault((*key, hit.start_week), []).append(hit)

    incidents, expected = [], []
    split_inputs: dict[tuple, tuple[list[date], float]] = {}  # per group: (recent, reference VND)
    with use(lang):
        # stale: ends before the day before run_date (the Sunday the brief is about, on a Monday)
        sources = [
            {
                "name": n,
                "label": label(metric_list()["metrics"][metric]),
                "through": t,
                "stale": t < run_date - timedelta(days=1),
            }
            for n, metric in SOURCES
            for t in [store.latest(n)]
        ]
        for (region, channel, metric, *_), hits in expected_groups.items():
            change_pct = sum(h.actual for h in hits) / sum(h.baseline for h in hits) - 1
            what = (
                say("doanh số tăng", f"{_en('sales').lower()} up")
                if metric == "value"
                else say("giá bán thuần giảm", f"{_en('net_price').lower()} down")
            )
            pct = number(abs(change_pct) * 100, 1)
            expected.append(
                say(
                    f"{region} {channel} tuần {_span(week_start)}: {what} {pct}% khớp với khuyến "
                    f"mãi đang chạy, chỉ ghi nhận.",
                    f"{region} {channel} week {_span(week_start)}: {what} {pct}% in line with a "
                    f"running promotion, recorded only.",
                )
            )
        for (region, channel, metric, direction, start_week), hits in groups.items():
            actual = sum(h.actual for h in hits)
            baseline = sum(h.baseline for h in hits)
            change_pct = actual / baseline - 1
            skus = tuple(sorted(h.sku for h in hits))
            found = None
            if metric == "value":
                needed = [week_start - timedelta(weeks=i) for i in range(L4W_WINDOW + 1)]
                summed = {  # the group's weeks: a week every SKU has, summed
                    w: {k: sum(h.weeks[w][k] for h in hits) for k in hits[0].weeks[w]}
                    for w in needed
                    if all(w in h.weeks for h in hits)
                }
                clean = frozenset.intersection(*(h.clean for h in hits))  # clean for every SKU
                found = _cause(summed, week_start, clean, cfg["clear_share"])
                npp = None
                if found:
                    recent = _recent(summed, week_start, clean)
                    split_inputs[(region, channel, metric, direction, start_week)] = (
                        recent, statistics.fmean(summed[w]["net_value_vnd"] for w in recent),
                    )  # fmt: skip
                if found and found[0].main == "outlets":
                    span = [(start, week_end)]  # the read of scope_weeks above
                    npp = _npp_behind(
                        store, region, channel, skus, week_start, recent, direction, span
                    )
                text, cause_text, action_text = _sentence(
                    region, channel, skus, week_start, start_week, direction, change_pct, found,
                    npp,
                )  # fmt: skip
            else:
                cause_text = action_text = None
                text = _price_sentence(
                    region, channel, skus, week_start, start_week, direction, change_pct
                )
            trend, items = _detail(hits)
            incidents.append(
                Incident(
                    region, channel, metric, week_start, direction, actual, baseline, change_pct,
                    sum(abs(h.actual - h.baseline) for h in hits),
                    tuple(n for n in NAMES if any(n in h.agreed for h in hits)),
                    found[0] if found else None, skus, start_week, text,
                    trend=trend, baseline_items=items, cause_text=cause_text,
                    action_text=action_text,
                )
            )  # fmt: skip
        incidents = sorted(incidents, key=lambda i: i.gap_vnd, reverse=True)[:MAX_INCIDENTS]
        incidents = [
            replace(
                i,
                breakdown=_breakdown_of(store, i, split_inputs, [(start, week_end)]),
                log_id=_log(
                    "alert", log_dir, i.text,
                    {
                        "region": i.region, "channel": i.channel, "metric": i.metric,
                        "week_start": i.week_start, "direction": i.direction, "skus": i.skus,
                        "start_week": i.start_week, "agreed": i.agreed,
                    },
                    {
                        "actual": i.actual, "baseline": i.baseline, "change_pct": i.change_pct,
                        "gap_vnd": i.gap_vnd, "cause": i.cause and asdict(i.cause),
                    },
                    True,
                ),
            )
            for i in incidents
        ]  # fmt: skip
        weak_ids = [
            _log(
                "weak_signal", log_dir, f"{' '.join(key)} {metric}",
                {"key": key, "metric": metric, "week_start": week_start},
                {"actual": this.actual, "flags": [asdict(f) for f in this.flags], "gate": 0},
                False,
            )
            for key, metric, this in weak
        ]  # fmt: skip

        data_lines = _data_lines(store.quality_gate(), week_start, week_end)
        stale = [s for s in sources if s["stale"]]
        lines = [
            say(
                f"Bản tin sáng {day(run_date)} — tuần {_span(week_start)}/{week_end.year}",
                f"Morning brief {day(run_date)} — week {_span(week_start)} {week_end.year}",
            ),
            say("Nguồn: ", "Source: ")
            + " · ".join(
                say(
                    f"{s['label']} đến {day(s['through'], False)}",
                    f"{s['label']} through {day(s['through'], False)}",
                )
                for s in sources
            ),
            "",
        ]
        lines += [
            say(
                f"{s['label']}: dữ liệu chưa cập nhật, mới đến {day(s['through'], False)}.",
                f"{s['label']}: data not up to date, only through {day(s['through'], False)}.",
            )
            for s in stale
        ]
        lines += [*data_lines, ""] if data_lines or stale else []
        if tet_week:
            lines.append(
                say(
                    "Tuần Tết: không so sánh doanh số tuần này.",
                    "Tet week: no comparison of this week's sales.",
                )
            )
        else:
            # with stale data "no incident" cannot be claimed
            none = [
                say(
                    "Không có sự cố nào qua cổng tin cậy.",
                    "No incident passed the confidence gate.",
                )
            ]
            lines += [f"{n}. {i.text}" for n, i in enumerate(incidents, 1)] or (
                [] if stale else none
            )
        if weak_ids:  # not in the alert list: the codes lead to the log
            more = say(" … xem nhật ký", " … see log") if len(weak_ids) > SHOWN_WEAK else ""
            codes = ", ".join(weak_ids[:SHOWN_WEAK])
            lines += [
                "",
                say(
                    f"{len(weak_ids)} tín hiệu chưa đủ chắc, mã nhật ký {codes}{more}",
                    f"Weak signals not alerted: {len(weak_ids)}, log IDs {codes}{more}",
                ),
            ]
        if expected:  # at the end, under its own heading: not alerts
            lines += [
                "",
                say(
                    "Đã ghi nhận, không cảnh báo (khớp khuyến mãi):",
                    "Recorded, not alerted (matches a running promotion):",
                ),
                *expected,
            ]
    text = "\n".join(lines)
    log_id = _log(
        "brief", log_dir, text,
        {
            "run_date": run_date, "week_start": week_start, "week_end": week_end, "lang": lang,
            "sources": [{**s, "through": s["through"].isoformat()} for s in sources],
        },
        {"alerts": [i.log_id for i in incidents], "weak_signals": weak_ids},
        True,
    )  # fmt: skip
    return Brief(
        run_date, week_start, week_end, tuple(data_lines), tuple(incidents),
        tuple(expected), text, len(weak_ids), log_id, tuple(sources), lang, tuple(weak_ids),
    )  # fmt: skip
