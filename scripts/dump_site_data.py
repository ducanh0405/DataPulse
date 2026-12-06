"""Write site/src/data.json: every figure the explainer site shows, taken from our own code.

The site (site/) makes no call to the API. Each number on it comes from this file, which is
built here from the same functions the product runs:

- Watch: `build_brief` for the demo run date (config/demo.toml [watch] run_date), in
  Vietnamese and English, and the answer-key rows its incidents match.
- Ask: `Assistant.ask` on recorded forms: what the demo model filled for each question
  (see ASK). Passing the form skips the model, so this script needs no key and gives the
  same answer every time.
- The ontology: counts and examples read from app/metrics.yaml.
- Proof: the honest Ask score from tests/eval/results/, and the number of tests.
- Cost: the tokens of one Ask question, measured on 21/11/2026 (see TOKENS).

    uv run python scripts/dump_site_data.py

ALL DATA IS SYNTHETIC.
"""

from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from app.ask.assistant import Assistant, Form  # noqa: E402
from app.share import settings  # noqa: E402
from app.share.store import Store  # noqa: E402
from app.share.tools import metric_list  # noqa: E402
from app.watch.brief import build_brief  # noqa: E402

OUT = ROOT / "site" / "src" / "data.json"

# One Ask question, measured with the demo model on 21/11/2026 (usage_metadata of
# generate_content, two questions, one Vietnamese, one English): the instructions and the
# form's schema are most of it, so the count barely moves with the question.
TOKENS = {"input": 3722, "output": 222, "measured": "2026-11-21", "model": "gemini-3.1-flash-lite"}

# The questions shown on the site, each asked in Vietnamese and in English, with the form the
# model filled for it, read from the audit log of `Assistant.ask` with the demo model on
# 21/11/2026 (the first question also in the voice trial of 19/11). The answer is in the
# language of the question, as in the product. A follow-up's form holds only what changes; the
# assistant fills in the rest from the turn before.
MILO = {"brand": "Milo"}
ASK = [
    {
        "id": "sales_yoy",
        "vi": "Doanh số Milo miền Tây tuần rồi so với cùng kỳ thế nào?",
        "en": "What were Milo sales in the Mekong Delta last week compared with last year?",
        "voice": True,
        "form": {
            "vi": Form(
                metric="sales",
                period="last_week",
                compare="yoy",
                filters={"region": "Mekong", **MILO},
            ),
        },
    },
    {
        "id": "follow_up",
        "vi": "Còn Hà Nội thì sao?",
        "en": "And in Hanoi?",
        "follow": "sales_yoy",
        "form": {
            "vi": Form(compare="yoy", filters={"region": "Hanoi"}, follow_up=True),
            "en": Form(compare="yoy", filters={"region": "Hanoi", **MILO}, follow_up=True),
        },
    },
    {
        "id": "by_region",
        "vi": "Doanh số theo vùng tuần rồi?",
        "en": "Sales by region last week?",
        "form": {"vi": Form(metric="sales", period="last_week", by="region")},
    },
    {
        "id": "distribution",
        "vi": "Tỷ lệ điểm bán có hàng Milo lon 240 ở Hà Nội kênh ngoài gia đình tuần rồi "
        "bao nhiêu?",
        "en": "What is the numeric distribution of Milo can 240 in Hanoi, out of home, last week?",
        "voice": True,
        "form": {
            "vi": Form(
                metric="numeric_distribution",
                period="last_week",
                filters={"region": "Hanoi", "channel": "OOH", "sku": "RTD-CAN240", **MILO},
            ),
        },
    },
    {
        "id": "forecast",
        "vi": "Tháng sau mình bán được bao nhiêu?",
        "en": "How much will we sell next month?",
        "form": {
            "vi": Form(kind="refuse", period="2026-11", refusal="forecast"),
            "en": Form(kind="refuse", metric="sales", refusal="forecast"),
        },
    },
    {
        # The documents are Vietnamese and searched by their words: Vietnamese only.
        "id": "document",
        "vi": "Khuyến mãi tháng 11 năm 2026 có gì?",
        "form": {"vi": Form(kind="document", period="2026-11")},
    },
]


def plain(value):
    """JSON-ready: dates as ISO text, tuples as lists, dataclasses as dicts."""
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if hasattr(value, "__dataclass_fields__"):
        return {k: plain(getattr(value, k)) for k in value.__dataclass_fields__}
    return value


def answer_key() -> dict[str, dict]:
    with (ROOT / "data" / "answer_key" / "incidents.csv").open(encoding="utf-8") as f:
        return {r["incident_id"]: r for r in csv.DictReader(f)}


def key_for(incident, key: dict) -> str | None:
    """The answer-key row an incident of the brief is: same region, channel, an SKU in
    common, and open in its week."""
    for kid, r in key.items():
        if r["regions"] != incident.region or r["channels"] != incident.channel:
            continue
        if not set(incident.skus) & set(r["skus"].split("|")):
            continue
        week_end = (incident.week_start + timedelta(days=6)).isoformat()
        if r["start_date"] <= week_end and r["end_date"] >= incident.start_week.isoformat():
            return kid
    return None


def watch() -> dict:
    cfg = settings.config()["watch"]
    store = Store()
    key = answer_key()
    out: dict = {"run_date": cfg["run_date"].isoformat()}
    for lang in ("vi", "en"):
        b = build_brief(store, cfg["run_date"], cfg, Path(tempfile.mkdtemp()), lang=lang)
        out[lang] = {
            "text": b.text,
            "data_lines": list(b.data_lines),
            "expected": list(b.expected),
            "incidents": [i.text for i in b.incidents],
            "actions": [i.action_text for i in b.incidents],
        }
        out["week"] = [b.week_start.isoformat(), b.week_end.isoformat()]
        out["weak_signals"] = b.weak_signals
        out["sources"] = plain(b.sources)
        if lang == "en":
            out["incidents"] = [
                {
                    "region": i.region,
                    "channel": i.channel,
                    "skus": list(i.skus),
                    "direction": i.direction,
                    "change_pct": i.change_pct,
                    "actual": i.actual,
                    "baseline": i.baseline,
                    "gap_vnd": i.gap_vnd,
                    "agreed": list(i.agreed),
                    "start_week": i.start_week.isoformat(),
                    "baselines": plain(i.baseline_items),
                    "trend": plain(i.trend),
                    "cause": plain(i.cause),
                    "breakdown": plain(i.breakdown),
                    "key": key_for(i, key),
                }
                for i in b.incidents
            ]
    out["key"] = {
        k: {f: key[k][f] for f in ("title", "type", "true_driver", "explanation", "npp_id")}
        for k in ("I16", "I17", "I18", "Q1")
    }
    return out


def logged_lookups(log_dir: Path) -> dict[str, list]:
    """The lookups behind each answer, from the audit log the assistant wrote, by question."""
    out = {}
    for f in log_dir.glob("*.jsonl"):
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            out[r["content"]] = [
                {"params": q["params"], "total": q["result"]["total"], "queries": q["queries"]}
                for q in r["result"].get("lookups", [])
            ]
    return out


def ask() -> list[dict]:
    log_dir = Path(tempfile.mkdtemp())
    assistant = Assistant(log_dir=log_dir)
    out = []
    for ex in ASK:
        item = {"id": ex["id"], "voice": ex.get("voice", False)}
        for lang in ("vi", "en"):
            if lang not in ex:
                continue
            cid = f"C-site-{ex.get('follow', ex['id'])}-{lang}"
            form = ex["form"].get(lang, ex["form"]["vi"])  # the same form in both, if one
            answer = assistant.ask(ex[lang], cid, form)
            speech = answer.get("speech") or {}
            answer["speech"] = speech.get("text")  # the site plays no audio: it has no API
            item[lang] = {
                "question": ex[lang],
                "form": {k: v for k, v in plain(form).items() if v not in (None, {}, False)},
                "answer": {
                    k: plain(answer.get(k))
                    for k in ("status", "text", "chart", "table", "sources", "refusal", "speech")
                },
            }
        out.append(item)
    lookups = logged_lookups(log_dir)
    for item in out:
        for lang in ("vi", "en"):
            if lang in item:
                item[lang]["lookups"] = lookups.get(item[lang]["question"], [])
    refusals = yaml.safe_load((ROOT / "config" / "refusals.yaml").read_text(encoding="utf-8"))
    forecast = refusals["kinds"]["forecast"]
    next(i for i in out if i["id"] == "forecast")["parts"] = {
        k: forecast[k] for k in ("why", "offer", "look_in")
    }
    return out


def ontology() -> dict:
    spec = metric_list()
    dims = spec["dimensions"]
    synonyms = sum(len(m.get("synonyms", [])) for m in spec["metrics"].values())
    for d in dims.values():
        for m in [*d["members"].values(), *d.get("groups", {}).values()]:
            synonyms += len(m.get("synonyms", []))
    return {
        "metrics": len(spec["metrics"]),
        "dimensions": len(dims),
        "members": sum(len(d["members"]) for d in dims.values()),
        "synonyms": synonyms,
        "metric_list": [
            {
                "key": k,
                "label": m["label"],
                "cadence": m["cadence"],
                "unit": m.get("unit"),
                "synonyms": m.get("synonyms", [])[:5],
            }
            for k, m in spec["metrics"].items()
        ],
        "regions": {
            k: {"label": m["label"], "synonyms": m["synonyms"][:5]}
            for k, m in dims["region"]["members"].items()
        },
        "region_groups": {
            k: {"label": g["label"], "members": g["members"], "synonyms": g["synonyms"][:5]}
            for k, g in dims["region"]["groups"].items()
        },
        "channels": {
            k: {"label": m["label"], "synonyms": m["synonyms"][:5]}
            for k, m in dims["channel"]["members"].items()
        },
        "skus": {
            k: {"label": m["label"], "segment": m["segment"], "synonyms": m["synonyms"][:5]}
            for k, m in dims["sku"]["members"].items()
        },
        "segments": {
            k: {"label": m["label"], "synonyms": m["synonyms"][:5]}
            for k, m in dims["segment"]["members"].items()
        },
        "brands": {
            k: {"label": m["label"], "synonyms": m["synonyms"][:5]}
            for k, m in dims["brand"]["members"].items()
        },
        "periods": {
            k: {"synonyms": w["synonyms"][:5]} for k, w in spec["periods"]["words"].items()
        },
        "sales_synonyms": spec["metrics"]["sales"]["synonyms"],
        "ambiguous": dims["sku"].get("ambiguous", {}),
    }


def score(name: str) -> dict:
    files = sorted((ROOT / "tests" / "eval" / "results").glob(f"{name}-*.md"))
    text = files[-1].read_text(encoding="utf-8")
    right, total = map(int, re.search(r"Right: \*\*(\d+) of (\d+)\*\*", text).groups())
    return {"right": right, "total": total, "file": files[-1].name}


def tests() -> int:
    """The number of tests that pass (the full suite runs: about two minutes)."""
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    return int(re.search(r"(\d+) passed", run.stdout).group(1))


def main() -> None:
    data = {
        "note": "Dữ liệu mô phỏng, không phải dữ liệu Nestlé / Synthetic data, not Nestlé data",
        "built": date.today().isoformat(),
        "watch": watch(),
        "ask": ask(),
        "ontology": ontology(),
        "proof": {"holdout": score("holdout"), "tests": tests()},
        "tokens": TOKENS,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
