"""The issue file (docs/adr/0009-issue-file-format.md): one JSON file per run day, in the shape
of GET /brief (docs/api-docs/api-contract.md), made from a Brief. Output only: nothing here reads
the file back, and the status "open since week X" is computed on each run, not kept in it.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.share.settings import ROOT
from app.share.tools import metric_list
from app.share.wording import label, use
from app.watch.baseline import NAMES
from app.watch.brief import Brief, Incident

ISSUE_DIR = ROOT / "data" / "processed" / "issues"  # git-ignored with the rest of data/*/*
# The key of each incident metric in metrics.yaml.
METRIC_KEYS = {"value": "sales", "price": "net_price"}

# shortcut: no value per baseline and no evidence CSV (Incident lacks them), so the file has only
#   the names of the baselines that agreed; upgrade when Incident carries them
# shortcut: a price incident has no action here (its sentence is only inside text); upgrade when
#   Incident carries the action
# shortcut: only the count of weak signals, not their W- codes (Brief holds the count); upgrade
#   when Brief carries the codes
# shortcut: not built: state, checked, data_error, speech, an API route and schemas; upgrade
#   with the API step


def _alert(i: Incident) -> dict:
    c, key = i.cause, METRIC_KEYS[i.metric]
    return {
        "id": i.log_id,
        "metric": {"key": key, "label": label(metric_list()["metrics"][key])},
        "scope": {"region": i.region, "channel": i.channel, "skus": list(i.skus)},
        "deviation_pct": i.change_pct * 100,
        "baselines": {"agree": len(i.agreed), "total": len(NAMES), "agreed": list(i.agreed)},
        "cause": c and {
            "main": c.main, "clear": c.clear, "outlets_share": c.outlets_share,
            "per_outlet_share": c.per_outlet_share, "price_share": c.price_share,
        },
        "action": {"text": c.action, "recipient": c.recipient} if c and c.clear else None,
        "start_week": i.start_week.isoformat(),
        "week_start": i.week_start.isoformat(),
        "gap_vnd": i.gap_vnd,
        "actual": i.actual,
        "baseline": i.baseline,
        "text": i.text,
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
