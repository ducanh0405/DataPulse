"""Number tools for Ask (work item C1). Watch may call them too.

`query_metric` answers "what is metric X for period P, compared with Q, for these
filters". Every number comes from sums in `Store`; ratios are always worked out from
the sums, never averaged, so any figure can be checked against a plain sum of the CSV.
A level (a stock, or outlets active in the last 28 days) is read on the last day of the
period, never added up over days.

Monthly metrics (share, household panel) are published weeks after the month. They are
answered for one month, never later than the latest month published on the run date. A
question that names no month gets the latest published one; a month not yet published
raises `Refused` with kind no_data_for_period.

Definitions come from app/metrics.yaml. Values that are not in it are rejected with
ValueError: the harness offers only allowed values, so a wrong call is a bug, not a
question to refuse. A question that leaves out a filter the metric needs raises
`NeedsFilter`, which the harness turns into a question back to the user.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from functools import cache
from pathlib import Path

import yaml

from app.share import charts, notes, periods, settings, wording
from app.share.periods import Period
from app.share.store import READ_AROUND, Excluded, Store

METRICS_FILE = Path(__file__).resolve().parent.parent / "metrics.yaml"

# The column that holds the month in each monthly table. Penetration's own `period` is a
# "12 w/e" label; its month is `period_end`, always a month end.
MONTH_COLUMN = {"share_monthly": "period", "penetration_monthly": "period_end"}
DAILY_TABLES = ("sales_daily", "sellin_daily")
# The panel table names its segment column `segment`; metrics.yaml calls it panel_segment.
TABLE_COLUMN = {"penetration_monthly": {"panel_segment": "segment"}}
# Run date until it moves to config/: the latest day of daily sales.
RUN_DATE_SOURCE = "sales_daily"
SOLD = "units_sold_before"  # for days of cover: units sold in the days before the read day


@cache
def metric_list() -> dict:
    return yaml.safe_load(METRICS_FILE.read_text(encoding="utf-8"))


class NeedsFilter(Exception):  # noqa: N818 - it is a question back, not an error
    """The metric needs one member of each of `dims` before it can be answered.
    `among`: the question named several members of the dimension, and the answer cannot
    show them all here (rows are already used), so the user picks one of those."""

    def __init__(self, metric: str, dims: list[str], among: list[str] | None = None) -> None:
        super().__init__(f"{metric} needs one member of each of {dims}")
        self.metric = metric
        self.dims = dims
        self.among = among


class NotMeasured(ValueError):
    """The metric exists, but not for this member, e.g. share for eCommerce. A real
    question, not a bug: the harness answers it with the not_measured refusal."""

    def __init__(self, metric: str, dim: str, allowed: list[str]) -> None:
        super().__init__(f"{metric} exists for {dim} {allowed} only")
        self.metric = metric
        self.dim = dim
        self.allowed = allowed


class Refused(Exception):  # noqa: N818 - a normal answer, not an error
    """The question cannot be answered from the data; `kind` is a key of refusals.yaml.
    `latest` is the closest period that can be shown, if any."""

    def __init__(
        self, kind: str, metric: str, latest: Period | None = None, extra: list[str] | None = None
    ) -> None:
        super().__init__(f"{metric}: {kind}")
        self.kind = kind
        self.metric = metric
        self.latest = latest
        self.extra = extra or []  # sentences that say why, added to the refusal


@dataclass
class Row:
    """One line of the result: the total (`member` is None) or one member of `by`."""

    member: str | None
    label: str
    value_now: float | None
    value_before: float | None
    change: float | None
    change_pct: float | None
    # Why a value is missing: "no_rows" (nothing sold there), "zero_denominator", or
    # "incomplete" (whole days of the region or channel are faulty: see Lookup.incomplete).
    missing_now: str | None = None
    missing_before: str | None = None


@dataclass
class Lookup:
    metric: str
    label: str
    unit: str
    period: Period
    compare: str
    compare_periods: list[Period]
    filters: dict[str, list[str]]  # codes, groups expanded into their members
    filter_labels: dict[str, str]  # what the user asked for, ready to display
    by: str | None
    total: Row | None  # None when the metric may not be added up across `by`
    rows: list[Row] = field(default_factory=list)
    queries: list[dict] = field(default_factory=list)  # exact calls, for the audit log
    notes: list[str] = field(default_factory=list)
    # The faulty sources the Store left out of the numbers (shown to the user, never silent).
    dropped: list[Excluded] = field(default_factory=list)
    # Faulty days of a region or channel in a period read: its figure is not given.
    incomplete: list[Excluded] = field(default_factory=list)
    # For a level: the day it is read on, and the same day in each compared period.
    at: date | None = None
    compare_at: list[date] = field(default_factory=list)
    # A level read on an earlier, clean day: (day asked, day read, the faulty sources).
    moves: list[tuple[date, date, list[Excluded]]] = field(default_factory=list)


def query_metric(
    metric: str,
    period: Period | str | None,
    compare: str | None = None,
    filters: dict[str, str | list[str]] | None = None,
    by: str | None = None,
    store: Store | None = None,
) -> Lookup:
    store = store or Store()
    spec = _metric(metric)
    if not _built(spec):
        raise NotImplementedError(f"{metric} ({spec['calc']['kind']}) is not built yet")

    compare = compare or spec["default_compare"]
    if compare not in periods.COMPARES:
        raise ValueError(f"unknown comparison {compare!r}")
    asked = _resolved(period, store)
    if asked.kind == "quarter" and spec["cadence"] == "monthly":
        if spec.get("rolling_weeks"):  # a 12-week household figure: the quarter's last month
            # Compared with the compared quarter's last month: "Q3 so với Q2" is September
            # against June, not against August.
            before = [
                periods.month(p.end.year, p.end.month)
                for p in periods.compare_periods(asked, compare, store.tet_dates())
            ]
            lk = _one_period(
                metric,
                spec,
                periods.month(asked.end.year, asked.end.month),
                compare,
                filters,
                by,
                store,
                before=before,
            )
            lk.notes.append(f"quarter_as_rolling:{asked.start:%Y-%m}")
            return lk
        return _by_month(metric, spec, asked, compare, filters or {}, store)  # share: per month
    if by == "month" or (by is None and asked.kind == "months"):
        return _by_month(metric, spec, asked, compare, filters or {}, store)
    return _one_period(metric, spec, period, compare, filters, by, store)


def _one_period(metric, spec, period, compare, filters, by, store, before=None) -> Lookup:
    """The lookup for one period taken as a whole (several months added up included).
    `before`: the periods to compare with, when not the ones `compare` gives for `period`."""
    source = spec["source"]
    calc = spec["calc"]

    notes = []
    if spec["cadence"] == "monthly":
        period, note = _month(metric, source, period, store)
        notes += note
    else:
        period = _period(period, store.latest(source))
    if before is None:
        before = periods.compare_periods(period, compare, store.tet_dates())

    if by is not None and by not in spec["filters"]:
        raise ValueError(f"{metric} cannot be broken down by {by!r}")
    codes, labels = _filters(spec, filters or {}, by)
    # Several brands ("milo vs đối thủ B") are one row each, never added into one share.
    if len(codes.get("brand", [])) > 1 and by != "brand":
        if by is not None:
            raise NeedsFilter(metric, ["brand"], among=codes["brand"])
        by = "brand"

    # A dimension the metric may not be added up across must be one member, or the
    # answer is given per member and has no total. Rows across two dimensions would be
    # too many to read, so then the user is asked to choose.
    total_allowed = True
    missing = [d for d in spec.get("requires", []) if len(codes.get(d, [])) != 1 and by != d]
    if len(missing) > 1 or (missing and by is not None):
        # Never ask for a dimension the question named: it named several members of it.
        unnamed = [d for d in missing if d not in codes]
        if not unnamed:  # a group named ("miền Nam"): pick one of its members
            raise NeedsFilter(metric, [missing[0]], among=codes[missing[0]])
        raise NeedsFilter(metric, unnamed)
    if missing:
        by, total_allowed = missing[0], False
        notes.append(f"no_total_across_{by}")
    if by is not None and by not in spec.get("additive_over", []):
        total_allowed = False

    columns = _columns(calc)
    queries: list[dict] = []

    # A level is the value on the last day: the period is narrowed to that one day, the
    # latest one in the period that no faulty source spoils (moving the compared days by as
    # much). Leaving a distributor out of a level would not do: the outlets it serves still
    # count in the region's total, so the figure would read low.
    level = "at" in calc
    moves = []
    bad: dict[date, list[Excluded]] = {}
    if level:
        bad = store.bad_days(source, period.start, period.end, codes, columns)
        day = period.end
        while day in bad and day > period.start:
            day -= timedelta(days=1)
        if day in bad:  # no clean day: the last one is read and said to be incomplete
            day = period.end
        elif day != period.end:
            why = _union(bad[d] for d in bad if d > day)
            moves.append((period.end, day, why))
        back = period.end - day
        read_now = Period(day, day, "day")
        read_before = [Period(p.end - back, p.end - back, "day") for p in before]
        for p in read_before:
            bad |= store.bad_days(source, p.end, p.end, codes, columns)
    else:
        read_now, read_before = period, before
    # Every period of this answer is read with the same span (the periods, not the gap between
    # them), so a distributor that is faulty in one of them is left out of all of them (like for
    # like). A cover also reads the sales of the days before each day. A level's faulty day is
    # not in the span: it is not compared at all.
    lead = timedelta(days=calc["sold_days"]) if calc["kind"] == "cover" else timedelta(0)
    span = [(p.start - lead, p.end) for p in [read_now, *read_before] if p.end not in bad]
    span = span or [(read_now.start - lead, read_now.end)]

    def sums(p: Period) -> dict[str | None, dict]:
        if "." in calc.get("denominator", ""):  # denominator from a reference table
            return _sums_with_universe(store, source, calc, p, codes, by, queries, span)
        if source in MONTH_COLUMN:
            return _month_sums(store, source, calc, p, codes, by, queries)
        if calc["kind"] == "cover":
            return _cover_sums(store, source, calc, p, codes, by, queries, span)
        return _sums(store, source, columns, p, codes, by, queries, span)

    incomplete: list[Excluded] = []

    def read(p: Period) -> dict[str | None, dict]:
        """sums(p), with the members that lost whole faulty days marked "excluded"."""
        first = len(queries)
        out = sums(p)
        hit = _incomplete(store, queries[first:])
        if level and p.end in bad:
            hit += [e for e in bad[p.end] if e not in hit]
        for e in hit:
            for key, s in out.items():
                if key is None or by not in e.series or e.series[by] == key:
                    s["excluded"] = True
        incomplete.extend(e for e in hit if e not in incomplete)
        return out

    now = read(read_now)
    then = [read(p) for p in read_before]
    dropped = [e for e in _dropped(store, queries) if e not in incomplete]
    _refuse_if_too_much_left_out(metric, store, source, queries, dropped, read_now, read_before)

    members = sorted({m for m in now if m is not None} | {m for t in then for m in t if m})
    rows = [_row(m, _member_label(by, m), calc, now, then) for m in members] if by else []
    total = _row(None, wording.label(spec), calc, now, then) if total_allowed else None

    return Lookup(
        metric=metric,
        label=wording.label(spec),
        unit=spec["unit"],
        period=period,
        compare=compare,
        compare_periods=before,
        filters=codes,
        filter_labels=labels,
        by=by,
        total=total,
        rows=rows,
        queries=queries,
        notes=notes,
        dropped=dropped,
        incomplete=incomplete,
        at=read_now.end if level else None,
        compare_at=[p.end for p in read_before] if level else [],
        moves=moves,
    )


# -- months one by one (fix 7 after the honest score) ----------------------------------


def _resolved(period: Period | str | None, store) -> Period:
    """The period as dates, without the checks a single lookup makes."""
    if isinstance(period, Period):
        return period
    if period is None:
        return Period(date.min, date.min, "none")  # no period: never "months"
    return periods.resolve(period, store.latest(RUN_DATE_SOURCE))


def _by_month(metric, spec, span: Period, compare, filters, store) -> Lookup:
    """One row per calendar month of `span` ("3 tháng gần đây, từng tháng"), each against
    its own comparison: the same month a year back, or the month before. A total over the
    whole span only for a number that adds up over time (a sum or a ratio of sums); a
    level or a monthly figure has none. Months not published yet are left out."""
    if span.kind == "none":
        raise ValueError("a breakdown by month needs a period")
    if compare == "l4w":
        raise ValueError("the 4-week average applies to a day or a week only")
    months, unpublished = [], []
    for m in periods.months_in(span):
        try:
            months.append((m, query_metric(metric, m, compare, filters, None, store)))
        except Refused:
            if spec["cadence"] != "monthly":
                raise
            unpublished.append(m)
    if not months:
        raise Refused("no_data_for_period", metric)
    for _, lk in months:
        if lk.total is None:  # the month itself needs rows: two breakdowns, too many
            named = lk.filters.get(lk.by, [])
            raise NeedsFilter(metric, [lk.by], among=named if len(named) > 1 else None)
    first = months[0][1]
    adds_up = spec["cadence"] != "monthly" and "at" not in spec["calc"]
    total_lk = None
    if adds_up and len(months) > 1:
        total_lk = _one_period(metric, spec, span, compare, filters, None, store)
    rows = [
        # A level is read on the month's last day, and says which: "Tháng 8/2026, ngày 31/08".
        replace(
            lk.total,
            member=f"{m.start:%Y-%m}",
            label=(
                wording.say(
                    f"{m.label()}, ngày {lk.at:%d/%m}",
                    f"{m.label()}, on {wording.day(lk.at, year=False)}",
                )
                if lk.at
                else m.label()
            ),
        )
        for m, lk in months
    ]
    queries = [q for _, lk in months for q in lk.queries] + (total_lk.queries if total_lk else [])
    notes = [] if adds_up else ["no_total_across_month"]
    notes += [f"not_published:{m.start:%Y-%m}" for m in unpublished]
    return Lookup(
        metric=metric,
        label=first.label,
        unit=first.unit,
        period=span,  # as asked; months not published yet are named in `notes`
        compare=compare,
        compare_periods=(
            total_lk.compare_periods
            if total_lk
            else [p for _, lk in months for p in lk.compare_periods]
        ),
        filters=first.filters,
        filter_labels=first.filter_labels,
        by="month",
        total=total_lk.total if total_lk else None,
        rows=rows,
        queries=queries,
        notes=notes,
        dropped=_union(lk.dropped for lk in [*(lk for _, lk in months), total_lk] if lk),
        incomplete=_union(lk.incomplete for lk in [*(lk for _, lk in months), total_lk] if lk),
        moves=[m for _, lk in months for m in lk.moves],
    )


def _union(lists) -> list:
    out: list = []
    for xs in lists:
        out += [x for x in xs if x not in out]
    return out


def _exclusions(store, x: dict, span=None) -> list[Excluded]:
    """The faulty sources that changed the read logged as `x`."""
    if any(not v for v in x.get("filters", {}).values()):  # e.g. no product in that segment
        return []
    return store.exclusions(
        x["table"],
        x.get("start"),
        x.get("end"),
        x.get("filters"),
        x.get("date_column", "date"),
        span=span or x.get("span"),
        sums=x.get("sums"),
        products=x.get("products"),
        group_by=x.get("group_by"),
    )


def _dropped(store, queries: list[dict]) -> list[Excluded]:
    """The faulty sources the Store left out of, or read around in, `queries`, each once."""
    return _union(_exclusions(store, x) for x in queries)


def _incomplete(store, queries: list[dict]) -> list[Excluded]:
    """The faulty regions or channels that lost whole days in the reads of one period: that
    period's figure is incomplete, so it is neither given nor compared."""
    return _union(
        [
            e
            for e in _exclusions(store, x, span=[(x.get("start"), x.get("end"))])
            if not e.by_distributor and e.rule not in READ_AROUND and e.days
        ]
        for x in queries
    )


def _refuse_if_too_much_left_out(metric, store, source, queries, dropped, now, before) -> None:
    """Refuse when the distributors left out made more than `max_left_out_share` of the figure,
    measured where they did report: the compared periods, or else the 28 days before."""
    lost = {
        (e.series["npp_id"], e.series.get("sku"))
        for e in dropped
        if e.by_distributor and e.rule not in READ_AROUND and e.source == source
    }
    read = next((x for x in queries if x["table"] == source and x.get("sums")), None)
    if not lost or read is None or any(not v for v in read["filters"].values()):
        return
    column = read["sums"][0]
    base = before or [
        Period(now.start - timedelta(days=28), now.start - timedelta(days=1), "range")
    ]
    total = part = 0.0
    for p in base:
        args = {"start": p.start, "end": p.end, "clean": False}
        total += store.aggregate(source, [column], filters=read["filters"], **args)[0][column] or 0
        for npp, sku in lost:
            only = {**read["filters"], "npp_id": [npp]}
            if sku is not None:
                if "sku" in only and sku not in only["sku"]:
                    continue
                only["sku"] = [sku]
            part += store.aggregate(source, [column], filters=only, **args)[0][column] or 0
    limit = settings.config()["quality"]["max_left_out_share"]
    if total and part / total > limit:
        share = wording.number(part / total * 100, 0)
        raise Refused(
            "too_much_left_out",
            metric,
            extra=[
                *notes.sentences([e for e in dropped if e.by_distributor]),
                wording.say(
                    f"Phần bị loại thường chiếm khoảng {share}% con số này.",
                    f"What is left out usually makes about {share}% of this figure.",
                ),
            ],
        )


# -- inputs -----------------------------------------------------------------------------


def _metric(key: str) -> dict:
    metrics = metric_list()["metrics"]
    if key not in metrics:
        raise ValueError(f"unknown metric {key!r}")
    return metrics[key]


def _built(spec: dict) -> bool:
    kind = spec["calc"]["kind"]
    if spec["cadence"] == "monthly":
        return kind in ("level", "share")
    return kind in ("sum", "ratio", "level", "cover")


def _month(metric: str, source: str, asked: Period | str | None, store) -> tuple[Period, list]:
    """The month to answer for a monthly metric, and a note when it was not asked for."""
    run_date = store.latest(RUN_DATE_SOURCE)
    key = store.latest_published(source, run_date, MONTH_COLUMN[source])
    if key is None:
        raise Refused("no_data_for_period", metric)
    year, month = (key.year, key.month) if isinstance(key, date) else map(int, key.split("-"))
    latest = periods.month(year, month)
    if isinstance(asked, str):
        asked = periods.resolve(asked, run_date)
    if asked is None or asked.kind != "month":
        return latest, ["latest_month_shown"]
    if asked.start > latest.start:
        raise Refused("no_data_for_period", metric, latest)
    return periods.month(asked.start.year, asked.start.month), []


def _period(period: Period | str | None, latest: date) -> Period:
    if period is None:
        raise ValueError("a daily metric needs a period")
    if isinstance(period, str):
        return periods.resolve(period, latest)
    if period.start > latest:
        raise ValueError(f"period starts after the latest loaded day {latest}")
    if period.end > latest:  # runs past the data: cut at the latest day, compare like for like
        return Period(period.start, latest, period.kind, partial=True)
    return period


def _filters(spec: dict, given: dict, by: str | None = None) -> tuple[dict, dict]:
    """Check filters against metrics.yaml; expand groups; fill in defaults (brand Milo,
    narrow category, Total Milo) unless broken down by that dimension; return codes and
    display labels."""
    dims = metric_list()["dimensions"]
    given = dict(given)
    for dim in spec["filters"]:
        if dim not in given and dim != by and "default" in dims[dim]:
            given[dim] = dims[dim]["default"]
    codes: dict[str, list[str]] = {}
    labels: dict[str, str] = {}
    fixed = spec.get("fixed_filters", {})
    for dim, value in given.items():
        values = [value] if isinstance(value, str) else list(value)
        if dim in fixed:
            if values != [fixed[dim]]:
                raise ValueError(f"{spec['label']['en']} exists for {dim} {fixed[dim]} only")
            continue
        if dim not in spec["filters"]:
            raise ValueError(f"{spec['label']['en']} cannot be filtered by {dim!r}")
        members, groups = dims[dim]["members"], dims[dim].get("groups", {})
        expanded, shown = [], []
        for v in values:
            if v in groups:
                expanded += groups[v]["members"]
                shown.append(wording.label(groups[v]))
            elif v in members:
                expanded.append(v)
                shown.append(wording.label(members[v]))
            else:
                raise ValueError(f"unknown {dim} {v!r}")
        allowed = spec.get(f"allowed_{dim}s")
        if allowed and set(expanded) - set(allowed):
            raise NotMeasured(spec["label"]["en"], dim, allowed)
        codes[dim] = sorted(set(expanded))
        labels[dim] = ", ".join(shown)
    return codes, labels


def _member_label(dim: str | None, code: str) -> str:
    member = metric_list()["dimensions"][dim]["members"].get(code)
    return wording.label(member) if member else code  # unknown code: shown as it is


def _columns(calc: dict) -> list[str]:
    if calc["kind"] in ("sum", "level"):
        return [calc["column"]]
    if calc["kind"] == "cover":  # stock on the day, units sold in the days before
        return [calc["column"], SOLD]
    if calc["kind"] == "share":  # brand share × category value, and category value
        return [f"{calc['brand_column']}_x_{calc['category_column']}", calc["category_column"]]
    return [calc["numerator"], calc["denominator"]]


# -- reading ----------------------------------------------------------------------------


def _skus_of(segments: list[str]) -> list[str]:
    skus = metric_list()["dimensions"]["sku"]["members"]
    return sorted(k for k, v in skus.items() if v["segment"] in segments)


def _sums(store, source, columns, p, codes, by, queries, span=None) -> dict[str | None, dict]:
    """Sums per member of `by` (key None holds the total), from one call to Store."""
    table_filters = dict(codes)
    group = by
    # The daily tables have no segment column: a segment is its products.
    if "segment" in table_filters:
        skus = _skus_of(table_filters.pop("segment"))
        if "sku" in table_filters:
            skus = sorted(set(skus) & set(table_filters["sku"]))
        table_filters["sku"] = skus
    if by == "segment":
        group = "sku"
    args = {
        "table": source,
        "sums": columns,
        "start": p.start,
        "end": p.end,
        "filters": table_filters,
        "group_by": [group] if group else [],
        "span": span,
    }
    queries.append(_logged(args))
    if any(not v for v in table_filters.values()):  # e.g. segment RTD and a powder product
        return {None: {**dict.fromkeys(columns, None), "rows": 0}}
    result = store.aggregate(**args)

    out: dict[str | None, dict] = {}
    for r in result:
        key = r.get(group) if group else None
        if by == "segment":
            sku = metric_list()["dimensions"]["sku"]["members"].get(key)
            key = sku["segment"] if sku else key  # unknown code: its own line, no segment
        if key is not None:
            _add(out.setdefault(key, _zero(columns)), r, columns)
        _add(out.setdefault(None, _zero(columns)), r, columns)
    return out or {None: _zero(columns)}


def _month_sums(store, source, calc, p, codes, by, queries) -> dict[str | None, dict]:
    """Sums for one month of a monthly table; the month is matched on MONTH_COLUMN.

    A share is worked out again from values, never averaged: brand value is
    share % × category value, summed, then divided by the summed category value.
    """
    columns = _columns(calc)
    share = calc["kind"] == "share"
    column = MONTH_COLUMN[source]
    key = p.end if column == "period_end" else f"{p.start:%Y-%m}"
    rename = TABLE_COLUMN.get(source, {})
    group = rename.get(by, by)
    args = {
        "table": source,
        "sums": [calc["category_column"]] if share else columns,
        "products": [(calc["brand_column"], calc["category_column"])] if share else [],
        "start": key,
        "end": key,
        "filters": {rename.get(d, d): v for d, v in codes.items()},
        "group_by": [group] if group else [],
        "date_column": column,
    }
    queries.append({**args, "start": str(key), "end": str(key)})
    out: dict[str | None, dict] = {}
    for r in store.aggregate(**args):
        for k in [None, r[group]] if group else [None]:
            _add(out.setdefault(k, _zero(columns)), r, columns)
    return out or {None: _zero(columns)}


def _sums_with_universe(
    store, source, calc, p, codes, by, queries, span=None
) -> dict[str | None, dict]:
    """Numerator from `source`, denominator from a reference table, e.g. active outlets
    over all outlets in each region and channel (numeric distribution).

    The denominator counts only the region and channel pairs where the product is sold,
    that is, has a row in `source` that day (powder has none in OOH). ASSUMPTION, agreed
    15/11/2026; see the note in metrics.yaml.
    """
    num, den = calc["numerator"], calc["denominator"]
    columns = [num, den]
    den_table, den_column = den.split(".")
    pair = ["region", "channel"]
    ref_args = {
        "table": den_table,
        "sums": [den_column],
        "filters": {d: v for d, v in codes.items() if d in pair},
        "group_by": pair,
    }
    args = {
        "table": source,
        "sums": [num],
        "start": p.start,
        "end": p.end,
        "filters": codes,
        "group_by": [*pair, "sku"],
        "span": span,
    }
    queries.append(ref_args)
    queries.append(_logged(args))
    universe = {(r["region"], r["channel"]): r[den_column] for r in store.aggregate(**ref_args)}

    out: dict[str | None, dict] = {}
    for r in store.aggregate(**args):
        part = {num: r[num], den: universe[(r["region"], r["channel"])], "rows": r["rows"]}
        keys = [None, r[by]] if by else [None]
        for key in keys:
            _add(out.setdefault(key, _zero(columns)), part, columns)
    return out or {None: _zero(columns)}


def _cover_sums(store, source, calc, p, codes, by, queries, span) -> dict[str | None, dict]:
    """Stock on day `p` (added up over distributors) and units sold in the traditional
    channel in the `sold_days` days before it, per member of `by`.

    A distributor (or product of one) left out of one side is left out of the other too, over
    the same span: stock without its sales, or sales without its stock, would skew the ratio.
    Both sides are read per distributor and product so those rows can be dropped here."""
    days = calc["sold_days"]
    before = Period(p.start - timedelta(days=days), p.start - timedelta(days=1), "range")
    sold_codes = {**codes, "channel": ["TT"]}  # distributor stock is traditional trade only
    sides = [
        (source, calc["column"], p, codes),
        (calc["sold_source"], calc["sold_column"], before, sold_codes),
    ]
    first, last = min(a for a, _ in span), max(b for _, b in span)
    lost = [
        e.series
        for table, column, _, filters in sides
        for e in store.exclusions(table, first, last, filters, span=span, sums=[column])
        if e.by_distributor and e.rule not in READ_AROUND
    ]
    group = list(dict.fromkeys([*([by] if by else []), "npp_id", "sku"]))
    totals = []
    for table, column, period, filters in sides:
        args = {
            "table": table,
            "sums": [column],
            "start": period.start,
            "end": period.end,
            "filters": filters,
            "group_by": group,
            "span": span,
        }
        queries.append(_logged(args))
        out: dict[str | None, dict] = {}
        for r in store.aggregate(**args):
            if any(all(r[k] == v for k, v in e.items() if k in group) for e in lost):
                continue
            for key in [None, r[by]] if by else [None]:
                _add(out.setdefault(key, _zero([column])), r, [column])
        totals.append(out)
    stock, sold = totals
    return {
        key: {
            calc["column"]: s[calc["column"]],
            SOLD: (sold.get(key) or {}).get(calc["sold_column"]),
            "rows": s["rows"],
        }
        for key, s in stock.items()
    }


def _logged(args: dict) -> dict:
    """A call to Store as it is kept in the audit log: dates as text."""
    day = lambda d: d.isoformat() if isinstance(d, date) else d  # noqa: E731
    span = [[day(d) for d in r] for r in args["span"]] if args.get("span") else None
    return {**args, "start": day(args["start"]), "end": day(args["end"]), "span": span}


def _zero(columns: list[str]) -> dict:
    return {**dict.fromkeys(columns, 0), "rows": 0}


def _add(acc: dict, r: dict, columns: list[str]) -> None:
    for c in [*columns, "rows"]:
        if r[c] is not None:
            acc[c] = (acc[c] or 0) + r[c]


# -- values -----------------------------------------------------------------------------


def _value(calc: dict, s: dict | None) -> tuple[float | None, str | None]:
    if s is not None and s.get("excluded"):
        return None, "incomplete"
    if s is None or not s["rows"]:
        return None, "no_rows"
    if calc["kind"] in ("sum", "level"):
        return s[calc["column"]], None
    if calc["kind"] == "cover":  # stock / average daily sell-out
        sold = s[SOLD]
        if not sold:
            return None, "zero_denominator"
        return s[calc["column"]] / (sold / calc["sold_days"]), None
    if calc["kind"] == "share":  # already in percent: Σ(share % × category) / Σ category
        num, den = _columns(calc)
        return (s[num] / s[den], None) if s[den] else (None, "zero_denominator")
    den = s[calc["denominator"]]
    if not den:
        return None, "zero_denominator"
    return s[calc["numerator"]] / den * calc.get("scale", 1), None


def _before(calc: dict, then: list[dict], key) -> tuple[float | None, str | None]:
    """Value of the comparison. With several periods (4-week average): for a sum, the
    total divided by the number of periods; for a level, the average of the levels on
    each period's last day; for a ratio, one ratio over all periods."""
    if not then:
        return None, None
    parts = [t.get(key) for t in then]
    if any(p is not None and p.get("excluded") for p in parts):
        return None, "incomplete"
    if any(p is None or not p["rows"] for p in parts):
        return None, "no_rows"
    pooled = _zero(list(parts[0].keys() - {"rows"}))
    for p in parts:
        _add(pooled, p, list(pooled.keys() - {"rows"}))
    value, missing = _value(calc, pooled)
    if value is not None and calc["kind"] in ("sum", "level") and len(parts) > 1:
        value = value / len(parts)
    return value, missing


def _row(key, label, calc, now, then) -> Row:
    v_now, miss_now = _value(calc, now.get(key))
    v_before, miss_before = _before(calc, then, key)
    change = change_pct = None
    if v_now is not None and v_before is not None:
        change = v_now - v_before
        change_pct = change / v_before * 100 if v_before else None
    return Row(key, label, v_now, v_before, change, change_pct, miss_now, miss_before)


# -- the one-page report (F11) ------------------------------------------------------------

REPORT_WEEKS = 12  # weeks in the trend line, the report's week last
REPORT_WORDS = {  # the few words the report adds to metrics.yaml's names: (vi, en)
    "title": ("Báo cáo {region}, tuần {week}/{year}", "{region} report, week {week}/{year}"),
    "by_week": ("{metric} theo tuần, {region}", "{metric} by week, {region}"),
    "by_channel": (
        "{metric} theo kênh, {region}, tuần {week}",
        "{metric} by channel, {region}, week {week}",
    ),
    "actual": ("Thực tế", "Actual"),
}


def make_report(
    store: Store, region: str, week: str, lang: str, alerts: list[dict] | None = None
) -> dict:
    """One page for a region and an ISO week ("2026-W46"), in the shape of the API contract's
    Report. Tiles: sales for the week and value share (the latest month published); a tile that
    cannot be worked out is left out, never made up. Penetration is not here: the household
    panel has no region. `alerts` come from the caller (the brief) and are cut to the region.
    Raises ValueError for an unknown region, week or language."""
    if lang not in wording.LANGUAGES:
        raise ValueError(f"unknown language {lang!r}; expected one of {wording.LANGUAGES}")
    code, member = _report_region(region)
    year, number = _report_week(week)
    asked = periods.iso_week(year, number)
    if asked.start > store.latest(RUN_DATE_SOURCE):
        raise ValueError(f"no data for week {week}: the data ends {store.latest(RUN_DATE_SOURCE)}")
    where = {"region": [code]}

    with wording.use(lang):
        word = lambda key, **kw: wording.say(*REPORT_WORDS[key]).format(**kw)  # noqa: E731
        name = wording.label(member)
        lookup = query_metric("sales", asked, filters=where, store=store)
        tiles = [_tile("sales", lookup, store.latest("sales_daily").isoformat())]
        try:
            share = query_metric("value_share", None, filters=where, store=store)
            tiles.append(_tile("value_share", share, f"{share.period.start:%Y-%m}"))
        except Refused:  # no month published yet
            pass
        tiles = [t for t in tiles if t["value"] is not None]

        weeks = [periods.iso_week(*(asked.start - timedelta(weeks=n)).isocalendar()[:2])
                 for n in range(REPORT_WEEKS - 1, -1, -1)]  # fmt: skip
        points = []
        for w in weeks:
            total = query_metric("sales", w, filters=where, store=store).total
            points.append((_week_key(w), total.value_now, total.value_before))
        title = word("by_week", metric=lookup.label, region=name)
        trend = charts.line(
            title, lookup.unit, points, word("actual"), wording.label(_compare(lookup.compare))
        )
        by_channel = query_metric("sales", asked, filters=where, by="channel", store=store)
        bars = [(r.member, r.value_now, None) for r in by_channel.rows]
        title = word("by_channel", metric=lookup.label, region=name, week=number)
        bar = charts.bar_h(title, lookup.unit, bars, word("actual"), None)
        report_title = word("title", region=name, week=number, year=year)

    names = {code, *member["label"].values()}
    mine = [a for a in alerts or [] if a.get("scope", {}).get("region") in names]
    return {"title": report_title, "tiles": tiles, "alerts": mine, "charts": [trend, bar]}


def _report_region(asked: str) -> tuple[str, dict]:
    """The region's code and its metrics.yaml entry, from its code, Vietnamese or English name."""
    for code, member in metric_list()["dimensions"]["region"]["members"].items():
        if asked.strip().lower() in {code.lower(), *(n.lower() for n in member["label"].values())}:
            return code, member
    raise ValueError(f"unknown region {asked!r}")


def _report_week(asked: str) -> tuple[int, int]:
    m = re.fullmatch(r"(\d{4})-W(\d{2})", asked.strip())
    if m:
        try:
            periods.iso_week(int(m[1]), int(m[2]))
            return int(m[1]), int(m[2])
        except ValueError:
            pass
    raise ValueError(f"unknown week {asked!r}; expected an ISO week such as 2026-W46")


def _week_key(p: Period) -> str:
    year, number, _ = p.start.isocalendar()
    return f"{year}-W{number:02d}"


def _compare(key: str) -> dict:
    return metric_list()["periods"]["compare"][key]


def _tile(key: str, lk: Lookup, through: str) -> dict:
    total = lk.total
    return {
        "metric": {"key": key, "label": lk.label},
        "value": total.value_now,
        "unit": wording.unit(lk.unit),
        "deviation_pct": total.change_pct,
        "through": through,
    }
