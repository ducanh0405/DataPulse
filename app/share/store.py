"""Load the data files into DuckDB and read them. The only module that runs SQL (ADR 0004).

It loads and reads. `check_quality` detects missing days, days loaded twice, impossible
values, unknown codes and units written as cartons; `quality_gate` reports them as the faulty
sources, one plain sentence each, in the language being written (wording.use). Neither raises
or stops the run. `aggregate` reads around them by default, so Ask and Watch read the same
clean numbers; `exclusions` names what a given read lost, and `bad_days` the days a
single-day figure should not be read on.

How each problem is read around (agreed 17/11/2026):
- loaded twice: one copy is kept; the data is otherwise right.
- unknown code: the rows stay in totals; only a read by or for that code leaves them out.
- an impossible value or units written as cartons spoils only its own columns (`columns`): a
  read that does not use them keeps the rows (the territory overlap spoils active outlets,
  not sales).
- a faulty distributor goes out of the whole read (every compared period), like for like.
- a faulty region or channel loses its bad days; the caller says the period is incomplete.

Table and column names are checked against the loaded tables before they go into SQL;
filter values are always passed as parameters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import duckdb

from app.share import notes

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "data" / "raw"

# Only these files are loaded. data/answer_key/ is never read here: the engine must not
# see the planted incidents.
TABLES = (
    "sales_daily",
    "sellin_daily",
    "share_monthly",
    "penetration_monthly",
    "dim_date",
    "dim_product",
    "dim_region_channel",
    "dim_distributor",
    "promotions",
    "price_changes",
)

# Columns read as text even when they look like numbers or dates.
TEXT_COLUMNS = {
    "share_monthly": {"period": "VARCHAR"},
    "penetration_monthly": {"period": "VARCHAR"},
}

# What makes one row unique, per table (npp_id is empty for channels without a distributor).
KEYS = {
    "sales_daily": ("date", "region", "channel", "sku", "npp_id"),
    "sellin_daily": ("date", "region", "sku", "npp_id"),
    "share_monthly": ("period", "region", "channel", "segment", "category_basis", "brand"),
    "penetration_monthly": ("period", "area", "segment"),
    "dim_date": ("date",),
    "dim_product": ("sku",),
    "dim_region_channel": ("region", "channel"),
    "dim_distributor": ("npp_id",),
    "promotions": ("promo_id",),
    "price_changes": ("effective_date", "scope"),
}
# Daily tables: one row a day expected for each of these columns' values. A series runs from
# its first day to the table's last day, so a distributor that stops early is reported too.
# shortcut: a day missing for a single sku is not seen; add sku here if that matters.
DAILY = {"sales_daily": ("region", "channel", "npp_id"), "sellin_daily": ("region", "npp_id")}
# Counts, money and stock can never be below zero; shares are percentages.
NON_NEGATIVE = (
    "units", "net_value_vnd", "active_outlets_28d", "buying_outlets", "sell_in_units",
    "sell_in_value_vnd", "distributor_stock_units", "days_of_cover", "category_value_vnd",
)  # fmt: skip
PERCENT = ("value_share_pct", "volume_share_pct", "penetration_pct")
# Column -> the dim table and column that list its allowed values.
CODES = {
    "region": ("dim_region_channel", "region"),
    "sku": ("dim_product", "sku"),
    "npp_id": ("dim_distributor", "npp_id"),
}
# A faulty source is a series (region, channel, distributor) on the days that are bad: these
# key columns name the series, and the time column gives the days.
TIME_COLUMNS = ("date", "period", "effective_date")
SERIES_COLUMNS = ("region", "area", "channel", "npp_id")
# A cartons error belongs to one product of one NPP; an unknown code names the code itself.
EXTRA_SERIES = {"unit_mismatch": ("sku",), "unknown_code": ("sku",)}
# Rules whose rows are read around rather than left out: one copy of a day loaded twice is kept,
# and rows with an unknown code stay in totals.
READ_AROUND = ("loaded_twice", "unknown_code")
# A unit price above 5x or below 1/5 of its series' median is a unit error: a x24 cartons jump is
# far outside any real price move.
UNIT_PRICE_JUMP = 5


@dataclass(frozen=True)
class Finding:
    """One data problem. `rows` counts what is affected; `examples` holds up to five keys."""

    source: str  # table name
    rule: str  # missing_days | loaded_twice | impossible_value | unknown_code | unit_mismatch
    detail: str  # which distributor, test or column
    rows: int
    examples: list[tuple]
    scopes: list[dict] = field(default_factory=list)  # every bad day and series, not just 5
    columns: tuple[str, ...] = ()  # the columns the problem spoils; () = the whole row


@dataclass(frozen=True)
class Excluded:
    """One faulty source: `series` on `days`; `series` is empty when the whole table is bad."""

    source: str  # table name
    rule: str
    detail: str  # the finding's detail: which test or column
    series: dict[str, str]  # e.g. {"region": "HCMC", "channel": "TT", "npp_id": "NPP-HCMC-01"}
    days: list  # dates (or periods), oldest first
    columns: tuple[str, ...] = ()  # the columns it spoils; () = the whole row

    @property
    def by_distributor(self) -> bool:
        return "npp_id" in self.series

    def spoils(self, columns) -> bool:
        """Whether a read of `columns` must leave this source's rows out (not just read around
        them): every rule but READ_AROUND, when it spoils the whole row or one of `columns`."""
        if self.rule in READ_AROUND:
            return False
        return not self.columns or columns is None or bool(set(self.columns) & set(columns))


@dataclass(frozen=True)
class QualityReport:
    findings: list[Finding]
    excluded: list[Excluded]
    lines: list[str]  # one plain sentence per excluded source, same order, current language
    ok: bool  # True when nothing was found


def _holds_a_day(days: list, span: list) -> bool:
    """Whether one of the bad `days` falls inside one of the (start, end) ranges of `span`
    (an open end allows any day). An entry with no day to compare says nothing about when, so
    it counts as holding one."""
    ranges = [tuple(date.fromisoformat(x) if isinstance(x, str) else x for x in r) for r in span]
    dated = [d for d in days if isinstance(d, date)]
    return not dated or any(
        (low is None or d >= low) and (high is None or d <= high)
        for d in dated
        for low, high in ranges
    )


@dataclass(frozen=True)
class _Read:
    """What one read uses: the columns it adds up (None: all) and the columns it groups by or
    filters on."""

    columns: list[str] | None
    by: set[str]


class Store:
    def __init__(self, raw_dir: Path = RAW, db_path: str = ":memory:") -> None:
        self.con = duckdb.connect(db_path)
        self._columns: dict[str, set[str]] = {}
        self._gate: tuple[list[Finding], list[Excluded]] | None = None  # never text: language
        for table in TABLES:
            path = raw_dir / f"{table}.csv"
            if not path.exists():
                raise FileNotFoundError(f"{path} missing; run: uv run python scripts/gendata.py")
            types = TEXT_COLUMNS.get(table)
            self.con.execute(
                f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_csv(?, header = true"
                + (", types = ?" if types else "")
                + ")",
                [str(path), types] if types else [str(path)],
            )
            cols = self.con.execute(f"DESCRIBE {table}").fetchall()
            self._columns[table] = {c[0] for c in cols}

    def _check(self, table: str, columns: list[str]) -> None:
        if table not in self._columns:
            raise ValueError(f"unknown table: {table!r}")
        unknown = [c for c in columns if c not in self._columns[table]]
        if unknown:
            raise ValueError(f"unknown columns in {table}: {unknown}")

    def aggregate(
        self,
        table: str,
        sums: list[str],
        start: date | str | None = None,
        end: date | str | None = None,
        filters: dict[str, list[str]] | None = None,
        group_by: list[str] | None = None,
        date_column: str = "date",
        products: list[tuple[str, str]] | None = None,
        clean: bool = True,
        span: list[tuple[date | str | None, date | str | None]] | None = None,
    ) -> list[dict]:
        """Sum `sums` over rows between `start` and `end` (inclusive) that match `filters`.

        Faulty sources (see `quality_gate`) are read around as the module docstring says,
        unless `clean=False`, which only the quality code and its tests use. A faulty
        distributor is left out of the whole read when its bad days fall in `span`, and not at
        all otherwise. `span` is the (start, end) of this read unless the caller reads several
        periods together (a comparison) and lists all of them, so every period uses the same
        distributors; the gaps between the periods do not count. A faulty region or channel
        loses only its bad days.

        `filters` maps a column to the values allowed in it. Each pair (a, b) in
        `products` adds SUM(a * b) as `a_x_b`, e.g. a share weighted by category value.
        Returns one dict per group, sorted by the group columns; with no `group_by`, one
        dict for the whole set.
        """
        filters = filters or {}
        group_by = group_by or []
        products = products or []
        used = list(sums) + [c for pair in products for c in pair]
        used += list(filters) + group_by + ([date_column] if start or end else [])
        self._check(table, used)

        where, params = self._where(start, end, filters, date_column)
        read = _Read([*sums, *[c for pair in products for c in pair]], {*group_by, *filters})
        if clean and (drop := self._drop(table, span or [(start, end)], read)):
            where.append(f"NOT COALESCE({drop[0]}, FALSE)")
            params += drop[1]

        select = group_by + [f"SUM({c}) AS {c}" for c in sums]
        select += [f"SUM({a} * {b}) AS {a}_x_{b}" for a, b in products] + ["COUNT(*) AS rows"]
        sql = f"SELECT {', '.join(select)} FROM {table}"
        if where:
            sql += " WHERE " + " AND ".join(where)
        if group_by:
            sql += f" GROUP BY {', '.join(group_by)} ORDER BY {', '.join(group_by)}"
        cur = self.con.execute(sql, params)
        names = [d[0] for d in cur.description]
        return [dict(zip(names, row, strict=True)) for row in cur.fetchall()]

    @staticmethod
    def _where(start, end, filters: dict[str, list[str]], date_column: str) -> tuple[list, list]:
        where, params = [], []
        if start is not None:
            where.append(f"{date_column} >= ?")
            params.append(start)
        if end is not None:
            where.append(f"{date_column} <= ?")
            params.append(end)
        for column, values in filters.items():
            if not values:
                raise ValueError(f"filter on {column} has no values")
            where.append(f"{column} IN ({', '.join('?' * len(values))})")
            params.extend(values)
        return where, params

    def _takes_out(
        self, table: str, e: Excluded, span: list, read: _Read
    ) -> tuple[str, list] | None:
        """SQL test, and its parameters, true for the rows of `table` that `e` takes out of a
        read of `read.columns` over `span`; None when it takes out none."""
        series, days = dict(e.series), e.days
        time = next((c for c in KEYS[table] if c in TIME_COLUMNS), None)
        if e.rule == "loaded_twice":  # keep the first copy of each row
            if not days or not time:
                return None
            keys = ", ".join(KEYS[table])
            marks = ", ".join("?" * len(days))
            test = [f"{k} = ?" for k in series] + [
                f"{time} IN ({marks})",
                f"rowid NOT IN (SELECT MIN(rowid) FROM {table} WHERE {time} IN ({marks}) "
                f"GROUP BY {keys})",
            ]
            return f"({' AND '.join(test)})", [*series.values(), *days, *days]
        if e.rule == "unknown_code":  # out only of a read by or for the code's column
            if e.detail not in read.by:
                return None
        elif not e.spoils(read.columns):
            return None
        if e.by_distributor and e.rule != "unknown_code":
            # the faulty distributor (and product) goes out of the whole span
            if not _holds_a_day(days, span):
                return None
            series = {k: v for k, v in series.items() if k in ("npp_id", "sku")}
            days = []
        test = [f"{k} = ?" for k in series]
        params = list(series.values())
        if days and time:
            test.append(f"{time} IN ({', '.join('?' * len(days))})")
            params += days
        # shortcut: an entry with no series and no days (a dim table loaded twice)
        # takes out nothing;
        # upgrade when a pilot source can load a dimension table twice (drop the duplicate rows
        # on load then)
        return (f"({' AND '.join(test)})", params) if test else None

    def _drop(self, table: str, span: list, read: _Read) -> tuple[str, list] | None:
        """One SQL test, true for the rows of `table` that any excluded source takes out."""
        taken = [
            t for e in self._findings_and_excluded()[1] if e.source == table
            if (t := self._takes_out(table, e, span, read))
        ]  # fmt: skip
        if not taken:
            return None
        return "(" + " OR ".join(t for t, _ in taken) + ")", [p for _, ps in taken for p in ps]

    def exclusions(
        self,
        table: str,
        start: date | str | None = None,
        end: date | str | None = None,
        filters: dict[str, list[str]] | None = None,
        date_column: str = "date",
        span: list[tuple[date | str | None, date | str | None]] | None = None,
        sums: list[str] | None = None,
        products: list[tuple[str, str]] | None = None,
        group_by: list[str] | None = None,
    ) -> list[Excluded]:
        """The faulty sources that changed what the same call of `aggregate` read: rows it
        took out, a copy it did not count, or (for a read for one code) rows with an unknown
        code that would have belonged to it. `sums` None: every column is read."""
        filters = filters or {}
        self._check(table, list(filters) + ([date_column] if start or end else []))
        columns = None if sums is None else [*sums, *[c for p in products or [] for c in p]]
        read = _Read(columns, set(group_by or []) | set(filters))
        found = []
        for e in self._findings_and_excluded()[1]:
            if e.source != table:
                continue
            rest = filters
            if e.rule == "unknown_code":  # the unknown rows never match the code asked for
                rest = {k: v for k, v in filters.items() if k != e.detail}
            taken = self._takes_out(table, e, span or [(start, end)], read)
            if taken:
                where, params = self._where(start, end, rest, date_column)
                sql = f"SELECT 1 FROM {table} WHERE {' AND '.join([*where, taken[0]])} LIMIT 1"
                if self.con.execute(sql, params + taken[1]).fetchone():
                    found.append(e)
        return found

    def bad_days(
        self,
        table: str,
        start: date,
        end: date,
        filters: dict[str, list[str]] | None = None,
        columns: list[str] | None = None,
    ) -> dict[date, list[Excluded]]:
        """The days between `start` and `end` on which a faulty source that a read of
        `columns` for `filters` must leave out has a bad day, with those sources. A single-day
        figure (a level) is read on the latest day not listed here. Filters on a column the
        source does not name do not narrow it."""
        filters = filters or {}
        out: dict[date, list[Excluded]] = {}
        for e in self._findings_and_excluded()[1]:
            if e.source != table or not e.spoils(columns):
                continue
            if any(k in filters and v not in filters[k] for k, v in e.series.items()):
                continue
            for d in e.days:
                if isinstance(d, date) and start <= d <= end:
                    out.setdefault(d, []).append(e)
        return dict(sorted(out.items()))

    def latest(self, table: str, date_column: str = "date") -> date | str:
        """The latest value of `date_column` loaded in `table`."""
        self._check(table, [date_column])
        return self.con.execute(f"SELECT MAX({date_column}) FROM {table}").fetchone()[0]

    def latest_published(
        self, table: str, as_of: date, period_column: str = "period"
    ) -> str | None:
        """The latest period of a monthly table already published on `as_of`."""
        self._check(table, [period_column, "published_date"])
        sql = f"SELECT MAX({period_column}) FROM {table} WHERE published_date <= ?"
        return self.con.execute(sql, [as_of]).fetchone()[0]

    def tet_dates(self) -> list[date]:
        rows = self.con.execute("SELECT date FROM dim_date WHERE tet_day_index = 0 ORDER BY date")
        return [r[0] for r in rows.fetchall()]

    def check_quality(self) -> list[Finding]:
        """Look for the four data problems in every loaded table. Only detects, never raises."""
        found: list[Finding] = []
        for table in TABLES:
            cols, keys = self._columns[table], KEYS[table]
            if not set(keys) <= cols or not self.con.execute(f"SELECT 1 FROM {table}").fetchone():
                continue  # no such columns, or no rows (header-only files are all text)
            key_list = ", ".join(keys)

            series = DAILY.get(table)
            if series and "date" in cols:
                text = ", ".join(f"COALESCE(CAST({c} AS VARCHAR), '') AS {c}" for c in series)
                group = ", ".join(series)
                label = ", ".join(f"NULLIF({c}, '')" for c in series)
                found += self._report(
                    table,
                    "missing_days",
                    ["date", *series],
                    f"""
                    WITH t AS (SELECT date, {text} FROM {table} WHERE date IS NOT NULL),
                    span AS (SELECT {group}, MIN(date) AS first_day FROM t GROUP BY {group}),
                    want AS (SELECT {group}, CAST(d AS DATE) AS date FROM span,
                        generate_series(first_day, (SELECT MAX(date) FROM t), INTERVAL 1 DAY) g(d))
                    SELECT concat_ws('|', {label}) AS detail, date, {group}
                    FROM want ANTI JOIN t USING (date, {group})""",
                )

            found += self._report(
                table,
                "loaded_twice",
                keys,
                f"""
                SELECT '' AS detail, {key_list} FROM {table}
                GROUP BY {key_list} HAVING COUNT(*) > 1""",
            )

            tests = [(f"{k} IS NULL", [k]) for k in keys if k != "npp_id"]
            tests += [(f"{c} < 0", [c]) for c in NON_NEGATIVE]
            tests += [(f"{c} < 0 OR {c} > 100", [c]) for c in PERCENT]
            tests += [
                ("buying_outlets > active_outlets_28d", ["buying_outlets", "active_outlets_28d"]),
                ("list_price_vnd <= 0", ["list_price_vnd"]),
            ]
            for test, used in tests:
                if set(used) <= cols:
                    found += self._report(
                        table,
                        "impossible_value",
                        keys,
                        f"""
                        SELECT '{test}' AS detail, {key_list} FROM {table} WHERE {test}""",
                        columns=() if set(used) & set(keys) else tuple(used),
                    )

            if {"date", "region", "channel", "sku", "active_outlets_28d"} <= cols:
                # Distributors in a region and channel cannot list more active outlets than it has.
                where = ["date", "region", "channel", "sku"]
                found += self._report(
                    table,
                    "impossible_value",
                    where,
                    f"""
                    SELECT 'active_outlets_28d above region universe' AS detail,
                        date, region, channel, sku
                    FROM (SELECT DISTINCT date, region, channel, sku, npp_id, active_outlets_28d
                        FROM {table}) s JOIN dim_region_channel USING (region, channel)
                    GROUP BY date, region, channel, sku, universe_outlets
                    HAVING SUM(active_outlets_28d) > universe_outlets""",
                    columns=("active_outlets_28d",),  # sales are not touched
                )

            if {"units", "net_value_vnd", "date", "region", "channel", "npp_id", "sku"} <= cols:
                found += self._report(
                    table,
                    "unit_mismatch",
                    ["date", "region", "channel", "npp_id", "sku"],
                    f"""
                    SELECT 'net_value_vnd / units' AS detail, date, region, channel, npp_id, sku
                    FROM (SELECT *, MEDIAN(price) OVER (PARTITION BY npp_id, sku) AS usual
                        FROM (SELECT *, CASE WHEN units > 0 AND net_value_vnd > 0
                            THEN net_value_vnd / units END AS price FROM {table}))
                    WHERE price > {UNIT_PRICE_JUMP} * usual OR price < usual / {UNIT_PRICE_JUMP}
                    """,
                    columns=("units",),  # the value is right; the units are cartons
                )

            for col, (dim, dim_col) in CODES.items():
                if col in cols and not table.startswith("dim_"):
                    found += self._report(
                        table,
                        "unknown_code",
                        keys,
                        f"""
                        SELECT '{col}' AS detail, {key_list} FROM {table} WHERE {col} IS NOT NULL
                        AND {col} NOT IN (SELECT {dim_col} FROM {dim} WHERE {dim_col} IS NOT NULL)
                        """,
                    )
        return found

    def _report(
        self, source: str, rule: str, keys: list[str], sql: str, columns: tuple[str, ...] = ()
    ) -> list[Finding]:
        """Run `sql` (columns: detail, then `keys`) and turn it into one finding per detail."""
        order = ", ".join(keys)
        wrapped = f"""SELECT * FROM (SELECT *, COUNT(*) OVER (PARTITION BY detail) AS n,
            ROW_NUMBER() OVER (PARTITION BY detail ORDER BY {order}) AS k FROM ({sql}))
            WHERE k <= 5 ORDER BY detail, k"""
        found: dict[str, Finding] = {}
        for detail, *rest in self.con.execute(wrapped).fetchall():
            *key, n, _ = rest
            found.setdefault(detail, Finding(source, rule, detail, n, [], columns=columns))
            found[detail].examples.append(tuple(key))
        scope = [c for c in keys if c in TIME_COLUMNS + SERIES_COLUMNS + EXTRA_SERIES.get(rule, ())]
        if scope and found:
            cols = ", ".join(scope)
            for detail, *vals in self.con.execute(
                f"SELECT DISTINCT detail, {cols} FROM ({sql}) ORDER BY detail, {cols}"
            ).fetchall():
                found[detail].scopes.append(dict(zip(scope, vals, strict=True)))
        return list(found.values())

    def _findings_and_excluded(self) -> tuple[list[Finding], list[Excluded]]:
        """Detect once per store: the data is loaded once and does not change. Findings and
        exclusions are kept, never sentences: those are written in the language asked."""
        if self._gate is None:
            findings = self.check_quality()
            excluded: list[Excluded] = []
            for f in findings:
                # shortcut: the narrowest reading of every rule: only the bad days of the series
                # (region, channel, distributor) named by the finding are excluded, never more.
                # Widen a rule when pilot data shows a fault spreading past the flagged days
                # or series.
                keep = SERIES_COLUMNS + EXTRA_SERIES.get(f.rule, ())
                by_series: dict[tuple, list] = {}
                for scope in f.scopes or [{}]:
                    series = tuple((c, v) for c, v in scope.items() if c in keep and v)
                    days = by_series.setdefault(series, [])
                    days += [v for c, v in scope.items() if c in TIME_COLUMNS and v is not None]
                for series, days in by_series.items():
                    excluded.append(
                        Excluded(f.source, f.rule, f.detail, dict(series), days, f.columns)
                    )
            self._gate = (findings, excluded)
        return self._gate

    def quality_gate(self) -> QualityReport:
        """Report what `check_quality` found as the faulty sources, one sentence each in the
        current language (wording.use). Only reports; `aggregate` does the reading around."""
        findings, excluded = self._findings_and_excluded()
        lines = [notes.sentence(e) for e in excluded]
        # policy: exclude the faulty source, keep the clean ones (scripts/dac-ta-ban-tin-sang.md); to stop the whole run instead, change ok/excluded handling here  # noqa: E501
        return QualityReport(findings, excluded, lines, ok=not findings)
