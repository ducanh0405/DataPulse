"""Ask: one fixed path per question (work items C3 and C4).

    understand -> check -> run -> answer, ask back or refuse -> log

`understand` turns the question into a `Form`: which metric, period, comparison, filters
and breakdown, or which kind of refusal. The model only fills this form; every value it
may use comes from app/metrics.yaml and config/refusals.yaml. `ask` takes a form as given
(tests and the eval set); without one, `understand` (app/ask/understand.py) has the model
fill it, through `fill_form` (default `llm.fill_form`, app/share/llm.py; tests pass a fake).

`check` merges a follow-up with the previous turn of the same conversation. `run` calls
`query_metric` at most twice. A refusal is built only from config/refusals.yaml, in three
parts: why not, the closest thing it can show, and where the information might be.

Conversation state lives in memory (ADR 0004). Every question is written to the audit log.
"""

from __future__ import annotations

import copy
import re
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, fields, replace
from datetime import date, timedelta
from functools import cache
from pathlib import Path

import yaml

from app.ask import language
from app.ask.answer import _mid, add_comparison, cutoff_sentence, shown_lookup, to_answer
from app.ask.answer import audit as lookup_audit
from app.ask.doc_answer import document_answer, document_titles
from app.share import audit, llm, wording
from app.share.periods import (
    Period,
    _plain_text,
    compare_periods,
    date_span,
    month,
    quarter,
    resolve,
    span,
    time_matches,
    times_in,
    unit_breakdown_asked,
)
from app.share.store import Store
from app.share.tools import NeedsFilter, NotMeasured, Refused, metric_list, query_metric
from app.share.wording import label as name_of
from app.share.wording import say

ROOT = Path(__file__).resolve().parent.parent.parent
REFUSALS_FILE = ROOT / "config" / "refusals.yaml"
# Offered when a refusal lists "the numbers I do have"; the contract's example shows five.
MAIN_METRICS = ["sales", "active_outlets", "value_share", "penetration", "distributor_stock"]
FORM_KINDS = ("answer", "why", "refuse", "document")
PANEL_SOURCE = "penetration_monthly"  # 12-week household figures, one per month
# Refusals the data decides, not the model: the lookup runs and finds the closest answer.
DATA_DECIDES = ("no_data_for_period", "not_measured", "too_much_left_out")


@cache
def refusal_table() -> dict:
    return yaml.safe_load(REFUSALS_FILE.read_text(encoding="utf-8"))


@dataclass
class Form:
    """What the model fills in for one question. For a follow-up, only what changes."""

    kind: str = "answer"  # answer | why | refuse | document
    metric: str | list[str] | None = None  # two metrics at most
    period: str | None = None  # a word from app/share/periods.py, or a month "YYYY-MM"
    # Dates the question names ("2-8/11"), "YYYY-MM-DD"; used instead of `period`.
    date_from: str | None = None
    date_to: str | None = None
    compare: str | None = None
    filters: dict[str, str | list[str]] = field(default_factory=dict)
    by: str | None = None
    refusal: str | None = None  # a kind from config/refusals.yaml
    # "up" or "down": the change the question takes for granted; "either": it asks which.
    claimed: str | None = None
    # A limit the rows must pass ("dưới 7 ngày", "giảm hơn 5%"): {"on": "value" | "rise" |
    # "fall", "op": "below" | "above", "value": 7}. Code checks the number is in the question.
    cutoff: dict | None = None
    follow_up: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> Form:
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})


class Assistant:
    def __init__(
        self,
        store: Store | None = None,
        log_dir: Path = audit.LOG_DIR,
        fill_form: Callable[[str, str, dict], dict] | None = None,
    ) -> None:
        self.store = store or Store()
        self.log_dir = log_dir
        self.fill_form = fill_form or llm.fill_form  # tests pass a fake model
        self.conversations: dict[str, Form] = {}
        self.languages: dict[str, str] = {}  # conversation id -> "vi" | "en"
        self.asked_languages: dict[str, str] = {}  # the language a user asked for by name

    def ask(
        self,
        text: str,
        conversation_id: str | None = None,
        form: Form | None = None,
        after: Form | None = None,
    ) -> dict:
        """Answer `text`. `form` skips the model (tests and the eval set). `after` is the turn
        a new conversation starts from, e.g. the alert card the question was asked on."""
        cid = conversation_id or f"C-{uuid.uuid4().hex[:8]}"
        if after is not None and cid not in self.conversations:
            self.conversations[cid] = after
        # Recognised by code and kept with the conversation (plan-english E1).
        # A language asked for by name ("answer in English") stays until another is asked
        # for, whatever language the next questions are typed in.
        if asked := language.switch_asked(text):
            self.asked_languages[cid] = asked
        lang = self.asked_languages.get(cid) or language.language_of(text, self.languages.get(cid))
        self.languages[cid] = lang
        with wording.use(lang):  # every sentence below is written in that language
            return self._ask(text, cid, lang, form)

    def _ask(self, text: str, cid: str, lang: str, form: Form | None) -> dict:
        previous = self.conversations.get(cid)
        model_error = None
        if form is None:
            try:
                form = self._understand(text, previous)
            except llm.LLMUnavailable as e:
                form, model_error = Form(kind="refuse", refusal="service_unavailable"), str(e)
        if form.kind not in FORM_KINDS:
            raise ValueError(f"unknown form kind {form.kind!r}")
        understood_form = form
        form = self._comparison_is_not_a_new_period(previous, form)
        form, changed = merge(previous, form)
        form = tidy(form)
        place = place_named(text)
        if place and form.kind != "refuse":  # h19: finer than the data, whatever the model read
            form = replace(form, kind="refuse", refusal="finer_than_data")
        answer, lookups, error, keep = self._run(form, text)
        if place:
            error = error or f"place check: the question names {place!r}"
        if lookups and answer["status"] == "answered":
            answer, error = self._check_time(text, form, lookups, answer, error)
        if lookups and answer["status"] == "answered" and not answer.get("clarify"):
            missing = filters_said_missing(text, form, rows={x.by for x in lookups})
            if missing:
                error = error or f"filter check: the question names {missing[0]}, not filtered"
                answer = confirm_filter(form, answer, *missing[0])
        if lookups and answer["status"] == "answered" and not answer.get("clarify"):
            answer = say_unit_breakdown_missing(text, answer)
        error = error or model_error

        if answer.get("understood"):
            answer["understood"]["changed"] = changed
        # Kept when a metric was understood: an answer, a question back (the reply fills
        # it in) or a refusal the data decides ("tháng 10 chưa có" -> "vậy tháng 9?").
        # Never a turn Ask did not understand.
        if keep:
            kind = "answer" if form.kind == "refuse" else form.kind
            self.conversations[cid] = replace(form, kind=kind, refusal=None)

        kind = "answer" if answer["status"] == "answered" else "refusal"
        log_id = audit.new_id(kind, self.log_dir)
        chart = answer.get("chart")
        if chart and chart["type"] == "number":  # the phone's big number, from the same figures
            answer = {
                **answer,
                "headline": {k: chart[k] for k in ("value", "unit", "deviation_pct")},
            }
        answer = {
            "conversation_id": cid,
            "lang": lang,  # proposed in ADR 0008; clients ignore fields they do not know
            **answer,
            "speech": {"text": _speech(answer["text"]), "audio_url": f"/api/v1/speech/{log_id}"},
            "log_id": log_id,
        }
        audit.write(
            {
                "log_id": log_id,
                "type": kind,
                "content": text,
                "params": {
                    "conversation_id": cid,
                    "lang": lang,
                    "understood_form": asdict(understood_form),  # before the follow-up merge
                    "form": asdict(form),
                    "changed": changed,
                },
                "result": {
                    "status": answer["status"],
                    "text": answer["text"],
                    "speech": answer["speech"]["text"],  # what GET /speech/{log_id} reads aloud
                    "lookups": [lookup_audit(x) for x in lookups],
                    "sources": answer["sources"],
                    "error": error,
                },
                "passed_gate": answer["status"] == "answered",
            },
            self.log_dir,
        )
        return answer

    def _understand(self, text: str, previous: Form | None) -> Form:
        from app.ask.understand import understand  # it imports this module

        return understand(text, previous, self.store.latest("sales_daily"), self.fill_form)

    # -- run ----------------------------------------------------------------------------

    def _run(self, form: Form, text: str = "") -> tuple[dict, list, str | None, bool]:
        """The answer, the lookups behind it, an error for the log, and whether the turn
        is kept as conversation state."""
        if form.kind == "refuse" and form.refusal in DATA_DECIDES and form.metric:
            form = replace(form, kind="answer")
        if form.kind == "refuse":
            return refusal(form.refusal or "outside_project", form), [], None, False
        if form.kind == "document":
            # Quoted from the documents by code (C7); nothing found is said, not guessed.
            found = document_answer(text)
            if found is None:
                return refusal("no_document", form, have=document_titles()), [], None, False
            return found, [], None, False
        # Something the question does not say is asked for, never guessed; the turn is
        # kept so the reply fills it in (fixes 3 and 4 after the honest score).
        if not form.metric:
            return ask_for_metric(form), [], None, True
        metrics = form.metric if isinstance(form.metric, list) else [form.metric]
        specs = metric_list()["metrics"]
        # A number read on one day (stock, days of stock, distribution) asked with no time
        # is the latest day, and the answer says so (q06 rule, Bảo 16/11).
        latest_day = form_period(form) is None and all("at" in specs[m]["calc"] for m in metrics)
        if latest_day:
            form = replace(form, period="yesterday")
        if form_period(form) is None and any(specs[m]["cadence"] != "monthly" for m in metrics):
            return ask_for_period(form), [], None, True
        try:
            lookups = [
                query_metric(m, form_period(form), form.compare, form.filters, form.by, self.store)
                for m in metrics[:2]
            ]
        except NeedsFilter as e:
            return ask_back(e), [], None, True
        except Refused as e:
            return refusal(e.kind, form, latest=e.latest, extra=e.extra), [], None, True
        except NotMeasured as e:
            return refusal("not_measured", form, not_measured=e), [], None, True
        except ValueError as e:  # a form the lookup cannot run: ask the user to say it again
            return _unclear(), [], str(e), False

        second = self._second_comparison(form, lookups)
        seen: list = []  # two metrics read the same rows: a left-out source is said once
        answers = []
        for x in lookups:
            answers.append(
                to_answer(
                    replace(
                        x,
                        dropped=[e for e in x.dropped if e not in seen],
                        incomplete=[e for e in x.incomplete if e not in seen],
                    )
                )
            )
            seen += x.dropped + x.incomplete
        answer = answers[0] if len(answers) == 1 else _combine(answers)
        if second is not None:
            answer = add_comparison(answer, lookups[0], second)
            lookups.append(second)
        answer["text"] = _premise(form, lookups) + answer["text"]
        if latest_day:
            answer["text"] = say(LATEST_DAY_SAID, LATEST_DAY_SAID_EN) + answer["text"]
        if form.cutoff and len(answers) == 1:
            answer["text"] += " " + cutoff_sentence(lookups[0], form.cutoff)
        if form.kind == "why":
            answer["text"] += " " + _why_note(lookups[0].metric)
        return answer, lookups, None, True

    def _comparison_is_not_a_new_period(self, previous: Form | None, form: Form) -> Form:
        """ "so với tháng trước?" after "doanh số tháng 10": the model may set the period
        to September as well as the comparison. A new period that is exactly what the
        previous question is compared with is the comparison, not a new period, so the
        period stays (q23, seen after fix 10)."""
        if not (form.follow_up and previous and form.compare and form.period):
            return form
        latest = self.store.latest("sales_daily")
        then, now = form_period(previous), _period(form.period)
        try:
            then = resolve(then, latest) if isinstance(then, str) else then
            now = resolve(now, latest) if isinstance(now, str) else now
            before = compare_periods(then, form.compare) if then else []
        except ValueError:
            return form
        if now is not None and any((p.start, p.end) == (now.start, now.end) for p in before):
            return replace(form, period=None)
        return form

    def _check_time(self, text: str, form: Form, lookups: list, answer: dict, error):
        """The time check (fix 1 after the honest score): every time the question writes
        out ("2-8/11", "T9", "Q3") must be a period Ask used, or Ask does not answer. A
        time in the future is a forecast; any other mismatch is confirmed first, never
        answered (Bảo, 15/11)."""
        latest = self.store.latest("sales_daily")
        used = [p for x in lookups for p in (x.period, *x.compare_periods)]
        specs = metric_list()["metrics"]
        # A 12-week household figure for September is the one for "Q3" (09/07-30/09).
        same_end = all(specs[x.metric]["source"] == PANEL_SOURCE for x in lookups)
        missed = [(w, p) for w, p in times_in(text, latest) if not time_matches(p, used, same_end)]
        if not missed:
            return answer, error
        words, named = missed[0]
        note = f"time check: the question names {words!r}, not a period used"
        if named.start > latest:
            return refusal("forecast", form), note
        return confirm_period(form, answer, lookups[0], named), note

    def _second_comparison(self, form: Form, lookups: list):
        """A question about a rise or fall that names no comparison ("sao tụt vậy",
        "tăng hay giảm") is answered against both the same period last year and the
        previous period, so Ask does not pick a side (Bảo, 15/11)."""
        first = lookups[0]
        asks_change = form.kind == "why" or form.claimed in ("up", "down", "either")
        if form.compare is not None or not asks_change or len(lookups) > 1:
            return None
        if first.period.kind == "year" or first.compare not in ("yoy", "previous"):
            return None  # for a year, the previous period is the same period last year
        other = "previous" if first.compare == "yoy" else "yoy"
        try:
            return query_metric(
                first.metric, form_period(form), other, form.filters, form.by, self.store
            )
        except Refused:  # e.g. too much left out of that comparison: keep the first one only
            return None


# -- forms that come from the screen ----------------------------------------------------


def form_from_alert(alert: dict) -> Form:
    """The turn an alert card stands for: its metric, scope and week (AskRequest.alert_id)."""
    start = date.fromisoformat(alert["week_start"])
    scope, key = alert["scope"], alert["metric"]["key"]
    filters: dict[str, str | list[str]] = {}
    for dim in ("region", "channel"):
        if scope.get(dim):
            filters[dim] = scope[dim]
    if scope.get("skus"):
        filters["sku"] = scope["skus"][0] if len(scope["skus"]) == 1 else list(scope["skus"])
    allowed = set(_metric_specs(key))
    return Form(
        metric=key,
        date_from=start.isoformat(),
        date_to=(start + timedelta(days=6)).isoformat(),
        filters={d: v for d, v in filters.items() if d in allowed},
    )


def form_from_understood(u: dict) -> Form:
    """The `understood` object read back into a form (AskRequest.form, after the user edited
    the chips): labels become codes again. A label that is not recognised is left out."""
    key = u["metric"]["key"]
    start, end = u["period"]["from"], u["period"]["to"]
    dims = metric_list()["dimensions"]
    filters: dict[str, str | list[str]] = {}
    for dim, shown in (u.get("filters") or {}).items():
        if dim not in dims:
            continue
        nodes = {**dims[dim]["members"], **dims[dim].get("groups", {})}
        by_label = {name: code for code, n in nodes.items() for name in n["label"].values()}
        codes = [by_label[x] for x in shown.split(", ") if x in by_label]
        if codes:
            filters[dim] = codes[0] if len(codes) == 1 else codes
    # "Cùng kỳ năm trước: Tuần 45/2025 (…)": the name before the colon
    named = re.split(r"[:;]", u.get("compare") or "")[0].strip()
    compares = metric_list()["periods"]["compare"]
    compare = next((c for c, n in compares.items() if named in n["label"].values()), None)
    monthly = metric_list()["metrics"][key]["cadence"] == "monthly"
    return Form(
        metric=key,
        period=end[:7] if monthly else None,
        date_from=None if monthly else start,
        date_to=None if monthly else end,
        compare=compare,
        filters=filters,
    )


# -- check: follow-ups ------------------------------------------------------------------


def merge(previous: Form | None, form: Form) -> tuple[Form, list[str]]:
    """A follow-up keeps the previous turn and changes only what it names. Returns the
    form to run and the names of what changed (filters by their dimension)."""
    if not form.follow_up or previous is None:
        return form, []
    out = copy.deepcopy(previous)
    out.kind, out.claimed, out.follow_up = form.kind, form.claimed, True
    changed = []
    if form.date_from and form.date_to:  # named dates replace the period, and the reverse
        if (form.date_from, form.date_to) != (previous.date_from, previous.date_to):
            out.period, out.date_from, out.date_to = None, form.date_from, form.date_to
            changed.append("period")
    elif form.period is not None and form.period != previous.period:
        out.date_from = out.date_to = None
    for name in ("metric", "period", "compare", "by", "cutoff"):
        value = getattr(form, name)
        if value is not None and value != getattr(previous, name):
            setattr(out, name, value)
            changed.append(name)
    for dim, value in form.filters.items():
        if out.filters.get(dim) != value:
            out.filters[dim] = value
            changed.append(dim)
    if "metric" in changed:  # drop filters the new metric does not have
        allowed = set(_metric_specs(out.metric))
        out.filters = {d: v for d, v in out.filters.items() if d in allowed}
    return out, changed


def tidy(form: Form) -> Form:
    """Drop filters that add nothing, so they cannot break the lookup: the default value
    of a dimension the metric does not take ("Milo" in "doanh số Milo"), a fixed filter
    (channel TT for distributor stock), and a segment the chosen product already implies.
    Also drops a breakdown by a dimension the question names one value of."""
    if not form.metric:
        return form
    names = form.metric if isinstance(form.metric, list) else [form.metric]
    specs = [metric_list()["metrics"][n] for n in names]
    dims = metric_list()["dimensions"]
    allowed = set(_metric_specs(form.metric))
    skus = form.filters.get("sku")
    skus = [skus] if isinstance(skus, str) else skus or []
    out = {}
    for dim, value in form.filters.items():
        values = [value] if isinstance(value, str) else list(value)
        if dim not in allowed and values == [dims[dim].get("default")]:
            continue
        if all(s.get("fixed_filters", {}).get(dim) == value for s in specs):
            continue
        if (
            dim == "segment"
            and skus
            and all(dims["sku"]["members"][k]["segment"] in values for k in skus)
        ):
            continue
        out[dim] = value
    # A breakdown by a dimension the question names one value of is one row: drop it, so
    # it cannot turn a list the user asked for into a question back (h07: by product line
    # with "Total Milo" named, next to two areas named).
    by = form.by
    if by and isinstance(out.get(by), str):
        by = None
    # A list of every member the metric has for the breakdown's dimension is no filter
    # (h02: share "MT vs TT theo kênh" lists both share channels). A shorter list stays:
    # "MT vs TT" for sales keeps two of four channels.
    if by and isinstance(out.get(by), list):
        everyone = set(dims[by]["members"])
        for s in specs:
            everyone &= set(s.get(f"allowed_{by}s", dims[by]["members"]))
        if set(out[by]) >= everyone:
            del out[by]
    if by == "segment" and skus:  # the products named already fix the segment (h05)
        by = None
    return replace(form, filters=out, by=by)


def _metric_specs(metric: str | list[str] | None) -> list[str]:
    names = metric if isinstance(metric, list) else [metric]
    specs = metric_list()["metrics"]
    dims: list[str] = []
    for n in names:
        dims += [*specs[n]["filters"], *specs[n].get("fixed_filters", {})]
    return dims


# -- answers that are not a number ------------------------------------------------------


def ask_back(e: NeedsFilter) -> dict:
    """ "Số ngày tồn kho cần chọn một vùng và một sản phẩm. Bạn muốn xem vùng nào, sản
    phẩm nào?" The choices for the first missing dimension are the suggestions."""
    dims = metric_list()["dimensions"]
    names = [_lower(name_of(dims[d])) for d in e.dims]
    label = name_of(metric_list()["metrics"][e.metric])
    if e.among:  # several were named, and they cannot all be shown here: pick one of them
        members = dims[e.dims[0]]["members"]
        text = say(
            f"{label} ở đây chỉ xem được một {names[0]} mỗi lần. Bạn muốn xem {names[0]} nào?",
            f"{label} can only be shown for one {names[0]} at a time here. Which {names[0]}?",
        )
        answer = _plain(text, suggestions=[name_of(members[c]) for c in e.among])
        answer["clarify"] = {"ask_for": e.dims}
        return answer
    text = say(
        f"{label} cần chọn một {' và một '.join(names)}. "
        f"Bạn muốn xem {', '.join(n + ' nào' for n in names)}?",
        f"{label} needs one {' and one '.join(names)}. Which {', which '.join(names)}?",
    )
    choices = [name_of(m) for m in dims[e.dims[0]]["members"].values()]
    answer = _plain(text, suggestions=choices)
    answer["clarify"] = {"ask_for": e.dims}  # proposed as an optional field (ADR 0007)
    return answer


def ask_for_metric(form: Form) -> dict:
    """ "Mình hiểu: kênh hiện đại, so với cùng kỳ năm trước. Bạn muốn xem số nào?" """
    said = _said(form)
    text = say(
        (f"Mình hiểu: {said}. " if said else "") + "Bạn muốn xem số nào?",
        (f"I understood: {said}. " if said else "") + "Which number would you like?",
    )
    specs = metric_list()["metrics"]
    out = _plain(text, suggestions=[name_of(specs[m]) for m in MAIN_METRICS])
    out["clarify"] = {"ask_for": ["metric"]}
    return out


def ask_for_period(form: Form) -> dict:
    """ "Mình hiểu: sức bán, Hà Nội, … Bạn muốn xem kỳ nào?" with periods to tap."""
    metric = form.metric[0] if isinstance(form.metric, list) else form.metric
    label = _lower(name_of(metric_list()["metrics"][metric]))
    said = ", ".join(x for x in (label, _said(form)) if x)
    words = ("last_week", "last_month", "this_month", "last_3_months")
    choices = [question_text(form, period=w) for w in words]
    text = say(
        f"Mình hiểu: {said}. Bạn muốn xem kỳ nào?",
        f"I understood: {said}. Which period would you like?",
    )
    out = _plain(text, suggestions=choices)
    out["clarify"] = {"ask_for": ["period"]}
    return out


def _said(form: Form) -> str:
    """What the form names besides the metric and the period, in words."""
    dims = metric_list()["dimensions"]
    parts = []
    for dim, value in form.filters.items():
        members = {**dims[dim]["members"], **dims[dim].get("groups", {})}
        parts += [name_of(members[v]) for v in ([value] if isinstance(value, str) else value)]
    if form.compare:
        compare = _lower(name_of(metric_list()["periods"]["compare"][form.compare]))
        parts.append(f"{say('so với', 'vs')} {compare}")
    return ", ".join(parts)


def confirm_period(form: Form, answer: dict, lookup, named: Period) -> dict:
    """ "Câu hỏi nhắc tới 02/11–08/11/2026, nhưng mình đang hiểu là tháng 11/2026 (…).
    Bạn muốn xem kỳ nào?" Both are offered as questions to tap; no number is shown."""
    asked = date_span(named.start, named.end)
    shown = _mid(lookup.period.label())
    base = question_text(replace(form, period=None, date_from=None, date_to=None))
    out = _plain(
        say(
            f"Câu hỏi nhắc tới {asked}, nhưng mình đang hiểu là {shown}. Bạn muốn xem kỳ nào?",
            f"The question mentions {asked}, but I read it as {shown}. "
            "Which period would you like?",
        ),
        suggestions=[f"{base} {asked}", f"{base} {shown}"],
    )
    out["understood"] = answer.get("understood")
    out["clarify"] = {"ask_for": ["period"]}
    return out


def refusal(
    kind: str,
    form: Form,
    latest: Period | None = None,
    not_measured: NotMeasured | None = None,
    have: list[str] | None = None,
    extra: list[str] | None = None,
) -> dict:
    """A refusal in three parts, all from config/refusals.yaml: why not, the closest thing
    it can show (tappable), and where the information might be."""
    table = refusal_table()
    spec = table["kinds"][kind]
    lang = wording.lang()
    why = " ".join([spec["why"][lang], *(extra or [])])  # extra: what code found, e.g. which data
    offers: list[str] = []
    if have:  # the documents Ask does have
        listed = ", ".join(have)
        why += say(f" Tài liệu mình có: {listed}.", f" The documents I have: {listed}.")
    if latest is not None:
        last = _mid(latest.label())
        why += say(f" Số mới nhất là {last}.", f" The latest figure is {last}.")
        offers.append(question_text(form, period=f"{latest.start:%Y-%m}"))
    elif not_measured is not None:
        for member in not_measured.allowed:
            offers.append(question_text(form, filters={**form.filters, not_measured.dim: member}))
    elif form.metric and kind not in ("outside_project", "too_much_left_out"):
        offers.append(question_text(form))  # e.g. the region that contains the province
    if not offers:
        if spec.get("offer_from") == "metric_labels":
            specs = metric_list()["metrics"]
            offers = [name_of(specs[m]) for m in MAIN_METRICS]
        else:
            offers = list(spec["offer"][lang])
    message = why
    look_in = spec.get("look_in")
    if look_in:
        where = look_in[lang]
        if look_in.get("is_example"):
            where += " " + table["example_marker"][lang]
        # In the message until ADR 0007 adds `where`.
        message += say(f" Thông tin này có thể có trong: {where}.", f" This may be in: {where}.")
    return {
        "status": "refused",
        "understood": None,
        "text": message,
        "chart": None,
        "table": None,
        "sources": [],
        "refusal": {
            "reason": spec["reason"],
            "kind": kind,  # proposed in ADR 0007; clients ignore fields they do not know
            "message": message,
            "suggestions": offers,
        },
        "suggestions": [],
    }


def question_text(form: Form, period: str | None = None, filters: dict | None = None) -> str:
    """A question the user can tap, e.g. "Doanh số Đông Nam Bộ tháng 10/2026"."""
    metric = form.metric[0] if isinstance(form.metric, list) else form.metric
    dims = metric_list()["dimensions"]
    parts = [name_of(metric_list()["metrics"][metric])]
    for dim, value in (filters if filters is not None else form.filters).items():
        for v in [value] if isinstance(value, str) else value:
            members = {**dims[dim]["members"], **dims[dim].get("groups", {})}
            parts.append(name_of(members[v]))
    when = period or form.period
    if when:
        parts.append(_period_words(when))
    elif isinstance(named := form_period(form), Period):
        parts.append(date_span(named.start, named.end))
    return " ".join(parts)


def _unclear() -> dict:
    specs = metric_list()["metrics"]
    return _plain(
        say(
            "Mình chưa hiểu rõ câu hỏi. Bạn nói rõ hơn giúp mình: số nào, ở đâu, kỳ nào?",
            "I did not quite understand the question. Could you say which number, where "
            "and which period?",
        ),
        suggestions=[name_of(specs[m]) for m in MAIN_METRICS],
    )


def place_named(text: str) -> str | None:
    """A province or city the question names (the data stops at regions), or None."""
    plain = " ".join(_plain_text(text).split())
    for place in refusal_table()["kinds"]["finer_than_data"]["places"]:
        if re.search(rf"\b{re.escape(_plain_text(place))}\b", plain):
            return place
    return None


# -- check: what the question names is filtered -----------------------------------------

SAID_DIMS = ("region", "channel", "segment", "sku", "area", "brand")


def members_said(text: str) -> dict[str, set[str]]:
    """The regions, channels, products, areas and brands the question names, by their
    labels and synonyms in the metric list, longest first. Typed with accents, matching
    keeps them ("sản lượng" is not "sàn"); typed without, one-word synonyms with accents
    are skipped ("gần day" is not "dây")."""
    low = text.lower()
    plain = _plain_text(low) == low.replace("đ", "d")
    norm = _plain_text if plain else str.lower
    s = " " + " ".join(norm(low).split()) + " "
    words = []
    for dim in SAID_DIMS:
        spec = metric_list()["dimensions"][dim]
        for code, m in {**spec["members"], **spec.get("groups", {})}.items():
            for w in [m["label"]["vi"], *m.get("synonyms", [])]:
                if plain and " " not in w.strip() and _plain_text(w) != w.lower():
                    continue
                words.append((norm(w), dim, code))
    out: dict[str, set[str]] = {}
    for w, dim, code in sorted(set(words), key=lambda x: -len(x[0])):
        pattern = rf"(?<!\w){re.escape(w)}(?:(?<=\d)(?:g|ml))?(?!\w)"  # "lon 400g"
        if re.search(pattern, s):
            out.setdefault(dim, set()).add(code)
            s = re.sub(pattern, " ", s)
    return out


def filters_said_missing(text: str, form: Form, rows=frozenset()) -> list[tuple[str, str]]:
    """What the question names but the form does not filter on, as (dimension, code).
    Not counted: the breakdown's dimension and any the lookup gave rows for (`rows`; its
    members are the rows, h07), a dimension the
    metric does not take, brand Milo (the default), and the product line when a product
    is named (the product fixes it)."""
    names = form.metric if isinstance(form.metric, list) else [form.metric]
    specs = metric_list()["metrics"]
    allowed = {d for n in names for d in specs[n]["filters"]}
    dims = metric_list()["dimensions"]
    said = members_said(text)
    missing = []
    for dim, codes in said.items():
        if dim == form.by or dim in rows or dim not in allowed:
            continue
        if dim == "brand" and codes == {"Milo"}:
            continue
        if dim == "segment" and ("sku" in said or form.filters.get("sku")):
            continue
        value = form.filters.get(dim)
        have = set([value] if isinstance(value, str) else value or [])
        groups = dims[dim].get("groups", {})
        for g in list(have):  # a group stands for its members
            have |= set(groups.get(g, {}).get("members", []))
        for code in sorted(codes):
            inside = set(groups.get(code, {}).get("members", []))
            if code not in have and not (inside and inside <= have):
                missing.append((dim, code))
    return missing


def confirm_filter(form: Form, answer: dict, dim: str, code: str) -> dict:
    """ "Câu hỏi nhắc tới Kênh hiện đại, nhưng mình chưa lọc theo đó. Bạn muốn xem kênh
    nào?" No number is shown: the one found would not be the one asked for."""
    spec = metric_list()["dimensions"][dim]
    label = name_of({**spec["members"], **spec.get("groups", {})}[code])
    with_it = question_text(form, filters={**form.filters, dim: code})
    which = _lower(name_of(spec))
    out = _plain(
        say(
            f"Câu hỏi nhắc tới {label}, nhưng mình chưa lọc theo đó. Bạn muốn xem {which} nào?",
            f"The question mentions {label}, but I have not filtered on it. "
            f"Which {which} would you like?",
        ),
        suggestions=[with_it, question_text(form)],
    )
    out["understood"] = answer.get("understood")
    out["clarify"] = {"ask_for": [dim]}
    return out


LATEST_DAY_SAID = "Mình lấy ngày mới nhất có số liệu. "
LATEST_DAY_SAID_EN = "I used the latest day with data. "
UNIT_NAMES = {"week": "tuần", "day": "ngày"}


def say_unit_breakdown_missing(text: str, answer: dict) -> dict:
    """h11: a breakdown by week or by day is not built. Ask says so first, then gives the
    number for the whole period, instead of quietly dropping what was asked."""
    unit = unit_breakdown_asked(text)
    if unit is None:
        return answer
    out = dict(answer)
    out["text"] = (
        say(
            f"Mình chưa tách được theo từng {UNIT_NAMES[unit]}, nên đây là số của cả kỳ. ",
            f"I can't break this down by {unit} yet, so this is the figure for the whole period. ",
        )
        + answer["text"]
    )
    return out


def _plain(text: str, suggestions: list[str] | None = None) -> dict:
    return {
        "status": "answered",
        "understood": None,
        "text": text,
        "chart": None,
        "table": None,
        "sources": [],
        "refusal": None,
        "suggestions": suggestions or [],
    }


# -- wording ----------------------------------------------------------------------------


def _premise(form: Form, lookups: list) -> str:
    """When the question takes a fall for granted and the number rose (or the reverse),
    say so first. With two comparisons that disagree, say it depends on which."""
    if form.claimed not in ("up", "down"):
        return ""
    lookups = [shown_lookup(x) for x in lookups]  # as the user reads the figures
    moves = [
        (x, "up" if x.total.change > 0 else "down")
        for x in lookups
        if x.total is not None and x.total.change and x.metric == lookups[0].metric
    ]
    wrong = [(x, d) for x, d in moves if d != form.claimed]
    if not wrong:
        return ""
    said = {"up": say("tăng", "up"), "down": say("giảm", "down")}
    label = _lower(lookups[0].label)
    claimed, found = said[form.claimed], said[wrong[0][1]]
    if len(wrong) == len(moves):
        return say(
            f"Thực ra {label} {found}, không phải {claimed}. ",
            f"Actually {label} went {found}, not {claimed}. ",
        )
    right = next(x for x, d in moves if d == form.claimed)
    with_right, with_wrong = _lower(_compare_name(right)), _lower(_compare_name(wrong[0][0]))
    return say(
        f"Còn tùy so với kỳ nào: {label} {claimed} so với {with_right}, nhưng {found} so với "
        f"{with_wrong}. ",
        f"It depends on the comparison: {label} went {claimed} vs {with_right}, but {found} "
        f"vs {with_wrong}. ",
    )


def _compare_name(lookup) -> str:
    return name_of(metric_list()["periods"]["compare"][lookup.compare])


def _why_note(metric: str) -> str:
    if metric_list()["metrics"][metric].get("drivers"):
        # Stand-in until explain_change exists (work item C2, ADR 0006).
        return say(
            "Phần tách nguyên nhân (số điểm bán mua, sức bán, giá) chưa có trong bản này.",
            "The cause split (buying outlets, rate of sale, price) is not in this version yet.",
        )
    return say(
        "Dữ liệu không tách được nguyên nhân của số này, nên mình chỉ cho xem số liệu.",
        "The data cannot split the cause of this number, so I only show the figures.",
    )


def _combine(answers: list[dict]) -> dict:
    """Two metrics in one question: both sentences, both in one table, no chart (two
    units cannot share one axis)."""
    out = copy.deepcopy(answers[0])
    out["understood"]["metric"]["label"] = ", ".join(
        a["understood"]["metric"]["label"] for a in answers
    )
    out["text"] = " ".join(a["text"] for a in answers)
    out["chart"] = None
    columns = list(answers[0]["table"]["columns"])
    if len(columns) > 3:
        columns[3] = say("Thay đổi", "Change")
    out["table"] = {"columns": columns, "rows": [r for a in answers for r in a["table"]["rows"]]}
    out["sources"] = []
    for a in answers:
        out["sources"] += [s for s in a["sources"] if s not in out["sources"]]
    out["notes"] = list(dict.fromkeys(n for a in answers for n in a.get("notes", [])))
    return out


def _speech(text: str) -> str:
    return text.replace("%", say(" phần trăm", " percent")).replace("  ", " ")


def _period(p: str | None) -> Period | str | None:
    if p and p[:4].isdigit():
        year, part = p.split("-")
        if part.startswith("Q"):  # "2026-Q3"
            return quarter(int(year), int(part[1:]))
        return month(int(year), int(part))
    return p


def form_period(form: Form) -> Period | str | None:
    """The period the form asks for: the named dates when there are both, else `period`.
    Dates that are not real dates, or in the wrong order, count as not given."""
    if form.date_from and form.date_to:
        try:
            start, end = date.fromisoformat(form.date_from), date.fromisoformat(form.date_to)
            return span(start, end)
        except ValueError:
            pass
    return _period(form.period)


def _period_words(p: str) -> str:
    if p[:4].isdigit():
        return _mid(_period(p).label())
    if p.startswith("last_") and p.endswith("_months"):  # "last_3_months"
        return say(f"{p.split('_')[1]} tháng gần nhất", p.replace("_", " "))
    # In English the word is its own key: "last_week" is "last week".
    return say(metric_list()["periods"]["words"][p]["synonyms"][0], p.replace("_", " "))


def _lower(s: str) -> str:
    return s[:1].lower() + s[1:]
