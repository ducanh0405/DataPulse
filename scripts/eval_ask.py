"""Score Ask against the test questions (Ask plan step 5).

Sends every question in tests/eval/ask_questions.yaml through the real model and the
harness, and compares what Ask understood with the question's `expected` part. A follow-up
is sent in the same conversation as the question it follows. Writes a report to
tests/eval/results/ and prints the score.

    uv run python scripts/eval_ask.py              # all questions
    uv run python scripts/eval_ask.py q01 q02      # some of them
    uv run python scripts/eval_ask.py --file tests/eval/holdout_questions.yaml

ALL DATA IS SYNTHETIC. Uses the model in config/demo.toml and the key in .env.
"""

from __future__ import annotations

import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import audit, settings  # noqa: E402
from app.answer import audit as lookup_audit  # noqa: E402
from app.assistant import Assistant, Form, tidy  # noqa: E402
from app.periods import month, quarter  # noqa: E402
from app.tools import metric_list, query_metric  # noqa: E402

QUESTIONS = ROOT / "tests" / "eval" / "ask_questions.yaml"
RESULTS = ROOT / "tests" / "eval" / "results"
PAUSE_SECONDS = 4.5  # stays under the free tier's requests per minute


def main(args: list[str]) -> int:
    path = QUESTIONS
    if "--file" in args:
        i = args.index("--file")
        path = ROOT / args[i + 1]
        args = args[:i] + args[i + 2 :]
    only = args
    items = yaml.safe_load(path.read_text(encoding="utf-8"))
    if only:
        wanted = set(only) | {q["follows"] for q in items if q["id"] in only and q["follows"]}
        items = [q for q in items if q["id"] in wanted]
    log_dir = Path(tempfile.mkdtemp(prefix="eval_ask_"))
    bot = Assistant(log_dir=log_dir)
    conversation: dict[str, str] = {}  # question id -> conversation id
    rows = []
    for q in items:
        cid = conversation.get(q["follows"]) if q["follows"] else None
        answer = bot.ask(q["text"], cid)
        conversation[q["id"]] = answer["conversation_id"]
        record = audit.read(log_dir)[-1]
        if "expected" not in q:
            raise SystemExit(f"{q['id']} has no expected part: write it before scoring")
        misses = score(q["expected"], answer, record, bot.store)
        rows.append((q, answer, record, misses))
        mark = "ok  " if not misses else "MISS"
        print(f"{mark} {q['id']}  {q['text'][:60]}")
        time.sleep(PAUSE_SECONDS)
    path = report(rows, path)
    passed = sum(1 for r in rows if not r[3])
    print(f"\n{passed}/{len(rows)} right. Report: {path.relative_to(ROOT)}")
    return 0


# -- scoring ----------------------------------------------------------------------------


def score(e: dict, answer: dict, record: dict, store) -> list[str]:
    """What differs from `expected`, as "field: expected X, got Y" lines."""
    form = record["params"]["form"]
    lookups = record["result"]["lookups"]
    misses: list[str] = []

    def check(name, want, got):
        if want != got:
            misses.append(f"{name}: expected {want!r}, got {got!r}")

    error = record["result"]["error"]
    if error and "LLMUnavailable" not in error and e["kind"] != "refuse":
        misses.append(f"error: {error}")

    if "unsupported" in e:  # the right answer is one Ask cannot give yet: always a miss
        return [f"not supported yet: {e['unsupported']}"]
    if e["kind"] == "refuse":
        check("refusal", e["refusal"], (answer.get("refusal") or {}).get("kind"))
        return misses
    if e["kind"] == "document":
        check("kind", "document", form["kind"])
        return misses
    if e["kind"] == "ask_back":
        check("metric", e["metric"], form["metric"])
        check("ask back for", e["ask_for"], (answer.get("clarify") or {}).get("ask_for"))
        return misses

    # answer or why. Period, comparison and breakdown are scored as the user sees them
    # (the lookup that ran against the lookup the expected call gives), so "tháng trước"
    # and "2026-10" count as the same month.
    check("kind", e["kind"], form["kind"])
    check("metric", e["metric"], form["metric"])
    want = _expected_lookup(e, store)
    got = lookups[0]["params"] if lookups else {}
    check("period", want["period"], got.get("period"))
    check("compare", want["compare"], got.get("compare"))
    check("by", want["by"], got.get("by"))
    # The comparison's dates, when the expected part names its month ("2026-06" for "so
    # với Q2" on a 12-week figure): the name alone ("previous") would pass a wrong one.
    if e.get("compare_period"):
        ends = [end[:7] for _, end in got.get("compare_periods", [])]
        check("compare period", e["compare_period"], ends[0] if ends else None)
    # A rise or fall with no comparison named is answered against both (Bảo, 15/11).
    single = not isinstance(e["metric"], list)
    second = lookups[1]["params"]["compare"] if single and len(lookups) > 1 else None
    check("second comparison", e.get("also_compare"), second)
    expected_filters = tidy(Form(metric=e["metric"], filters=e.get("filters", {}))).filters
    check("filters", _filters(expected_filters), _filters(form["filters"]))
    if "claimed" in e:
        check("claimed", e["claimed"], form["claimed"])
    if answer["status"] != "answered":
        misses.append(f"status: expected answered, got {answer['status']}")
    return misses


def _expected_lookup(e: dict, store) -> dict:
    """Period, comparison and breakdown of the lookup the expected call runs."""
    first = e["metric"][0] if isinstance(e["metric"], list) else e["metric"]
    p = e["period"]
    period = p
    if p and p[:4].isdigit():
        y, part = p.split("-")
        period = (
            quarter(int(y), int(part[1:])) if part.startswith("Q") else month(int(y), int(part))
        )
    lk = query_metric(first, period, e["compare"], e.get("filters", {}), e.get("by"), store=store)
    params = lookup_audit(lk)["params"]
    return {"period": params["period"], "compare": params["compare"], "by": params["by"]}


def _filters(f: dict) -> dict:
    """Filters as sorted lists, without values that are only the default."""
    dims = metric_list()["dimensions"]
    out = {}
    for dim, value in f.items():
        values = sorted([value] if isinstance(value, str) else value)
        if values == [dims[dim].get("default")]:
            continue
        out[dim] = values
    return out


# -- report -----------------------------------------------------------------------------


def report(rows: list, source: Path) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    when = datetime.now(audit.TZ)
    path = RESULTS / f"{source.stem.split('_')[0]}-{when:%Y%m%d-%H%M%S}.md"
    passed = sum(1 for r in rows if not r[3])
    model = settings.config()["llm"]["model"]
    lines = [
        f"# Ask score, {when:%d/%m/%Y %H:%M}",
        "",
        "Synthetic data. Written by `scripts/eval_ask.py`.",
        "",
        f"- Questions: `{source.relative_to(ROOT)}`",
        f"- Model: `{model}`",
        f"- Right: **{passed} of {len(rows)}**",
        "",
        "| Id | Question | Result | What differs |",
        "|---|---|---|---|",
    ]
    for q, _answer, _, misses in rows:
        result = "ok" if not misses else "miss"
        diff = "<br>".join(m.replace("|", "\\|") for m in misses)
        lines.append(f"| {q['id']} | {q['text']} | {result} | {diff} |")
    lines += ["", "## Answers as shown", ""]
    for q, answer, _, _ in rows:
        lines.append(f"- **{q['id']}** {q['text']}  \n  → {answer['text']}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
