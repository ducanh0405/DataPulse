"""Load the data files into DuckDB and read them. The only module that runs SQL (ADR 0004).

First version, written for the Ask half. It loads and reads; it does not yet run the
quality checks (missing days, days loaded twice, impossible values), which belong here
too and stop a bad load before anything else sees it.

Table and column names are checked against the loaded tables before they go into SQL;
filter values are always passed as parameters.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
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
    "promotions",
    "price_changes",
)

# Columns read as text even when they look like numbers or dates.
TEXT_COLUMNS = {
    "share_monthly": {"period": "VARCHAR"},
    "penetration_monthly": {"period": "VARCHAR"},
}


class Store:
    def __init__(self, raw_dir: Path = RAW, db_path: str = ":memory:") -> None:
        self.con = duckdb.connect(db_path)
        self._columns: dict[str, set[str]] = {}
        for table in TABLES:
            path = raw_dir / f"{table}.csv"
            if not path.exists():
                raise FileNotFoundError(f"{path} missing; run: uv run python scripts/make_data.py")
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
