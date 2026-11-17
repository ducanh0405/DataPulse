"""The plain sentences about faulty data, in the language being written (wording.use).

One place for them, so Ask, the morning brief and the quality report word the same problem the
same way. Each takes the Store's `Excluded` (duck-typed: source, rule, detail, series, days).
"""

from __future__ import annotations

from datetime import date, timedelta

from app.share import wording
from app.share.periods import date_span
from app.share.wording import say


def sentence(e) -> str:
    """ "Số liệu đã loại NPP-HCMC-01 (TP.HCM, Kênh truyền thống) do thiếu dữ liệu bán ra ngày
    14–15/11/2026." One faulty source and how the figures read around it."""
    who, when = _who(e), _when(e.days)
    on = say(f" ngày {when}", f" on {when}") if when else ""
    data = _data(e.source)
    if e.rule == "missing_days":
        return say(
            f"Số liệu đã loại {who} do thiếu dữ liệu {data}{on}.",
            f"The figures leave out {who} because its {data} data is missing{on}.",
        )
    if e.rule == "loaded_twice":
        return say(
            f"Dữ liệu {data} của {who}{on} bị nạp hai lần; chỉ tính một bản.",
            f"The {data} data for {who}{on} was loaded twice; one copy is counted.",
        )
    if e.rule == "unknown_code":
        code = e.series.get(e.detail, "")
        what = {
            "sku": say("sản phẩm", "product"),
            "region": say("vùng", "region"),
            "npp_id": say("nhà phân phối", "distributor"),
        }.get(e.detail, e.detail)
        return say(
            f"{who} gửi mã {what} {code} không có trong danh mục{on}; phần này vẫn tính vào "
            f"tổng nhưng không thuộc {what} nào, nên số theo từng {what} có thể thấp hơn thực tế.",
            f"{who} sent the {what} code {code}, which is not in the list,{on}; those rows "
            f"count in totals but under no {what}, so figures per {what} may be low.",
        )
    if e.rule == "unit_mismatch":
        return say(
            f"Sản lượng của {who}{on} đã bị loại do đơn giá nhảy bất thường (nghi ghi theo "
            "thùng, không phải đơn vị); doanh số vẫn giữ.",
            f"Units for {who}{on} are left out because the unit price jumped (units may be "
            "written in cartons); sales value is kept.",
        )
    if "universe" in e.detail:  # two distributors list the same outlets
        return say(
            f"Số điểm bán hoạt động của {who}{on} vượt tổng số điểm bán của vùng (nhà phân "
            "phối trùng địa bàn); chỉ số điểm bán đã bị loại, doanh số vẫn giữ.",
            f"Active outlets for {who}{on} add up to more than the region has (distributors "
            "overlap); outlet figures are left out, sales are kept.",
        )
    return say(
        f"Số liệu đã loại {who}{on} do có giá trị không hợp lệ ({e.detail}).",
        f"The figures leave out {who}{on} because it has impossible values ({e.detail}).",
    )


def sentences(entries: list) -> list[str]:
    """One sentence per problem: a cartons error on several products of one distributor and
    the same days is said once, naming the products."""
    out: dict[str, None] = {}
    merged: dict[tuple, list] = {}
    for e in entries:
        if e.rule == "unit_mismatch" and "sku" in e.series:
            rest = tuple((k, v) for k, v in e.series.items() if k != "sku")
            merged.setdefault((e.source, rest, tuple(e.days)), []).append(e)
        else:
            out[sentence(e)] = None
    for group in merged.values():
        first = group[0]
        skus = ", ".join(_label("sku", e.series["sku"]) for e in group)
        out[sentence(first).replace(_label("sku", first.series["sku"]), skus, 1)] = None
    return list(out)


def moved(asked: date, read: date, why: list) -> str:
    """ "Ngày 14–15/11/2026 thiếu dữ liệu của NPP-HCMC-01 (…), nên số liệu đọc tại ngày
    13/11/2026." A single-day figure read on the latest clean day instead of the one asked."""
    bad = _when([read + timedelta(days=i) for i in range(1, (asked - read).days + 1)])
    who = ", ".join(dict.fromkeys(_who(e) for e in why))
    return say(
        f"Ngày {bad} thiếu dữ liệu của {who}, nên số liệu đọc tại ngày {wording.day(read)}.",
        f"Data from {who} is incomplete on {bad}, so the figure is read on {wording.day(read)}.",
    )


def incomplete(why: list) -> str:
    """ "Không đưa ra số liệu TP.HCM, Kênh truyền thống của kỳ có ngày 14–15/11/2026, vì thiếu
    dữ liệu bán ra của NPP-HCMC-01." A period that lost whole faulty days of a region or
    channel (or a level read on a faulty day) is neither given nor compared."""
    out = []
    for e in why:
        where = ", ".join(_label(k, v) for k, v in e.series.items() if k not in ("npp_id", "sku"))
        when = _when(e.days)
        if e.rule == "missing_days":
            npp = e.series.get("npp_id")
            of = say(f" của {npp}", f" from {npp}") if npp else ""
            why_vi, why_en = (
                f"thiếu dữ liệu {_data(e.source)}{of}",
                f"{_data(e.source)} data{of} is missing",
            )
        elif "universe" in e.detail:
            why_vi = (
                "số điểm bán hoạt động vượt tổng số điểm bán của vùng (nhà phân phối trùng địa bàn)"
            )
            why_en = "active outlets add up to more than the region has (distributors overlap)"
        else:
            why_vi, why_en = (
                f"có giá trị không hợp lệ ({e.detail})",
                f"of impossible values ({e.detail})",
            )
        out.append(
            say(
                f"Không đưa ra số liệu {where} của kỳ có ngày {when}, vì {why_vi}.",
                f"Figures for {where} are not given for a period that includes {when}, because "
                f"{why_en}.",
            )
        )
    return " ".join(dict.fromkeys(out))


def _who(e) -> str:
    """ "NPP-HCMC-01 (TP.HCM, Kênh truyền thống)", "Miền Trung, Kênh truyền thống"."""
    places = [_label(k, v) for k, v in e.series.items() if k not in ("npp_id", "sku")]
    if e.rule == "unit_mismatch" and "sku" in e.series:
        places.append(_label("sku", e.series["sku"]))
    if npp := e.series.get("npp_id"):
        return f"{npp} ({', '.join(places)})" if places else npp
    return ", ".join(places) or say("toàn bộ bảng", "the whole table")


def _label(dim: str, code: str) -> str:
    from app.share.tools import metric_list  # tools imports the Store, which imports this

    member = metric_list()["dimensions"].get(dim, {}).get("members", {}).get(code)
    return wording.label(member) if member else code


def _data(source: str) -> str:
    return {
        "sales_daily": say("bán ra", "sell-out"),
        "sellin_daily": say("nhập hàng", "sell-in"),
    }.get(source, source)


def _when(days: list) -> str:
    """Runs of days: "14–15/11/2026, 18/11/2026" (in English "14–15 Nov 2026")."""
    dated = sorted(d for d in days if isinstance(d, date))
    runs: list[list[date]] = []
    for d in dated:
        if runs and d - runs[-1][-1] == timedelta(days=1):
            runs[-1].append(d)
        else:
            runs.append([d])
    text = [_run(r[0], r[-1]) for r in runs]
    text += [str(d) for d in days if not isinstance(d, date)]
    return ", ".join(text)


def _run(first: date, last: date) -> str:
    """ "14–15/11/2026" (in English "14–15 Nov 2026") for days of one month; else date_span."""
    if first == last:
        return wording.day(first)
    if (first.year, first.month) == (last.year, last.month):
        return f"{say(f'{first:%d}', str(first.day))}–{wording.day(last)}"
    return date_span(first, last)
