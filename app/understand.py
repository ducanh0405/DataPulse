"""Understand a question (work item C3): the model fills a form, code checks it.

Every field of the form is a fixed list taken from app/metrics.yaml and
config/refusals.yaml (design rule 4), so the model cannot name a metric, a region or a
refusal that does not exist. The instructions are built from the same files, so a new
synonym in metrics.yaml reaches the model without a code change.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date

from app.assistant import FORM_KINDS, Form, refusal_table
from app.periods import COMPARES, WORDS
from app.tools import metric_list

# Filter fields of the form, in the order the instructions list them.
FILTER_DIMS = (
    "region",
    "channel",
    "segment",
    "sku",
    "area",
    "panel_segment",
    "category_basis",
    "brand",
)
WEEKDAYS = ["thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật"]

FillForm = Callable[[str, str, dict], dict]


def understand(text: str, previous: Form | None, run_date: date, fill_form: FillForm) -> Form:
    """The form for `text`. `previous` is the last understood turn of the conversation."""
    question = text
    if previous is not None:
        prev = {k: v for k, v in previous.__dict__.items() if v not in (None, {}, False)}
        question = f"Lượt trước: {json.dumps(prev, ensure_ascii=False)}\nCâu hỏi: {text}"
    data = fill_form(instructions(run_date), question, schema(run_date))
    return to_form(data, previous is not None)


def to_form(data: dict, has_previous: bool = True) -> Form:
    """The model's JSON as a Form. Empty lists and nulls mean "not said"."""
    metrics = [m for m in (data.get("metric"), data.get("metric_2")) if m]
    filters: dict[str, str | list[str]] = {}
    for dim in FILTER_DIMS:
        values = [v for v in data.get(dim) or [] if v]
        if values:
            filters[dim] = values[0] if len(values) == 1 else values
    return Form(
        kind=data.get("kind") or "answer",
        metric=metrics[0] if len(metrics) == 1 else (metrics or None),
        period=data.get("period"),
        # A comparison counts only when the question names one; otherwise the metric's
        # default applies, and a question about a rise or fall gets both.
        compare=data.get("compare") if data.get("compare_named") else None,
        filters=filters,
        by=data.get("by"),
        refusal=data.get("refusal"),
        claimed=data.get("claimed"),
        follow_up=bool(data.get("follow_up")) and has_previous,
    )


# -- the form ---------------------------------------------------------------------------


def months(run_date: date) -> list[str]:
    """Every month from the first in the data to the current one, as "YYYY-MM"."""
    out, y, m = [], 2024, 1
    while (y, m) <= (run_date.year, run_date.month):
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def schema(run_date: date) -> dict:
    ml = metric_list()
    dims = ml["dimensions"]
    metric_keys = list(ml["metrics"])

    def one_of(values: list) -> dict:
        return {"type": ["string", "null"], "enum": [*values, None]}

    def members(dim: str) -> dict:
        codes = [*dims[dim]["members"], *dims[dim].get("groups", {})]
        return {"type": "array", "items": {"type": "string", "enum": codes}}

    properties = {
        "kind": {"type": "string", "enum": list(FORM_KINDS)},
        "metric": one_of(metric_keys),
        "metric_2": one_of(metric_keys),
        "period": one_of([*WORDS, *months(run_date)]),
        # Asked before `compare`: the model fills fields in order, and choosing a
        # comparison first makes it find one in words like "tụt".
        "compare_named": {"type": "boolean"},
        # "none" (no comparison) has no words that say it, so the model is not offered it.
        "compare": one_of([c for c in COMPARES if c != "none"]),
        **{dim: members(dim) for dim in FILTER_DIMS},
        "by": one_of(["region", "channel", "segment", "sku", "brand", "panel_segment"]),
        "refusal": one_of(list(refusal_table()["kinds"])),
        "claimed": one_of(["up", "down", "either"]),
        "follow_up": {"type": "boolean"},
    }
    return {"type": "object", "properties": properties, "required": list(properties)}


# -- the instructions -------------------------------------------------------------------


def instructions(run_date: date) -> str:
    ml = metric_list()
    weekday = WEEKDAYS[run_date.weekday()]
    parts = [
        "You read questions from the Milo sales and marketing team in Vietnam and fill in a "
        "form. You never answer the question and never write a number: code does that. "
        "Questions are informal Vietnamese, often with English words, abbreviations, missing "
        "diacritics, typos or spoken fillers (ờ, à, em ơi). All data is synthetic.",
        f"Today is {weekday} {run_date:%d/%m/%Y}; the latest day in the data is "
        f"{run_date:%d/%m/%Y}.",
        RULES,
        "## Metrics (metric: Vietnamese name; words people use; filters it takes)",
        *_metric_lines(ml),
        "## Filter values (code = name; words people use)",
        *_dimension_lines(ml),
        "## Period words (period: words people use; meaning)",
        *[
            f"- {k}: {', '.join(w['synonyms'])}; {w['means']}"
            for k, w in ml["periods"]["words"].items()
        ],
        '- A named month is "YYYY-MM". "tháng 10" without a year means this year\'s '
        "October. A month after the current one is the future: refuse as forecast.",
        "- No time word at all: period null.",
        "## Comparisons (compare: words people use). Null when the question names none: "
        'words like "tăng hay giảm", "tụt", "sao rồi" do not name a comparison.',
        *[
            f"- {k}: {', '.join(c['synonyms']) or '(never said)'}"
            for k, c in ml["periods"]["compare"].items()
            if c["synonyms"]
        ],
        "## Refusals (refusal: when to use it; example questions)",
        *_refusal_lines(),
    ]
    return "\n".join(parts)


RULES = """## How to fill the form
- kind: "answer" for a number; "why" when the question asks why a number changed;
  "document" for questions about company documents (promotion calendar, brand plan, region
  list, metric definitions, how a number is calculated); "refuse" when the data cannot
  answer (see Refusals).
- metric: the one number asked for. metric_2 only when two numbers are asked in one
  question; otherwise null.
- Filters: fill only what the question says. Never guess a value it does not name. A
  group (South, NorthAll) is one value. If a product word fits several products (e.g.
  "lon" alone), leave sku empty.
- by: when the question asks for a breakdown ("theo vùng", "theo kênh", "theo sản phẩm",
  "SKU nào chạy nhất").
- claimed: "down" when the question takes a fall for granted ("tụt", "giảm", "sụt"),
  "up" when it takes a rise for granted, "either" when it asks whether it rose or fell
  ("tăng hay giảm", "lên hay xuống"); otherwise null.
- compare_named: true only when the question itself names what to compare with
  ("cùng kỳ", "YoY", "so với tuần trước", "so với tháng 9", "trung bình 4 tuần").
  Words that only describe a change ("tụt", "giảm", "tăng", "sụt", "tăng hay giảm") never
  name a comparison. Otherwise false, and compare null.
- forecast is only for the team's own numbers in the future (sales, share, a target).
  Anything else outside the data (weather, prices of shares, news) is outside_project.
- For a refusal, still fill metric, period and filters of the closest question the data
  can answer, when there is one: a province or city becomes the region that contains it.
- Follow-ups: when "Lượt trước" is given and the question only changes part of it ("còn
  miền Bắc?", "so với tháng trước?", "theo kênh thì sao?", or a reply naming a region or
  product), set follow_up true and fill only what changes; leave the rest empty or null.
  A complete new question has follow_up false."""


def _metric_lines(ml: dict) -> list[str]:
    out = []
    for key, m in ml["metrics"].items():
        line = f"- {key}: {m['label']['vi']}; {', '.join(m['synonyms'])}; {', '.join(m['filters'])}"
        if m.get("fixed_filters"):
            line += f"; only {m['fixed_filters']}"
        if m.get("allowed_channels"):
            line += f"; channels {m['allowed_channels']} only"
        out.append(line)
    return out


def _dimension_lines(ml: dict) -> list[str]:
    out = []
    for dim in FILTER_DIMS:
        d = ml["dimensions"][dim]
        out.append(f"{dim}:")
        for code, m in {**d["members"], **d.get("groups", {})}.items():
            out.append(f"- {code} = {m['label']['vi']}; {', '.join(m.get('synonyms', []))}")
        if d.get("ambiguous"):
            for word, codes in d["ambiguous"].items():
                out.append(f'- "{word}" alone is ambiguous ({", ".join(codes)}): leave empty')
        if d.get("default"):
            out.append(f"- default {d['default']}: leave empty unless the question names one")
    return out


def _refusal_lines() -> list[str]:
    out = []
    for kind, r in refusal_table()["kinds"].items():
        if kind in ("weak_evidence", "service_unavailable"):
            continue  # decided by code, never by the model
        examples = "; ".join(r.get("examples", []))
        out.append(f"- {kind}: {r['why']['en']}" + (f" e.g. {examples}" if examples else ""))
    return out
