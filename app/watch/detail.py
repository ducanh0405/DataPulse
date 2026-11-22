"""The alert detail (docs/api-docs/api-contract.md, "AlertDetail"): one incident of a Brief as the
JSON of GET /alerts/{id}, and its source rows as the CSV of GET /alerts/{id}/evidence.csv.
Everything of the issue file is reused (issues._alert); this adds run_at and the evidence, and
writes the region by its name in `lang`. Numbers come from the Brief and the Store, never a model.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.share import settings
from app.share.tools import metric_list
from app.share.wording import label, use
from app.watch import issues
from app.watch.brief import MAX_OPEN_WEEKS, YEARS_BACK, Brief, Incident

COLUMNS = ["date", "region", "channel", "sku", "buying_outlets", "units", "net_value_vnd"]
# shortcut: the Brief carries no run time and demo.toml has no brief hour or time zone; the run
# date at midnight in Vietnam is used. Upgrade when `[watch] brief_hour` / `timezone` are set (read
# below) or the Brief records when it finished.
DEFAULT_TIMEZONE = "Asia/Ho_Chi_Minh"


def _run_at(brief: Brief) -> str:
    cfg = settings.config().get("watch", {})
    zone = ZoneInfo(cfg.get("timezone", DEFAULT_TIMEZONE))
    return datetime.combine(brief.run_date, time(cfg.get("brief_hour", 0)), zone).isoformat()


def _evidence(i: Incident, store) -> list[list]:
    """The daily rows of the alert's scope in its week, summed over distributors, by SKU then day.
    Read with the span of the brief's own read, so the same distributors are left out."""
    week_end = i.week_start + timedelta(days=6)
    sigma_weeks = settings.config()["watch"]["sigma_weeks"]
    first = i.week_start - timedelta(weeks=sigma_weeks + MAX_OPEN_WEEKS + YEARS_BACK + 4)
    rows = store.aggregate(
        "sales_daily", ["buying_outlets", "units", "net_value_vnd"], i.week_start, week_end,
        {"region": [i.region], "channel": [i.channel], "sku": list(i.skus)},
        group_by=["sku", "date", "region", "channel"], span=[(first, week_end)],
    )  # fmt: skip
    return [[r["date"].isoformat(), *(r[c] for c in COLUMNS[1:])] for r in rows]


def alert_detail(brief: Brief, log_id: str, store, lang: str) -> dict | None:
    """The AlertDetail of the incident whose log id is `log_id`; None when the brief has none.
    Labels are in `lang`; the cause and action sentences stay in the language of the brief."""
    i = next((x for x in brief.incidents if x.log_id == log_id), None)
    if i is None:
        return None
    with use(lang):
        out = issues._alert(i)
        region = label(metric_list()["dimensions"]["region"]["members"][i.region])
    out["scope"]["region"] = region
    trend = out["charts"]["trend"]
    trend["title"] = trend["title"].replace(f", {i.region},", f", {region},", 1)
    out["run_at"] = _run_at(brief)
    out["evidence"] = {
        "columns": COLUMNS,
        "rows": _evidence(i, store),
        "csv_url": f"/api/v1/alerts/{log_id}/evidence.csv",
    }
    return out


def evidence_csv(detail: dict) -> str:
    """The evidence of an AlertDetail as CSV text: a header row, then one line per row."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(detail["evidence"]["columns"])
    writer.writerows(detail["evidence"]["rows"])
    return out.getvalue()
