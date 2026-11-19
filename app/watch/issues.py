"""The issue file (docs/adr/0009-issue-file-format.md): one JSON file per run day, in the shape
of GET /brief (docs/api-docs/api-contract.md), made from a Brief. Output only: nothing here reads
the file back, and the status "open since week X" is computed on each run, not kept in it.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.share import charts
from app.share.settings import ROOT
from app.share.tools import metric_list
from app.share.wording import label, say, use
from app.watch.baseline import NAMES
from app.watch.brief import Brief, Incident

ISSUE_DIR = ROOT / "data" / "processed" / "issues"  # git-ignored with the rest of data/*/*
# The key of each incident metric in metrics.yaml.
METRIC_KEYS = {"value": "sales", "price": "net_price"}

# shortcut: no evidence CSV (Incident lacks the rows); upgrade when Incident carries them
# shortcut: a price incident has no action here (its sentence is only inside text); upgrade when
#   Incident carries the action
# shortcut: not built: state, checked, data_error, speech, an API route and schemas; upgrade
#   with the API step


def _baseline_label(key: str) -> str:
    if key == "seasonal":  # not a period of metrics.yaml
        return say("Mùa vụ", "Seasonal")
    return label(metric_list()["periods"]["compare"][key])


def _baseline_items(i: Incident) -> list[dict]:
    return [
        {
            "key": b.key, "label": _baseline_label(b.key), "expected": b.expected,
            "actual": i.actual,
            "deviation_pct": (i.actual / b.expected - 1) * 100 if b.expected else None,
            "agrees": b.agrees,
        }
        for b in i.baseline_items
    ]  # fmt: skip


def _trend(i: Incident, metric_label: str) -> dict:
    """The incident's weeks as a line chart; the weeks are ISO weeks, "2026-W46"."""
    where = say(f"kênh {i.channel}", f"{i.channel} channel")
    points = [(f"{w.isocalendar().year}-W{w.isocalendar().week:02d}", a, b) for w, a, b in i.trend]
    return charts.line(
        f"{metric_label}, {i.region}, {where}, {', '.join(i.skus)}", "VND", points,
        say("Thực tế", "Actual"), say("Mức nền", "Baseline"),
    )  # fmt: skip


def _breakdown(i: Incident) -> dict | None:
    """Where the change comes from: the level of the 4 clean weeks, the largest member, the rest."""
    b = i.breakdown
    if b is None:
        return None
    others = (
        say("NPP khác", "Other distributors") if b.by == "npp" else say("SKU khác", "Other SKUs")
    )
    steps = [(b.top, b.top_change)] + ([(others, b.others)] if b.others is not None else [])
    title = (
        say("Vì sao doanh số giảm", "Where the drop comes from")
        if i.direction < 0
        else say("Vì sao doanh số tăng", "Where the rise comes from")
    )
    return charts.waterfall(
        title, "VND", say("Mức nền 4 tuần", "4-week level"), b.start, steps,
        say("Thực tế", "Actual"), say("Tổng", "Total"), say("Thay đổi", "Change"),
    )  # fmt: skip


def _alert(i: Incident) -> dict:
    c, key = i.cause, METRIC_KEYS[i.metric]
    metric_label = label(metric_list()["metrics"][key])
    return {
        "id": i.log_id,
        "metric": {"key": key, "label": metric_label},
        "scope": {
            "region": i.region, "channel": i.channel, "skus": list(i.skus),
            "sku": i.skus[0] if len(i.skus) == 1 else None,
        },
        "deviation_pct": i.change_pct * 100,
        "baselines": {"agree": len(i.agreed), "total": len(NAMES), "agreed": list(i.agreed)},
        "cause": i.cause_text,
        "cause_split": c and {
            "main": c.main, "clear": c.clear, "outlets_share": c.outlets_share,
            "per_outlet_share": c.per_outlet_share, "price_share": c.price_share,
        },
        "action": (  # the words of the sentence; a hand-built Incident without them gets c.action
            {"text": i.action_text or c.action, "recipient": c.recipient} if c and c.clear else None
        ),
        "start_week": i.start_week.isoformat(),
        "week_start": i.week_start.isoformat(),
        "gap_vnd": i.gap_vnd,
        "actual": i.actual,
        "baseline": i.baseline,
        "text": i.text,
        "baseline_items": _baseline_items(i),
        "charts": {"trend": _trend(i, metric_label), "breakdown": _breakdown(i)},
    }  # fmt: skip


def issue_file(brief: Brief) -> dict:
    """The brief as a JSON-ready dict: dates as YYYY-MM-DD strings, tuples as lists."""
    with use(brief.lang):  # the metric label is in the language of the brief
        alerts = [_alert(i) for i in brief.incidents]
    return {
        "run_date": brief.run_date.isoformat(),
        "lang": brief.lang,
        "week_start": brief.week_start.isoformat(),
        "week_end": brief.week_end.isoformat(),
        "alerts": alerts,
        "data_notes": list(brief.data_lines),
        "weak_signals": brief.weak_signals,
        "weak_signal_ids": list(brief.weak_signal_ids),
        "sources": [{**s, "through": s["through"].isoformat()} for s in brief.sources],
        "recorded": list(brief.expected),
        "log_id": brief.log_id,
    }


def write_issue_file(brief: Brief, out_dir: Path = ISSUE_DIR) -> Path:
    """Write `<run_date>.json` in `out_dir` (made if missing) and return its path."""
    path = out_dir / f"{brief.run_date.isoformat()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(issue_file(brief), ensure_ascii=False, indent=2), encoding="utf-8")
    return path
