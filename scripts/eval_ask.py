"""Score Ask against the test questions (Ask plan step 5).

Sends every question in tests/eval/ask_questions.yaml through the real model and the
harness, and compares what Ask understood with the question's `expected` part. A follow-up
is sent in the same conversation as the question it follows. Writes a report to
tests/eval/results/ and prints the score.

Each miss gets a cause. Every question is also replayed with the form the model should
have filled in (`expected`), with no model call. If that replay misses too, the miss is a
"harness gap": our code gets it wrong whatever model reads the question. If the replay is
right, it is a "model misread": the model filled the form wrong and no code check caught
it. A question marked `unsupported` is a harness gap.

Each miss also gets an effect: "wrong number shown" when Ask showed a number that is not the
one asked for, "safe miss" when it asked back, confirmed or refused instead of answering.
`--model` scores another model without changing config/demo.toml.

    uv run python scripts/eval_ask.py              # all questions
    uv run python scripts/eval_ask.py q01 q02      # some of them
    uv run python scripts/eval_ask.py --file tests/eval/holdout_questions.yaml
    uv run python scripts/eval_ask.py --model gemini-3.5-flash-lite h11 h12

ALL DATA IS SYNTHETIC. Uses the model in config/demo.toml and the key in .env.
"""

from __future__ import annotations

import copy
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import yaml

from app.share import settings

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.ask.answer import audit as lookup_audit  # noqa: E402
from app.ask.assistant import Assistant, Form, tidy  # noqa: E402
from app.share import audit  # noqa: E402
from app.share.periods import iso_week, month, quarter  # noqa: E402
from app.share.tools import metric_list, query_metric  # noqa: E402

QUESTIONS = ROOT / "tests" / "eval" / "ask_questions.yaml"
RESULTS = ROOT / "tests" / "eval" / "results"
# The file a document question must be answered from, by the name its `expected` gives.
DOCUMENT_FILES = {
    "promotion calendar": "lich-khuyen-mai-2026.md",
    "metric definitions": "dinh-nghia-chi-so.md",
}
PAUSE_SECONDS = 4.5  # stays under the free tier's requests per minute


def main(args: list[str]) -> int:
    path = QUESTIONS
    if "--file" in args:
        i = args.index("--file")
        path = ROOT / args[i + 1]
        args = args[:i] + args[i + 2 :]
    if "--model" in args:
        i = args.index("--model")
        use_model(args[i + 1])
        args = args[:i] + args[i + 2 :]
    only = args
    items = yaml.safe_load(path.read_text(encoding="utf-8"))
    if only:
        wanted = set(only) | {q["follows"] for q in items if q["id"] in only and q["follows"]}
        items = [q for q in items if q["id"] in wanted]
    for q in items:
        if "expected" not in q:
            raise SystemExit(f"{q['id']} has no expected part: write it before scoring")
    replayed = replay(items)
    log_dir = Path(tempfile.mkdtemp(prefix="eval_ask_"))
    bot = Assistant(log_dir=log_dir)
    conversation: dict[str, str] = {}  # question id -> conversation id
    rows = []
    for q in items:
        cid = conversation.get(q["follows"]) if q["follows"] else None
        answer = bot.ask(q["text"], cid)
        conversation[q["id"]] = answer["conversation_id"]
        record = audit.read(log_dir)[-1]
        misses = score(q["expected"], answer, record, bot.store)
        why = cause(q["expected"], misses, replayed[q["id"]])
        rows.append((q, answer, record, misses, why, effect(misses, answer, record)))
        mark = "ok  " if not misses else "MISS"
        print(f"{mark} {q['id']}  {q['text'][:60]}" + (f"  [{why}]" if why else ""))
        time.sleep(PAUSE_SECONDS)
    path = report(rows, path)
    passed = sum(1 for r in rows if not r[3])
    print(f"\n{passed}/{len(rows)} right. Report: {path.relative_to(ROOT)}")
    return 0


# -- cause of a miss -------------------------------------------------------------------

HARNESS_GAP = "harness gap"
MODEL_MISREAD = "model misread"


def week_as_dates(e: dict) -> dict:
    """An expected part whose period is a week the question writes by its dates or number
    ("2026-W45") as the model fills it: those dates, no period word."""
    p = e.get("period")
    if not (p and "-W" in p):
        return e
    y, w = p.split("-W")
    week = iso_week(int(y), int(w))
    return {**e, "period": None, "date_from": f"{week.start}", "date_to": f"{week.end}"}


def expected_form(e: dict) -> Form:
    """The form the model should fill in for a question with expected part `e`."""
    e = week_as_dates(e)
    kind = {"ask_back": "answer"}.get(e["kind"], e["kind"])
    # `compare` names the lookup that runs; with `also_compare` the question names no
    # comparison, so the model leaves it empty and Ask runs both.
    compare = None if e.get("also_compare") else e.get("compare")
    filters = e.get("filters") or {}
    return Form.from_dict({**e, "kind": kind, "compare": compare, "filters": filters})


def replay(items: list[dict]) -> dict[str, list[str]]:
    """Each question's misses when Ask gets the right form: no model call, no requests.
    A follow-up is replayed in the same conversation as the question it follows."""
    log_dir = Path(tempfile.mkdtemp(prefix="eval_replay_"))
    bot = Assistant(log_dir=log_dir)
    conversation: dict[str, str] = {}
    out = {}
    for q in items:
        e = q["expected"]
        cid = conversation.get(q["follows"]) if q["follows"] else None
        try:
            answer = bot.ask(q["text"], cid, form=expected_form(e))
        except Exception as err:  # the harness itself fails on the right form
            out[q["id"]] = [f"replay error: {type(err).__name__}: {err}"]
            continue
        conversation[q["id"]] = answer["conversation_id"]
        out[q["id"]] = score(e, answer, audit.read(log_dir)[-1], bot.store)
    return out


def cause(e: dict, misses: list[str], replay_misses: list[str]) -> str:
    """Why a question missed: our code (harness gap) or the model's reading of it."""
    if not misses:
        return ""
    if "unsupported" in e or replay_misses:
        return HARNESS_GAP
    return MODEL_MISREAD


WRONG_SHOWN = "wrong number shown"
SAFE_MISS = "safe miss"


def effect(misses: list[str], answer: dict, record: dict) -> str:
    """What the user got from a miss: a number that is not the one asked for (the harmful
    kind), or a question back, a confirmation or a refusal (annoying, not harmful)."""
    if not misses:
        return ""
    shown = (
        answer["status"] == "answered"
        and not answer.get("clarify")
        and bool(record["result"]["lookups"])
    )
    return WRONG_SHOWN if shown else SAFE_MISS


def use_model(name: str) -> None:
    """Score with model `name` instead of the one in config/demo.toml (the file is kept)."""
    read = settings.config

    def config() -> dict:
        cfg = copy.deepcopy(read())  # the cached settings stay as they are
        cfg["llm"]["model"] = name
        return cfg

    settings.config = config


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
        quoted = [s["name"] for s in answer.get("sources") or [] if s.get("kind") == "doc"]
        check("document", DOCUMENT_FILES.get(e.get("document")), quoted[0] if quoted else None)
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
    if p and p[:4].isdigit():  # "2026-11", "2026-Q3", or "2026-W45" for a week named by dates
        y, part = p.split("-")
        if part.startswith("W"):
            period = iso_week(int(y), int(part[1:]))
        elif part.startswith("Q"):
            period = quarter(int(y), int(part[1:]))
        else:
            period = month(int(y), int(part))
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
    gaps = sum(1 for r in rows if r[4] == HARNESS_GAP)
    misreads = sum(1 for r in rows if r[4] == MODEL_MISREAD)
    wrong = sum(1 for r in rows if r[5] == WRONG_SHOWN)
    safe = sum(1 for r in rows if r[5] == SAFE_MISS)
    model = settings.config()["llm"]["model"]
    lines = [
        f"# Ask score, {when:%d/%m/%Y %H:%M}",
        "",
        "Synthetic data. Written by `scripts/eval_ask.py`.",
        "",
        f"- Questions: `{source.relative_to(ROOT)}`",
        f"- Model: `{model}`",
        f"- Right: **{passed} of {len(rows)}**",
        f"- Misses by cause: {gaps} {HARNESS_GAP}, {misreads} {MODEL_MISREAD}",
        f"- Misses by effect: **{wrong} {WRONG_SHOWN}**, {safe} {SAFE_MISS}",
        "",
        f"Cause: each question is replayed with the right form and no model. **{HARNESS_GAP}**:"
        " the replay misses too, so our code is wrong whatever the model; fix it in the code."
        f" **{MODEL_MISREAD}**: the replay is right, so the model filled the form wrong and no"
        " code check caught it; a new check on the question text may still catch it, which"
        " also does not depend on the model.",
        "",
        f"Effect: **{WRONG_SHOWN}**: Ask showed a number that is not the one asked for."
        f" **{SAFE_MISS}**: Ask asked back, confirmed the period or refused instead.",
        "",
        "| Id | Question | Result | Cause | Effect | What differs |",
        "|---|---|---|---|---|---|",
    ]
    for q, _answer, _, misses, why, hurt in rows:
        result = "ok" if not misses else "miss"
        diff = "<br>".join(m.replace("|", "\\|") for m in misses)
        lines.append(f"| {q['id']} | {q['text']} | {result} | {why} | {hurt} | {diff} |")
    lines += ["", "## Answers as shown", ""]
    for q, answer, *_ in rows:
        lines.append(f"- **{q['id']}** {q['text']}  \n  → {answer['text']}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
