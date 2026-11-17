"""Understand a question (work item C3): the model fills a form, code checks it.

Every field of the form is a fixed list taken from app/metrics.yaml and
config/refusals.yaml (design rule 4), so the model cannot name a metric, a region or a
refusal that does not exist. The instructions are built from the same files, so a new
synonym in metrics.yaml reaches the model without a code change.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import replace
from datetime import date

from app.ask.assistant import FORM_KINDS, Form, refusal_table
from app.share.periods import COMPARES, WORDS, period_word_said, time_comparison_said, times_in
from app.share.tools import metric_list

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
# Refusals only code gives: the model may not pick them.
NEVER_PICKED = ("no_document", "too_much_left_out")
WEEKDAYS = ["thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật"]

FillForm = Callable[[str, str, dict], dict]


def understand(text: str, previous: Form | None, run_date: date, fill_form: FillForm) -> Form:
    """The form for `text`. `previous` is the last understood turn of the conversation."""
    question = text
    if previous is not None:
        prev = {k: v for k, v in previous.__dict__.items() if v not in (None, {}, False)}
        question = f"Lượt trước: {json.dumps(prev, ensure_ascii=False)}\nCâu hỏi: {text}"
    data = fill_form(instructions(run_date), question, schema(run_date))
    form = to_form(data, previous is not None)
    # A cut-off counts only when its number is written in the question (fix 9).
    if form.cutoff and form.cutoff["value"] not in numbers_in(text):
        form = replace(form, cutoff=None)
    # Dates and "N tháng gần đây" count only when the question writes a time out: code
    # checks, so the model cannot add one the question never said. For "tuần rồi" the
    # model often adds its own dates too; they are dropped and the period word is kept,
    # so code, not the model, works out the dates.
    form = _said_period_word(form, text)
    # Two numbers side by side ("sell-in so vs sales") with a comparison the question does
    # not name: the "so vs" joins the two numbers, it is not a comparison of time (h12).
    if isinstance(form.metric, list) and form.compare:
        words = metric_list()["periods"]["compare"].get(form.compare, {}).get("synonyms", [])
        if not time_comparison_said(text, words):
            form = replace(form, compare=None)
    if times_in(text, run_date):
        return form
    word = data.get("period") if data.get("period_named", True) else None
    if word and not _said_period_word(replace(form, period=word), text).period:
        word = None
    if (form.period or "").startswith("last_"):
        form = replace(form, period=word)
    return replace(form, date_from=None, date_to=None)


# The latest day is left out: a wrong guess of "now" costs little, and the answer shows
# the date. Every other period word must be in the question (fix A, 15/11).
UNCHECKED_WORDS = ("yesterday",)


def _said_period_word(form: Form, text: str) -> Form:
    """A period word ("tuần rồi") the question does not say is dropped, as if no period
    was given: a follow-up keeps the previous period, a new question is asked which."""
    word = form.period
    words = metric_list()["periods"]["words"]
    if word in words and word not in UNCHECKED_WORDS:
        if not period_word_said(text, words[word]["synonyms"]):
            return replace(form, period=None)
    return form


def _cutoff(data: dict) -> dict | None:
    on, op, value = data.get("cutoff_on"), data.get("cutoff_op"), data.get("cutoff_value")
    if on not in ("value", "rise", "fall") or not isinstance(value, (int, float)):
        return None
    if on == "value" and op not in ("below", "above"):
        return None
    return {"on": on, "op": op if on == "value" else None, "value": abs(value)}


def numbers_in(text: str) -> set[float]:
    """Every number written in the question ("7", "5%", "2,5")."""
    return {float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", text)}


def to_form(data: dict, has_previous: bool = True) -> Form:
    """The model's JSON as a Form. Empty lists and nulls mean "not said"."""
    metrics = [m for m in (data.get("metric"), data.get("metric_2")) if m]
    kind = data.get("kind") or "answer"
    # A number or a time the question does not name is never guessed (fix 3 after the
    # honest score: h06 got "sales, last week" made up). For a follow-up, empty means
    # "the same as before"; for a refusal, the metric is the closest question, kept.
    if kind in ("answer", "why") and not data.get("metric_named", True):
        metrics = []
    # A period word counts only when the model says the question names a time. Dates and
    # "N tháng" are checked against the question's text instead (understand), because the
    # model fills them but often answers period_named false for them.
    period = data.get("period") if data.get("period_named", True) else None
    n = data.get("last_months")
    if isinstance(n, int) and 2 <= n <= 24:  # "3 tháng gần đây": a period code reads it
        period = f"last_{n}_months"
    filters: dict[str, str | list[str]] = {}
    for dim in FILTER_DIMS:
        values = [v for v in data.get(dim) or [] if v]
        if values:
            filters[dim] = values[0] if len(values) == 1 else values
    return Form(
        kind=kind,
        metric=metrics[0] if len(metrics) == 1 else (metrics or None),
        period=period,
        date_from=data.get("date_from"),
        date_to=data.get("date_to"),
        # A comparison counts only when the question names one; otherwise the metric's
        # default applies, and a question about a rise or fall gets both.
        compare=data.get("compare") if data.get("compare_named") else None,
        filters=filters,
        by=data.get("by"),
        refusal=data.get("refusal"),
        claimed=data.get("claimed"),
        cutoff=_cutoff(data),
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


def quarters(run_date: date) -> list[str]:
    """Every quarter from the first in the data to the current one, as "YYYY-Qn"."""
    return [m[:5] + f"Q{(int(m[5:]) + 2) // 3}" for m in months(run_date) if int(m[5:]) % 3 == 1]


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
        # Asked before the value, as for compare_named: without them the model fills in
        # a likely metric or period the question never said.
        "metric_named": {"type": "boolean"},
        "metric": one_of(metric_keys),
        "metric_2": one_of(metric_keys),
        "period_named": {"type": "boolean"},
        "period": one_of([*WORDS, *months(run_date), *quarters(run_date)]),
        # Named dates; code checks they are real dates and builds the period.
        "date_from": {"type": ["string", "null"]},
        "date_to": {"type": ["string", "null"]},
        "last_months": {"type": ["integer", "null"]},
        # Asked before `compare`: the model fills fields in order, and choosing a
        # comparison first makes it find one in words like "tụt".
        "compare_named": {"type": "boolean"},
        # "none" (no comparison) has no words that say it, so the model is not offered it.
        "compare": one_of([c for c in COMPARES if c != "none"]),
        **{dim: members(dim) for dim in FILTER_DIMS},
        "by": one_of(
            ["region", "channel", "segment", "sku", "brand", "area", "panel_segment", "month"]
        ),
        "refusal": one_of([k for k in refusal_table()["kinds"] if k not in NEVER_PICKED]),
        "claimed": one_of(["up", "down", "either"]),
        "cutoff_on": one_of(["value", "rise", "fall"]),
        "cutoff_op": one_of(["below", "above"]),
        "cutoff_value": {"type": ["number", "null"]},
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
        "Questions are informal Vietnamese or English, often mixed, with abbreviations, "
        "missing diacritics, typos or spoken fillers (ờ, à, em ơi). The form is filled the "
        "same way for both languages. All data is synthetic.",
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
        '- A named month is "YYYY-MM". "tháng 10", "T10", "Oct" or "October" without a year '
        "means this year's October. A month after the current one is the future: refuse as "
        "forecast.",
        '- A named quarter is "YYYY-Qn" ("Q3", "quý 3" without a year: this year\'s).',
        '- Dates named in the question ("2-8/11", "từ 1/10 đến 15/10", "ngày 12/11", "Nov 2-8", '
        '"2 to 8 Nov", "12 Nov", "last 4 weeks", "last 7 days"; a/b is day/month): '
        "date_from and date_to as YYYY-MM-DD, and period null. A date without a year is "
        "this year. Otherwise date_from and date_to are null.",
        '- "3 tháng gần đây", "6 tháng qua", "N tháng gần nhất", "last 3 months": '
        "last_months N, and period "
        "null. These are the last N complete months. Otherwise last_months null.",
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
- metric_named: true only when the question itself names or clearly describes the number
  (doanh số, bán được bao nhiêu, ROS, share, độ phủ, tồn kho, sales, stock...). A short
  follow-up that only changes a region, channel, product or time ("còn MT thì sao?",
  "and MT?") names no number:
  false, and metric null. Never pick a likely number the question does not say.
- period_named: true only when the question itself says a time (a period word, a month,
  dates, "Q3", "3 tháng gần đây"). Otherwise false, and period, date_from, date_to null.
- metric: the one number asked for. metric_2 only when two numbers are asked in one
  question; otherwise null.
- Filters: fill only what the question says. Never guess a value it does not name. A
  group (South, NorthAll) is one value. If a product word fits several products (e.g.
  "lon" alone), leave sku empty.
- by: when the question asks for a breakdown ("theo vùng", "theo kênh", "theo sản phẩm",
  "SKU nào chạy nhất", "by region", "per channel", "which SKU sells best"). "từng tháng",
  "theo tháng", "mỗi tháng", "by month", "monthly": by "month".
- claimed: "down" when the question takes a fall for granted ("tụt", "giảm", "sụt",
  "dropped", "fell"), "up" when it takes a rise for granted, "either" when it asks whether
  it rose or fell ("tăng hay giảm", "lên hay xuống", "up or down"); otherwise null.
- cutoff: when the question asks which rows pass a limit: "dưới 7 ngày", "trên 50%",
  "below 7 days", "above 50%" -> cutoff_on "value", cutoff_op "below" or "above"; "giảm
  hơn 5%", "down more than 5%" -> cutoff_on "fall"; "tăng trên 10%", "up more than 10%"
  -> cutoff_on "rise". cutoff_value is the number as written (7, 50, 5).
  Otherwise all three null.
- compare_named: true only when the question itself names what to compare with
  ("cùng kỳ", "YoY", "so với tuần trước", "so với tháng 9", "trung bình 4 tuần",
  "vs last year", "vs LY", "vs last week", "compared to September"). Words that only
  describe a change ("tụt", "giảm", "tăng", "sụt", "tăng hay giảm", "dropped", "grew")
  never name a comparison. Otherwise false, and compare null.
- forecast is only for the team's own numbers in the future (sales, share, a target).
  Anything else outside the data (weather, prices of shares, news) is outside_project.
- For a refusal, still fill metric, period and filters of the closest question the data
  can answer, when there is one: a province or city becomes the region that contains it.
- Follow-ups: when "Lượt trước" is given and the question only changes part of it ("còn
  miền Bắc?", "so với tháng trước?", "theo kênh thì sao?", "and the North?", "vs last
  month?", "by channel?", or a reply naming a region,
  product, number or time), set follow_up true and fill only what changes; leave the rest
  empty or null. "so với tháng trước?" after a question about tháng 10 changes only
  compare (previous): the period stays, so period null. A complete new question has
  follow_up false."""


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
        if kind in ("weak_evidence", "service_unavailable", *NEVER_PICKED):
            continue  # decided by code, never by the model
        examples = "; ".join(r.get("examples", []))
        out.append(f"- {kind}: {r['why']['en']}" + (f" e.g. {examples}" if examples else ""))
    return out
