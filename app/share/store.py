"""Load the data files into DuckDB and read them. The only module that runs SQL (ADR 0004).

It loads and reads. `check_quality` detects missing days, days loaded twice, impossible
values and unknown codes; `quality_gate` reports them as the faulty sources to leave out, one
plain sentence each. Neither raises, drops rows or stops the run: the caller decides what to
do with `excluded`.

Table and column names are checked against the loaded tables before they go into SQL;
filter values are always passed as parameters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import duckdb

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


@dataclass(frozen=True)
class Finding:
    """One data problem. `rows` counts what is affected; `examples` holds up to five keys."""

    source: str  # table name
    rule: str  # missing_days | loaded_twice | impossible_value | unknown_code
    detail: str  # which distributor, test or column
    rows: int
    examples: list[tuple]
    scopes: list[dict] = field(default_factory=list)  # every bad day and series, not just 5


@dataclass(frozen=True)
class Excluded:
    """One faulty source: `series` on `days`; `series` is empty when the whole table is bad."""

    source: str  # table name
    rule: str
    detail: str  # the finding's detail: which test or column
    series: dict[str, str]  # e.g. {"region": "HCMC", "channel": "TT", "npp_id": "NPP-HCMC-01"}
    days: list  # dates (or periods), oldest first


@dataclass(frozen=True)
class QualityReport:
    findings: list[Finding]
    excluded: list[Excluded]
    lines: list[str]  # one plain sentence per excluded source, in the same order
    ok: bool  # True when nothing was found


def _when(days: list) -> str:
    text = [d.strftime("%d/%m/%Y") if isinstance(d, date) else str(d) for d in days]
    return ", ".join(text) if len(text) <= 5 else f"{len(text)} days ({text[0]} to {text[-1]})"


def _line(source: str, rule: str, detail: str, series: dict[str, str], days: list) -> str:
    who = ", ".join(series.values()) or "whole table"
    if npp := series.get("npp_id"):
        who = f"{npp} ({', '.join(v for k, v in series.items() if k != 'npp_id')})"
    when = f" on {_when(days)}" if days else ""
    if rule == "missing_days":
        kind = "Distributor data" if npp else "Data"
        return f"{kind} is missing: {who} sent no rows to {source} for {_when(days)}; left out."
    what = {
        "loaded_twice": "was loaded twice",
        "impossible_value": f"has impossible values ({detail})",
        "unknown_code": f"has an unknown {detail} code",
    }[rule]
    return f"{source} for {who}{when} {what}; left out."


class Store:
    def __init__(self, raw_dir: Path = RAW, db_path: str = ":memory:") -> None:
        self.con = duckdb.connect(db_path)
        self._columns: dict[str, set[str]] = {}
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
    ) -> list[dict]:
        """Sum `sums` over rows between `start` and `end` (inclusive) that match `filters`.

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
            if not set(keys) <= cols:
                continue
            key_list = ", ".join(keys)

            series = DAILY.get(table)
            if series and "date" in cols:
                text = ", ".join(f"COALESCE(CAST({c} AS VARCHAR), '') AS {c}" for c in series)
                group = ", ".join(series)
                label = ", ".join(f"NULLIF({c}, '')" for c in series)
                found += self._report(table, "missing_days", ["date", *series], f"""
                    WITH t AS (SELECT date, {text} FROM {table} WHERE date IS NOT NULL),
                    span AS (SELECT {group}, MIN(date) AS first_day FROM t GROUP BY {group}),
                    want AS (SELECT {group}, CAST(d AS DATE) AS date FROM span,
                        generate_series(first_day, (SELECT MAX(date) FROM t), INTERVAL 1 DAY) g(d))
                    SELECT concat_ws('|', {label}) AS detail, date, {group}
                    FROM want ANTI JOIN t USING (date, {group})""")

            found += self._report(table, "loaded_twice", keys, f"""
                SELECT '' AS detail, {key_list} FROM {table}
                GROUP BY {key_list} HAVING COUNT(*) > 1""")

            tests = [(f"{k} IS NULL", [k]) for k in keys if k != "npp_id"]
            tests += [(f"{c} < 0", [c]) for c in NON_NEGATIVE]
            tests += [(f"{c} < 0 OR {c} > 100", [c]) for c in PERCENT]
            tests += [
                ("buying_outlets > active_outlets_28d", ["buying_outlets", "active_outlets_28d"]),
                ("list_price_vnd <= 0", ["list_price_vnd"]),
            ]
            for test, used in tests:
                if set(used) <= cols:
                    found += self._report(table, "impossible_value", keys, f"""
                        SELECT '{test}' AS detail, {key_list} FROM {table} WHERE {test}""")

            if {"date", "region", "channel", "sku", "active_outlets_28d"} <= cols:
                # Distributors in a region and channel cannot list more active outlets than it has.
                where = ["date", "region", "channel", "sku"]
                found += self._report(table, "impossible_value", where, f"""
                    SELECT 'active_outlets_28d above region universe' AS detail,
                        date, region, channel, sku
                    FROM (SELECT DISTINCT date, region, channel, sku, npp_id, active_outlets_28d
                        FROM {table}) s JOIN dim_region_channel USING (region, channel)
                    GROUP BY date, region, channel, sku, universe_outlets
                    HAVING SUM(active_outlets_28d) > universe_outlets""")

            for col, (dim, dim_col) in CODES.items():
                if col in cols and not table.startswith("dim_"):
                    found += self._report(table, "unknown_code", keys, f"""
                        SELECT '{col}' AS detail, {key_list} FROM {table} WHERE {col} IS NOT NULL
                        AND {col} NOT IN (SELECT {dim_col} FROM {dim} WHERE {dim_col} IS NOT NULL)
                        """)
        return found

    def _report(self, source: str, rule: str, keys: list[str], sql: str) -> list[Finding]:
        """Run `sql` (columns: detail, then `keys`) and turn it into one finding per detail."""
        order = ", ".join(keys)
        wrapped = f"""SELECT * FROM (SELECT *, COUNT(*) OVER (PARTITION BY detail) AS n,
            ROW_NUMBER() OVER (PARTITION BY detail ORDER BY {order}) AS k FROM ({sql}))
            WHERE k <= 5 ORDER BY detail, k"""
        found: dict[str, Finding] = {}
        for detail, *rest in self.con.execute(wrapped).fetchall():
            *key, n, _ = rest
            found.setdefault(detail, Finding(source, rule, detail, n, [])).examples.append(
                tuple(key)
            )
        scope = [c for c in keys if c in TIME_COLUMNS + SERIES_COLUMNS]
        if scope and found:
            cols = ", ".join(scope)
            for detail, *vals in self.con.execute(
                f"SELECT DISTINCT detail, {cols} FROM ({sql}) ORDER BY detail, {cols}"
            ).fetchall():
                found[detail].scopes.append(dict(zip(scope, vals, strict=True)))
        return list(found.values())

    def quality_gate(self) -> QualityReport:
        """Report what `check_quality` found as the sources to leave out. Only reports."""
        findings = self.check_quality()
        excluded: list[Excluded] = []
        for f in findings:
            # shortcut: the narrowest reading of every rule: only the bad days of the series
            # (region, channel, distributor) named by the finding are excluded, never more.
            by_series: dict[tuple, list] = {}
            for scope in f.scopes or [{}]:
                series = tuple((c, v) for c, v in scope.items() if c in SERIES_COLUMNS and v)
                days = by_series.setdefault(series, [])
                days += [v for c, v in scope.items() if c in TIME_COLUMNS and v is not None]
            for series, days in by_series.items():
                excluded.append(Excluded(f.source, f.rule, f.detail, dict(series), days))
        lines = [_line(e.source, e.rule, e.detail, e.series, e.days) for e in excluded]
        # policy: exclude the faulty source, keep the clean ones (scripts/dac-ta-ban-tin-sang.md); to stop the whole run instead, change ok/excluded handling here  # noqa: E501
        return QualityReport(findings, excluded, lines, ok=not findings)
