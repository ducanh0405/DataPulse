"""Ask: one fixed path per question (work items C3 and C4).

    understand -> check -> run -> answer, ask back or refuse -> log

`understand` turns the question into a `Form`: which metric, period, comparison, filters
and breakdown, or which kind of refusal. The model only fills this form; every value it
may use comes from app/metrics.yaml and config/refusals.yaml. This version takes the form
as given (tests and the eval set); step 4b adds the model that fills it.

`check` merges a follow-up with the previous turn of the same conversation. `run` calls
`query_metric` at most twice. A refusal is built only from config/refusals.yaml, in three
parts: why not, the closest thing it can show, and where the information might be.

Conversation state lives in memory (ADR 0004). Every question is written to the audit log.
"""

from __future__ import annotations

import copy
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, fields, replace
from functools import cache
from pathlib import Path

import yaml

from app import audit, llm
from app.answer import add_comparison, to_answer
from app.answer import audit as lookup_audit
from app.periods import Period, month
from app.store import Store
from app.tools import NeedsFilter, NotMeasured, Refused, metric_list, query_metric

ROOT = Path(__file__).resolve().parent.parent
REFUSALS_FILE = ROOT / "config" / "refusals.yaml"
# Offered when a refusal lists "the numbers I do have"; the contract's example shows five.
MAIN_METRICS = ["sales", "active_outlets", "value_share", "penetration", "distributor_stock"]
FORM_KINDS = ("answer", "why", "refuse", "document")
# Refusals the data decides, not the model: the lookup runs and finds the closest answer.
DATA_DECIDES = ("no_data_for_period", "not_measured")


@cache
def refusal_table() -> dict:
    return yaml.safe_load(REFUSALS_FILE.read_text(encoding="utf-8"))


@dataclass
class Form:
    """What the model fills in for one question. For a follow-up, only what changes."""

    kind: str = "answer"  # answer | why | refuse | document
    metric: str | list[str] | None = None  # two metrics at most
    period: str | None = None  # a word from app/periods.py, or a month "YYYY-MM"
    compare: str | None = None
    filters: dict[str, str | list[str]] = field(default_factory=dict)
    by: str | None = None
    refusal: str | None = None  # a kind from config/refusals.yaml
    # "up" or "down": the change the question takes for granted; "either": it asks which.
    claimed: str | None = None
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

    def ask(self, text: str, conversation_id: str | None = None, form: Form | None = None) -> dict:
        """Answer `text`. `form` skips the model (tests and the eval set)."""
        cid = conversation_id or f"C-{uuid.uuid4().hex[:8]}"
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
        form, changed = merge(previous, form)
        form = tidy(form)
        answer, lookups, error, keep = self._run(form)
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
        answer = {
            "conversation_id": cid,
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
                    "understood_form": asdict(understood_form),  # before the follow-up merge
                    "form": asdict(form),
                    "changed": changed,
                },
                "result": {
                    "status": answer["status"],
                    "text": answer["text"],
                    "lookups": [lookup_audit(x) for x in lookups],
                    "error": error,
                },
                "passed_gate": answer["status"] == "answered",
            },
            self.log_dir,
        )
        return answer

    def _understand(self, text: str, previous: Form | None) -> Form:
        from app.understand import understand  # it imports this module

        return understand(text, previous, self.store.latest("sales_daily"), self.fill_form)

    # -- run ----------------------------------------------------------------------------

    def _run(self, form: Form) -> tuple[dict, list, str | None, bool]:
        """The answer, the lookups behind it, an error for the log, and whether the turn
        is kept as conversation state."""
        if form.kind == "refuse" and form.refusal in DATA_DECIDES and form.metric:
            form = replace(form, kind="answer")
        if form.kind == "refuse":
            return refusal(form.refusal or "outside_project", form), [], None, False
        if form.kind == "document":
            # Company documents are work item C7.
            return (
                _plain("Phần trả lời từ tài liệu công ty chưa có trong bản này."),
                [],
                None,
                False,
            )
        metrics = form.metric if isinstance(form.metric, list) else [form.metric]
        try:
            lookups = [
                query_metric(
                    m, _period(form.period), form.compare, form.filters, form.by, self.store
                )
                for m in metrics[:2]
            ]
        except NeedsFilter as e:
            return ask_back(e), [], None, True
        except Refused as e:
            return refusal(e.kind, form, latest=e.latest), [], None, True
        except NotMeasured as e:
            return refusal("not_measured", form, not_measured=e), [], None, True
        except ValueError as e:  # a form the lookup cannot run: ask the user to say it again
            return _unclear(), [], str(e), False

        second = self._second_comparison(form, lookups)
        answers = [to_answer(x) for x in lookups]
        answer = answers[0] if len(answers) == 1 else _combine(answers)
        if second is not None:
            answer = add_comparison(answer, lookups[0], second)
            lookups.append(second)
        answer["text"] = _premise(form, lookups) + answer["text"]
        if form.kind == "why":
            answer["text"] += " " + _why_note(lookups[0].metric)
        return answer, lookups, None, True

    def _second_comparison(self, form: Form, lookups: list):
        """A question about a rise or fall that names no comparison ("sao tụt vậy",
        "tăng hay giảm") is answered against both the same period last year and the
        previous period, so Ask does not pick a side (Bảo, 16/11)."""
        first = lookups[0]
        asks_change = form.kind == "why" or form.claimed in ("up", "down", "either")
        if form.compare is not None or not asks_change or len(lookups) > 1:
            return None
        if first.period.kind == "year" or first.compare not in ("yoy", "previous"):
            return None  # for a year, the previous period is the same period last year
        other = "previous" if first.compare == "yoy" else "yoy"
        return query_metric(
            first.metric, _period(form.period), other, form.filters, form.by, self.store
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
    for name in ("metric", "period", "compare", "by"):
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
    (channel TT for distributor stock), and a segment the chosen product already implies."""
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
    return replace(form, filters=out)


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
    names = [_lower(dims[d]["label"]["vi"]) for d in e.dims]
    label = metric_list()["metrics"][e.metric]["label"]["vi"]
    text = (
        f"{label} cần chọn một {' và một '.join(names)}. "
        f"Bạn muốn xem {', '.join(n + ' nào' for n in names)}?"
    )
    choices = [m["label"]["vi"] for m in dims[e.dims[0]]["members"].values()]
    answer = _plain(text, suggestions=choices)
    answer["clarify"] = {"ask_for": e.dims}  # proposed as an optional field (ADR 0007)
    return answer


def refusal(
    kind: str,
    form: Form,
    latest: Period | None = None,
    not_measured: NotMeasured | None = None,
) -> dict:
    """A refusal in three parts, all from config/refusals.yaml: why not, the closest thing
    it can show (tappable), and where the information might be."""
    table = refusal_table()
    spec = table["kinds"][kind]
    why = spec["why"]["vi"]
    offers: list[str] = []
    if latest is not None:
        why += f" Số mới nhất là {_lower(latest.label())}."
        offers.append(question_text(form, period=f"{latest.start:%Y-%m}"))
    elif not_measured is not None:
        for member in not_measured.allowed:
            offers.append(question_text(form, filters={**form.filters, not_measured.dim: member}))
    elif form.metric and kind != "outside_project":
        offers.append(question_text(form))  # e.g. the region that contains the province
    if not offers:
        if spec.get("offer_from") == "metric_labels":
            specs = metric_list()["metrics"]
            offers = [specs[m]["label"]["vi"] for m in MAIN_METRICS]
        else:
            offers = list(spec["offer"]["vi"])
    message = why
    look_in = spec.get("look_in")
    if look_in:
        where = look_in["vi"]
        if look_in.get("is_example"):
            where += " " + table["example_marker"]["vi"]
        message += f" Thông tin này có thể có trong: {where}."  # until ADR 0007 adds `where`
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
    parts = [metric_list()["metrics"][metric]["label"]["vi"]]
    for dim, value in (filters if filters is not None else form.filters).items():
        for v in [value] if isinstance(value, str) else value:
            members = {**dims[dim]["members"], **dims[dim].get("groups", {})}
            parts.append(members[v]["label"]["vi"])
    when = period or form.period
    if when:
        parts.append(_period_words(when))
    return " ".join(parts)


def _unclear() -> dict:
    specs = metric_list()["metrics"]
    return _plain(
        "Mình chưa hiểu rõ câu hỏi. Bạn nói rõ hơn giúp mình: số nào, ở đâu, kỳ nào?",
        suggestions=[specs[m]["label"]["vi"] for m in MAIN_METRICS],
    )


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
    moves = [
        (x, "up" if x.total.change > 0 else "down")
        for x in lookups
        if x.total is not None and x.total.change and x.metric == lookups[0].metric
    ]
    wrong = [(x, d) for x, d in moves if d != form.claimed]
    if not wrong:
        return ""
    said = {"up": "tăng", "down": "giảm"}
    label = _lower(lookups[0].label)
    if len(wrong) == len(moves):
        return f"Thực ra {label} {said[wrong[0][1]]}, không phải {said[form.claimed]}. "
    right = next(x for x, d in moves if d == form.claimed)
    return (
        f"Còn tùy so với kỳ nào: {label} {said[form.claimed]} so với "
        f"{_lower(_compare_name(right))}, nhưng {said[wrong[0][1]]} so với "
        f"{_lower(_compare_name(wrong[0][0]))}. "
    )


def _compare_name(lookup) -> str:
    return metric_list()["periods"]["compare"][lookup.compare]["label"]["vi"]


def _why_note(metric: str) -> str:
    if metric_list()["metrics"][metric].get("drivers"):
        # Stand-in until explain_change exists (work item C2, ADR 0006).
        return "Phần tách nguyên nhân (số điểm bán mua, sức bán, giá) chưa có trong bản này."
    return "Dữ liệu không tách được nguyên nhân của số này, nên mình chỉ cho xem số liệu."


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
        columns[3] = "Thay đổi"
    out["table"] = {"columns": columns, "rows": [r for a in answers for r in a["table"]["rows"]]}
    out["sources"] = []
    for a in answers:
        out["sources"] += [s for s in a["sources"] if s not in out["sources"]]
    return out


def _speech(text: str) -> str:
    return text.replace("%", " phần trăm").replace("  ", " ")


def _period(p: str | None) -> Period | str | None:
    if p and p[:4].isdigit():
        year, m = map(int, p.split("-"))
        return month(year, m)
    return p


def _period_words(p: str) -> str:
    if p[:4].isdigit():
        return _lower(_period(p).label())
    return metric_list()["periods"]["words"][p]["synonyms"][0]


def _lower(s: str) -> str:
    return s[:1].lower() + s[1:]
