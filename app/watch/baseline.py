"""The three baselines for a week of sales, and a flag against each (ADR 0002).

A week is flagged when it is outside the threshold of a baseline: the same week a year back
(yoy, Tết to Tết), the mean of the last clean weeks (l4w), and the level of the same week in
the years before times the trend of the last 13 clean weeks (seasonal). Whether enough
baselines agree is decided in app/gate.py.

Two series are watched per (region, channel, SKU): the net value and the net price (value per
unit). One forward pass over the weeks, oldest first, builds the history the baselines learn
from. A week is dirty, and never used as history, when a promotion for the series overlaps it,
when the series passed the gate in it (either metric, either direction), or when it is a Tết
week. `scope_weeks` reads the store; the rest only counts.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache

from app.gate import gate
from app.share.periods import Period, compare_periods

NAMES = ("yoy", "l4w", "seasonal")
METRICS = ("value", "price")
MIN_HISTORY = 8  # fewer usable past weeks than this and the threshold is just min_pct
L4W_WEEKS, L4W_WINDOW, MIN_L4W = 4, 12, 2  # mean of the last 4 clean weeks within the last 12
TREND_WEEKS, MIN_PAIRS = 13, 6  # the trend: last 13 clean weeks against a year back, 6 pairs


@dataclass(frozen=True)
class BaselineFlag:
    name: str  # "yoy" | "l4w" | "seasonal"
    baseline: float | None  # expected value for the week; None when history is missing
    ratio: float | None  # actual / baseline - 1
    threshold: float | None  # max(min_pct, k_sigma * sigma)
    direction: int  # -1 below, +1 above, 0 within threshold or no baseline


@dataclass(frozen=True)
class MetricEval:
    actual: float
    flags: list[BaselineFlag]  # yoy, l4w, seasonal
    direction: int  # the confidence gate on the flags; 0 in a Tết week


@dataclass(frozen=True)
class WeekEval:
    tet: bool  # a Tết week: no alerts, not history
    dirty: bool  # not used as history
    metrics: dict[str, MetricEval]  # "value", and "price" when the week sold units


WATCHED = ["net_value_vnd", "buying_outlets", "units"]  # the sales_daily columns Watch reads


def scope_weeks(
    store, start: date, end: date, excluded=()
) -> dict[tuple[str, str, str], dict[date, dict[str, float]]]:
    """{(region, channel, sku): {monday: {"net_value_vnd", "buying_outlets", "units": totals}}}.

    `excluded` is QualityReport.excluded, sales_daily only, and only what spoils the columns read
    (Excluded.spoils: a day loaded twice or an outlet overlap does not):
    - a faulty series that names a distributor is left out over the whole range, not only on its
      bad days, so every week is compared on the same set of distributors;
    - a faulty series without one (a region and channel) loses only the whole weeks that hold
      its bad days; so does the region and channel of an unknown code (`weekly_scope`).
    """
    drop = [e for e in excluded if e.source == "sales_daily" and e.spoils(WATCHED)]
    by_npp = [e for e in drop if "npp_id" in e.series]
    by_week = [
        (scope, {d - timedelta(days=d.weekday()) for d in e.days if isinstance(d, date)})
        for e in excluded
        if (scope := weekly_scope(e)) is not None
    ]
    group = ["date", "region", "channel", "sku"] + (["npp_id"] if by_npp else [])
    rows = store.aggregate("sales_daily", WATCHED, start, end, group_by=group)
    out: dict[tuple[str, str, str], dict[date, dict[str, float]]] = {}
    for r in rows:
        monday = r["date"] - timedelta(days=r["date"].weekday())
        if any(matches(e.series, r) for e in by_npp) or any(
            monday in weeks and matches(series, r) for series, weeks in by_week
        ):
            continue
        week = out.setdefault((r["region"], r["channel"], r["sku"]), {}).setdefault(
            monday, {"net_value_vnd": 0, "buying_outlets": 0, "units": 0}
        )
        week["net_value_vnd"] += r["net_value_vnd"]
        # outlet-days (buying outlets summed over days): a proxy, used only for ratios
        week["buying_outlets"] += r["buying_outlets"]
        week["units"] += r["units"]
    return out


def weekly_scope(e) -> dict[str, str] | None:
    """The (region, channel) whose whole weeks holding a bad day of `e` Watch leaves out, or None.

    An unknown code (a distributor sending its product under a code not in the list) is read
    around by Ask, but its volume belongs to no SKU, so no SKU of its scope is right that week.
    shortcut: the whole scope, every SKU and distributor, as no table maps the code to its SKU;
    upgrade when the pilot data has one (then give the volume back to the SKU).
    """
    if e.source != "sales_daily":
        return None
    if e.rule == "unknown_code":
        return {k: v for k, v in e.series.items() if k not in ("npp_id", "sku")}
    return e.series if "npp_id" not in e.series and e.spoils(WATCHED) else None


def matches(series: dict[str, str], row: dict) -> bool:
    """Whether a row belongs to an excluded series (every key it names is equal)."""
    return all(row.get(k) == v for k, v in series.items())


# "Tuần Tết" of Watch (tu-dien-chi-so.md), not the "cửa sổ Tết" of periods.TET_WINDOW
TET_WEEK_DAYS_AFTER = 6


def is_tet_week(week: date, tet_dates) -> bool:
    """Whether the week starting `week` overlaps a Tết day or the 6 days after it."""
    after = timedelta(days=TET_WEEK_DAYS_AFTER)
    return any(t <= week + timedelta(days=6) and week <= t + after for t in tet_dates)


@cache
def _year_back(week: date, tet_dates: tuple[date, ...]) -> date:
    """The Monday of the week one year back, Tết to Tết (periods.compare_periods)."""
    shifted = compare_periods(Period(week, week + timedelta(days=6), "week"), "yoy", tet_dates)[0]
    mid = shifted.start + timedelta(days=3)  # a Tết shift is not whole weeks: take the nearest
    return mid - timedelta(days=mid.weekday())


def _recent_clean(values: dict, clean: list[date], limit: int, since: date | None = None) -> list:
    """The last `limit` clean weeks that have a value, newest first, none before `since`."""
    out = []
    for w in reversed(clean):
        if since is not None and w < since:
            break
        if w in values:
            out.append(w)
            if len(out) == limit:
                break
    return out


def _baselines(values: dict, week: date, clean: list, clean_set: set, tet: tuple) -> tuple:
    """(yoy, l4w, seasonal) expected values for `week`; None where history is missing.

    yoy is the raw week a year back; l4w and seasonal use clean weeks only.
    """
    yoy = values.get(_year_back(week, tet))
    recent = _recent_clean(values, clean, L4W_WEEKS, week - timedelta(weeks=L4W_WINDOW))
    l4w = statistics.fmean(values[w] for w in recent) if len(recent) >= MIN_L4W else None
    levels, back = [], week
    for _ in range(2):  # 1 and 2 years back, whichever exist
        back = _year_back(back, tet)
        if back in clean_set and back in values:
            levels.append(values[back])
    pairs = [  # (clean week, the clean week a year back), for the last 13 clean weeks
        (values[w], values[_year_back(w, tet)])
        for w in _recent_clean(values, clean, TREND_WEEKS)
        if _year_back(w, tet) in clean_set and _year_back(w, tet) in values
    ]
    seasonal = None
    if levels and len(pairs) >= MIN_PAIRS and sum(b for _, b in pairs) > 0:
        trend = sum(a for a, _ in pairs) / sum(b for _, b in pairs)
        seasonal = statistics.fmean(levels) * trend
    return yoy, l4w, seasonal


def _ratio(actual: float, baseline: float | None) -> float | None:
    return None if not baseline else actual / baseline - 1


def _sigma(ratios: list[float]) -> float:
    """Robust spread: a few wild weeks do not widen the threshold."""
    middle = statistics.median(ratios)
    return 1.4826 * statistics.median(abs(r - middle) for r in ratios)


def _flags(values, week, clean, clean_set, ratios, tet, min_pct, k_sigma, sigma_weeks):
    actual = values[week]
    flags = []
    for name, baseline in zip(NAMES, _baselines(values, week, clean, clean_set, tet), strict=True):
        if baseline is None:
            flags.append(BaselineFlag(name, None, None, None, 0))
            continue
        past = ratios[name][-sigma_weeks:]
        sigma = _sigma(past) if len(past) >= MIN_HISTORY else 0.0
        threshold = max(min_pct, k_sigma * sigma)
        ratio = _ratio(actual, baseline)
        direction = 0 if ratio is None else (ratio > threshold) - (ratio < -threshold)
        flags.append(BaselineFlag(name, baseline, ratio, threshold, direction))
    return flags


def run_series(
    weeks: dict[date, dict[str, float]],
    promo,
    tet_dates,
    until: date,
    *,
    min_pct: float,
    k_sigma: float,
    sigma_weeks: int,
    lam: int,
) -> dict[date, WeekEval]:
    """One forward pass over the weeks of a series, up to and including `until`.

    `weeks` is the series' scope_weeks entry; `promo(monday)` says whether a promotion for the
    series overlaps that week. A week's flags use only the clean weeks before it. The threshold
    of a baseline is max(min_pct, k_sigma * sigma), sigma being 1.4826 x the median absolute
    deviation (around the median) of that baseline's ratio over the previous `sigma_weeks`
    clean weeks.
    """
    tet = tuple(tet_dates)
    series = {
        "value": {w: v["net_value_vnd"] for w, v in weeks.items()},
        "price": {w: v["net_value_vnd"] / v["units"] for w, v in weeks.items() if v["units"] > 0},
    }
    clean: list[date] = []
    clean_set: set[date] = set()
    ratios = {m: {n: [] for n in NAMES} for m in METRICS}
    out: dict[date, WeekEval] = {}
    for week in sorted(w for w in weeks if w <= until):
        is_tet = is_tet_week(week, tet)
        flags = {
            m: _flags(values, week, clean, clean_set, ratios[m], tet, min_pct, k_sigma, sigma_weeks)
            for m, values in series.items()
            if week in values
        }
        gated = {m: gate([f.direction for f in fl], lam) for m, fl in flags.items()}
        dirty = is_tet or promo(week) or any(gated.values())
        out[week] = WeekEval(
            is_tet,
            dirty,
            {
                m: MetricEval(series[m][week], fl, 0 if is_tet else gated[m])
                for m, fl in flags.items()
            },
        )
        if not dirty:
            clean.append(week)
            clean_set.add(week)
            for m, fl in flags.items():
                for f in fl:
                    if f.ratio is not None:
                        ratios[m][f.name].append(f.ratio)
    return out
