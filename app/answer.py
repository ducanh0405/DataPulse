"""Turn a `Lookup` from tools.py into the Answer shape of the API contract.

`text` here is the template sentence. It is the fallback when the model's wording fails
the number check (design rule 1), and its figures are the only ones that check accepts:
`fmt` is the single way a number is written for the user.

The harness adds what a lookup cannot know: `conversation_id`, `log_id`, `speech` and
`understood.changed`. Refusals and questions back are built by the harness (step 4).
Text for the user is Vietnamese.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from datetime import timedelta

from app import charts
from app.periods import date_span, month, quarter
from app.tools import Lookup, Row, metric_list

COUNT_UNITS = {"điểm bán", "đơn vị bán lẻ", "lượt điểm bán"}
SYNTHETIC = "dữ liệu mô phỏng"
FEW_ROWS = 3  # up to this many rows, the sentence gives each row and its change


# -- numbers for display ----------------------------------------------------------------


def _vn(x: float, decimals: int) -> str:
    """Vietnamese digits: dot between thousands, comma before decimals."""
    s = f"{x:,.{decimals}f}"
    return s.replace(",", " ").replace(".", ",").replace(" ", ".")


def _display(value: float, unit: str) -> tuple[float, int, str]:
    """How a value is written: the divisor, the decimals and the unit words. Every
    number shows at least 3 significant digits ("4,52 lần", not "4,5"), so a change
    worked out from the shown figures stays close to the exact one. Percentages keep
    one decimal, the usual way to write them; counts and đồng are whole numbers."""
    if unit == "VND":
        if abs(value) >= 1e9:
            return 1e9, _decimals(value / 1e9, 2), " tỷ đồng"
        if abs(value) >= 1e6:
            return 1e6, _decimals(value / 1e6, 1), " triệu đồng"
        return 1, 0, " đồng"
    if unit.startswith("VND /"):
        return 1, 0, f" đồng /{unit[len('VND /') :]}"
    if unit.startswith("%"):
        return 1, 1, "%"
    if unit in COUNT_UNITS:
        return 1, 0, f" {unit}"
    return 1, _decimals(value, 1), f" {unit}"


def _decimals(x: float, least: int) -> int:
    digits = len(str(int(abs(x)))) if abs(x) >= 1 else 0
    return max(least, 3 - digits)


def fmt(value: float, unit: str) -> str:
    """A value with its unit, as the user reads it, e.g. "1,84 tỷ đồng", "57,5%"."""
    scale, decimals, words = _display(value, unit)
    return f"{_vn(value / scale, decimals)}{words}"


def shown(value: float | None, unit: str) -> float | None:
    """The value exactly as fmt writes it (7,58 tỷ đồng is 7.58e9)."""
    if value is None:
        return None
    scale, decimals, _ = _display(value, unit)
    return round(value / scale, decimals) * scale


def shown_row(row: Row | None, unit: str) -> Row | None:
    """A row with its values as shown and its change worked out from them, so the
    reader's own subtraction or division gives the figure in the sentence and the table
    (Bảo, 15/11). The exact values stay in the audit log."""
    if row is None:
        return None
    now, before = shown(row.value_now, unit), shown(row.value_before, unit)
    change = pct = None
    if now is not None and before is not None:
        change = round(now - before, 6)  # no float noise (-0.12, not -0.12000000000000001)
        pct = round(change / before * 100, 6) if before else None
    return replace(row, value_now=now, value_before=before, change=change, change_pct=pct)


def shown_lookup(lookup: Lookup) -> Lookup:
    """The lookup with every row as shown (shown_row)."""
    return replace(
        lookup,
        total=shown_row(lookup.total, lookup.unit),
        rows=[shown_row(r, lookup.unit) for r in lookup.rows],
    )


def is_percent(unit: str) -> bool:
    return unit.startswith("%")


def change_sentence(row: Row, unit: str, compare_name: str) -> str:
    """ "Giảm 8,0% so với cùng kỳ năm trước (2,00 tỷ đồng)." A percent number changes by
    points, worked out from the two figures as shown, so the reader's own subtraction
    gives the same answer (61,6% and 60,7% is 0,9 points, whatever the decimals)."""
    if row.value_before is None:
        return f"Không có số liệu {compare_name} để so sánh."
    change = row.change
    if is_percent(unit):
        change = round(float(f"{row.value_now:.1f}") - float(f"{row.value_before:.1f}"), 1)
    if change == 0:
        return f"Bằng {compare_name} ({fmt(row.value_before, unit)})."
    way = "Tăng" if change > 0 else "Giảm"
    if is_percent(unit):
        size = f"{_vn(abs(change), 1)} điểm phần trăm"
    elif row.change_pct is not None:
        size = f"{_vn(abs(row.change_pct), 1)}%"
    else:
        size = fmt(abs(row.change), unit)
    return f"{way} {size} so với {compare_name} ({fmt(row.value_before, unit)})."


# -- the Answer -------------------------------------------------------------------------


def to_answer(lookup: Lookup) -> dict:
    lookup = shown_lookup(lookup)
    spec = metric_list()["metrics"][lookup.metric]
    scope = _scope(lookup, spec)
    head = lookup.label + (f" {scope}" if scope else "")
    when = lookup.period.label()
    start = lookup.period.start
    if spec.get("rolling_weeks"):  # "Tháng 9/2026 (12 tuần 09/07–30/09/2026)"
        start = lookup.period.end - timedelta(days=7 * spec["rolling_weeks"] - 1)
        when = f"{when} ({spec['rolling_weeks']} tuần {date_span(start, lookup.period.end)})"
    compare_name = _lower(_compare_label(lookup.compare))

    return {
        "status": "answered",
        "understood": {
            "metric": {"key": lookup.metric, "label": lookup.label},
            "period": {
                "from": start.isoformat(),
                "to": lookup.period.end.isoformat(),
                "label": when,
            },
            "compare": compare_text(lookup),
            "filters": dict(lookup.filter_labels),
            "changed": [],
        },
        "text": _text(lookup, spec, head, when, compare_name),
        "chart": _chart(lookup, head, when),
        "table": _table(lookup),
        "sources": _sources(lookup, spec),
        "refusal": None,
        "suggestions": _suggestions(lookup, spec, head),
    }


def audit(lookup: Lookup) -> dict:
    """What the answer was computed from and what came out, for the audit log."""

    def value(row: Row | None) -> dict | None:
        if row is None:
            return None
        return {
            "value_now": row.value_now,
            "value_before": row.value_before,
            "change_pct": row.change_pct,
        }

    return {
        "params": {
            "metric": lookup.metric,
            "period": [lookup.period.start.isoformat(), lookup.period.end.isoformat()],
            "compare": lookup.compare,
            "compare_periods": [
                [p.start.isoformat(), p.end.isoformat()] for p in lookup.compare_periods
            ],
            "filters": lookup.filters,
            "by": lookup.by,
        },
        "result": {"total": value(lookup.total), "rows": {r.member: value(r) for r in lookup.rows}},
        "queries": lookup.queries,
        "notes": lookup.notes,
    }


def add_comparison(answer: dict, first: Lookup, second: Lookup) -> dict:
    """The same number against a second comparison (when the question names none): one
    more sentence after the first change, three more table columns, both comparisons in
    `understood.compare`. The chart keeps the first."""
    out = copy.deepcopy(answer)
    first, second = shown_lookup(first), shown_lookup(second)
    name = _lower(_compare_label(second.compare))
    out["understood"]["compare"] += "; " + compare_text(second)
    total = second.total
    if total is not None and total.value_now is not None and first.total is not None:
        said = change_sentence(first.total, first.unit, _lower(_compare_label(first.compare)))
        extra = change_sentence(total, second.unit, name)
        out["text"] = out["text"].replace(said, f"{said} {extra}", 1)
    else:
        out["text"] += f" Bảng có thêm so sánh với {name}."
    change = "Thay đổi (điểm %)" if is_percent(second.unit) else f"Thay đổi ({second.unit})"
    table = out["table"]
    table["columns"] = [*table["columns"], _compare_label(second.compare), change, "Thay đổi (%)"]
    by_label = {r.label: r for r in second.rows}
    if second.total is not None:
        by_label["Tổng" if second.rows else second.label] = second.total
    for row in table["rows"]:
        r = by_label.get(row[0])
        row += [r.value_before, r.change, r.change_pct] if r else [None, None, None]
    return out


def compare_text(lookup: Lookup) -> str:
    """ "Cùng kỳ năm trước: Tuần 45/2025 (03/11–09/11/2025)"."""
    name = _compare_label(lookup.compare)
    ps = lookup.compare_periods
    if not ps:
        return name
    if len(ps) == 1:
        return f"{name}: {ps[0].label()}"
    return f"{name}: {date_span(min(p.start for p in ps), max(p.end for p in ps))}"


# -- parts ------------------------------------------------------------------------------


def _text(lookup: Lookup, spec: dict, head: str, when: str, compare_name: str) -> str:
    unit = lookup.unit
    if lookup.at is not None and lookup.period.kind != "day":  # a day already is its date
        when = f"{when}, tại ngày {lookup.at:%d/%m/%Y}"
    parts = []
    total = lookup.total
    if total is not None:
        if total.value_now is None:
            parts.append(f"Không có số liệu {_lower(head)} trong {when}.")
        else:
            parts.append(f"{head}, {when}: {fmt(total.value_now, unit)}.")
            if lookup.compare != "none":
                parts.append(change_sentence(total, unit, compare_name))
    if lookup.rows:
        dim = _lower(_dim_label(lookup.by))
        if total is None:
            if _named_rows(lookup):  # the user asked for these rows: no excuse needed
                parts.append(f"{head}, {when}:")
            else:
                parts.append(
                    f"{head}, {when}: không gộp được giữa các {dim}, nên mình liệt kê từng {dim}."
                )
        shown = [r for r in lookup.rows if r.value_now is not None]
        if len(shown) <= FEW_ROWS:  # each row with its change: "Nông thôn 22,2%, giảm ..."
            for r in shown:
                said = f"{r.label} {fmt(r.value_now, unit)}"
                if lookup.compare != "none":
                    said += ", " + _lower(change_sentence(r, unit, compare_name))
                else:
                    said += "."
                parts.append(said)
        else:
            hi = max(shown, key=lambda r: r.value_now)
            lo = min(shown, key=lambda r: r.value_now)
            parts.append(
                f"Cao nhất là {hi.label} ({fmt(hi.value_now, unit)}), "
                f"thấp nhất là {lo.label} ({fmt(lo.value_now, unit)})."
            )
            if lookup.compare != "none":
                parts.append(_ups_and_downs(shown, unit, dim, compare_name))
    if lookup.metric == "volume" and len(lookup.filters.get("sku", [])) != 1:
        parts.append("Số này cộng gộp các cỡ bao bì khác nhau.")
    for n in lookup.notes:
        if n.startswith("quarter_as_rolling:") and spec.get("rolling_weeks"):
            # h07: "Q3" for a household figure is the 12 weeks to 30/09, and says what it misses.
            y, m = map(int, n.split(":")[1].split("-"))
            q = quarter(y, (m + 2) // 3)
            start = lookup.period.end - timedelta(days=7 * spec["rolling_weeks"] - 1)
            gap = (
                f", thiếu {date_span(q.start, start - timedelta(days=1))}"
                if start > q.start
                else ""
            )
            weeks, name = spec["rolling_weeks"], q.label().split(" (")[0]
            window = date_span(start, lookup.period.end)
            said = (
                f"Số này chỉ có theo {weeks} tuần, nên {name} được đọc bằng {weeks} tuần "
                f"{window}{gap}."
            )
            if lookup.compare_periods:  # the quarter compared with is read the same way
                end = lookup.compare_periods[0].end
                other = quarter(end.year, (end.month + 2) // 3).label().split(" (")[0]
                then = date_span(end - timedelta(days=7 * weeks - 1), end)
                said += f" {other} được so bằng {weeks} tuần {then}."
            parts.append(said)
    if "no_total_across_month" in lookup.notes and lookup.period.kind == "quarter":
        parts.append(f"{lookup.label} không có số cho cả quý, nên mình cho từng tháng.")
    missing = [n.split(":")[1] for n in lookup.notes if n.startswith("not_published:")]
    if missing:  # "3 tháng gần đây" for a share: October is not out yet, and Ask says so
        names = ", ".join(month(*map(int, m.split("-"))).label() for m in missing)
        parts.append(f"{names} chưa có số liệu.")
    if "latest_month_shown" in lookup.notes:
        parts.append("Đây là tháng mới nhất đã có số liệu. Bạn muốn xem tháng nào khác?")
    return " ".join(parts)


def cutoff_sentence(lookup: Lookup, cutoff: dict) -> str:
    """Which rows pass a limit the user named, from the figures as shown: "Dưới 7 ngày:
    không có sản phẩm nào (thấp nhất: Milo hộp 110 ml, 10,8 ngày)." or "Giảm hơn 5% so với
    cùng kỳ năm trước: 2 vùng: Miền Tây (−6,1%), Hà Nội (−5,4%)." (fix 9)"""
    lookup = shown_lookup(lookup)
    unit, on, value = lookup.unit, cutoff["on"], cutoff["value"]
    written = _vn(value, 0 if float(value).is_integer() else 1)
    compare_name = _lower(_compare_label(lookup.compare))
    if on == "value":
        head = (
            f"{'Dưới' if cutoff['op'] == 'below' else 'Trên'} {written}{_display(value, unit)[2]}"
        )
    else:
        size = f"{written} điểm phần trăm" if is_percent(unit) else f"{written}%"
        head = f"{'Tăng' if on == 'rise' else 'Giảm'} hơn {size} so với {compare_name}"

    def measure(r: Row) -> float | None:
        if on == "value":
            return r.value_now
        return r.change if is_percent(unit) else r.change_pct

    def passes(m: float) -> bool:
        if on == "value":
            return m < value if cutoff["op"] == "below" else m > value
        return m > value if on == "rise" else m < -value

    def said(r: Row) -> str:
        m = measure(r)
        if on == "value":
            return fmt(r.value_now, unit)
        return f"{_vn(m, 1)} điểm phần trăm" if is_percent(unit) else f"{_vn(m, 1)}%"

    rows = [r for r in (lookup.rows or [lookup.total]) if r is not None and measure(r) is not None]
    if not rows:
        return ""
    if not lookup.rows:  # one figure: does it pass?
        return f"{head}: {'có' if passes(measure(rows[0])) else 'không'}."
    dim = _lower(_dim_label(lookup.by))
    hits = [r for r in rows if passes(measure(r))]
    if hits:
        listed = ", ".join(f"{r.label} ({said(r)})" for r in hits)
        return f"{head}: {len(hits)} {dim}: {listed}."
    # None passes: name the row that comes closest, so the "no" can be checked.
    low = on == "fall" or cutoff.get("op") == "below"
    closest = min(rows, key=measure) if low else max(rows, key=measure)
    which = {"fall": "giảm nhiều nhất", "rise": "tăng nhiều nhất"}.get(
        on, "thấp nhất" if low else "cao nhất"
    )
    return f"{head}: không có {dim} nào ({which}: {closest.label}, {said(closest)})."


def _named_rows(lookup: Lookup) -> bool:
    """Whether the rows are members the question named ("nông thôn vs thành thị"), or
    months it asked for ("3 tháng gần đây")."""
    return lookup.by == "month" or len(lookup.filters.get(lookup.by, [])) > 1


def _ups_and_downs(rows: list[Row], unit: str, dim: str, compare_name: str) -> str:
    """ "So với cùng kỳ năm trước: tăng ở 2, giảm ở 4 trong 6 vùng." Each row's direction
    is read from the figures as shown, as in change_sentence."""
    moves = []
    for r in rows:
        if r.value_before is None:
            continue
        said = change_sentence(r, unit, compare_name)
        moves.append("up" if said.startswith("Tăng") else "down" if said.startswith("Giảm") else "")
    if not moves:
        return f"Không có số liệu {compare_name} để so sánh."
    counts = [
        f"{w} ở {moves.count(k)}" for k, w in (("up", "tăng"), ("down", "giảm")) if moves.count(k)
    ]
    same = moves.count("")
    if same:
        counts.append(f"không đổi ở {same}")
    return f"So với {compare_name}: {', '.join(counts)} trong {len(moves)} {dim}."


def _chart(lookup: Lookup, head: str, when: str) -> dict | None:
    title = f"{head}, {when}"
    if lookup.by == "month":  # a time axis, oldest first
        before = _compare_label(lookup.compare) if lookup.compare != "none" else None
        points = [(r.label, r.value_now, r.value_before) for r in lookup.rows]
        return charts.line(title, lookup.unit, points, when, before)
    if lookup.rows:
        before = _compare_label(lookup.compare) if lookup.compare != "none" else None
        bars = [(r.label, r.value_now, r.value_before) for r in lookup.rows]
        return charts.bar_h(title, lookup.unit, bars, when, before)
    if lookup.total is None or lookup.total.value_now is None:
        return None
    return charts.number(title, lookup.unit, lookup.total.value_now, lookup.total.change_pct)


def _table(lookup: Lookup) -> dict:
    """Value now, value before and the change, so the figure can be checked."""
    first = _dim_label(lookup.by) if lookup.rows else "Chỉ số"
    columns = [first, lookup.period.label()]
    with_compare = lookup.compare != "none"
    if with_compare:
        change = "Thay đổi (điểm %)" if is_percent(lookup.unit) else f"Thay đổi ({lookup.unit})"
        columns += [_compare_label(lookup.compare), change, "Thay đổi (%)"]

    def line(label: str, r: Row) -> list:
        out = [label, r.value_now]
        return out + [r.value_before, r.change, r.change_pct] if with_compare else out

    rows = [line(r.label, r) for r in lookup.rows]
    if lookup.total is not None:
        rows.append(line("Tổng" if lookup.rows else lookup.label, lookup.total))
    return {"columns": columns, "rows": rows}


def _sources(lookup: Lookup, spec: dict) -> list[dict]:
    if spec["cadence"] == "monthly":
        detail = f"Tính đến {lookup.period.label()}"
    elif lookup.at is not None:
        detail = f"Ngày {lookup.at:%d/%m/%Y}"
    else:
        detail = date_span(lookup.period.start, lookup.period.end)
    if lookup.compare_at:
        detail += "; so với " + ", ".join(f"{d:%d/%m/%Y}" for d in lookup.compare_at)
    elif lookup.compare_periods:
        detail += "; so với " + compare_text(lookup)
    out = [{"kind": "data", "name": spec["source"], "detail": f"{detail} ({SYNTHETIC})"}]
    den = spec["calc"].get("denominator", "")
    if "." in den:
        out.append(
            {
                "kind": "data",
                "name": den.split(".")[0],
                "detail": f"Tổng số điểm bán theo vùng và kênh ({SYNTHETIC})",
            }
        )
    return out


def _suggestions(lookup: Lookup, spec: dict, head: str) -> list[str]:
    out = []
    if "latest_month_shown" in lookup.notes:
        p = lookup.period
        earlier = month(p.start.year - (p.start.month == 1), (p.start.month - 2) % 12 + 1)
        last_year = month(p.start.year - 1, p.start.month)
        out += [f"{head} {_lower(earlier.label())}", f"{head} {_lower(last_year.label())}"]
    if lookup.by is None:
        for dim in ("region", "channel"):
            if dim in spec["filters"] and len(lookup.filters.get(dim, [])) != 1:
                out.append(f"{head} theo {_lower(_dim_label(dim))}")
    total = lookup.total
    if spec.get("drivers") and total is not None and total.change:
        out.append(f"Vì sao {_lower(head)} {'tăng' if total.change > 0 else 'giảm'}?")
    return out[:3]


# -- labels -----------------------------------------------------------------------------


def _scope(lookup: Lookup, spec: dict) -> str:
    """The filters for the sentence, in metrics.yaml order. Defaults are left out (they
    show in `understood`), except the brand, which a share sentence needs."""
    dims = metric_list()["dimensions"]
    shown = []
    order = sorted(spec["filters"], key=lambda d: d != "brand")  # "Thị phần Milo, ..."
    for dim in order:
        if dim not in lookup.filter_labels:
            continue
        if dim == lookup.by and _named_rows(lookup):  # the rows already name them
            continue
        default = dims[dim].get("default")
        if dim != "brand" and default is not None and lookup.filters[dim] == [default]:
            continue
        shown.append(lookup.filter_labels[dim])
    return ", ".join(shown)


def _compare_label(key: str) -> str:
    return metric_list()["periods"]["compare"][key]["label"]["vi"]


def _dim_label(dim: str | None) -> str:
    if dim == "month":  # a time axis, not a dimension in metrics.yaml
        return "Tháng"
    return metric_list()["dimensions"][dim]["label"]["vi"] if dim else ""


def _lower(s: str) -> str:
    return s[:1].lower() + s[1:]
