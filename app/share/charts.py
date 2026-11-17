"""Chart rules (work item C5). A chart is data, not a picture: Python picks the type by
rule and the interface only draws it (API contract, "Chart").

- A single figure gives `number`.
- One category axis (one row per member) gives `bar_h`, largest first.
- A time axis (one row per period: month or week) gives `line`, oldest first.
- A cause split gives `waterfall` (start, steps, end = start + steps).
"""

from __future__ import annotations


def series(name: str, values: list, role: str) -> dict:
    return {"name": name, "values": values, "role": role}


def number(title: str, unit: str, value, deviation_pct) -> dict:
    return {
        "type": "number",
        "title": title,
        "unit": unit,
        "value": value,
        "deviation_pct": deviation_pct,
    }


def bar_h(
    title: str, unit: str, bars: list[tuple[str, object, object]], now: str, before: str | None
) -> dict:
    """`bars` are (label, value now, value before). Sorted largest first; a missing value
    (None) goes last. Without a comparison there is no baseline series."""
    bars = sorted(bars, key=lambda b: (b[1] is None, -(b[1] or 0)))
    out = [series(now, [b[1] for b in bars], "actual")]
    if before is not None:
        out.append(series(before, [b[2] for b in bars], "baseline"))
    return {
        "type": "bar_h",
        "title": title,
        "unit": unit,
        "categories": [b[0] for b in bars],
        "series": out,
    }


def line(
    title: str, unit: str, points: list[tuple[str, object, object]], now: str, before: str | None
) -> dict:
    """`points` are (label, value now, value before), in time order, kept as given. The
    comparison (the same month a year back, or the month before) is the baseline series."""
    out = [series(now, [p[1] for p in points], "actual")]
    if before is not None:
        out.append(series(before, [p[2] for p in points], "baseline"))
    return {
        "type": "line",
        "title": title,
        "unit": unit,
        "categories": [p[0] for p in points],
        "series": out,
    }


def waterfall(
    title: str,
    unit: str,
    start_label: str,
    start,
    steps: list[tuple[str, object]],
    end_label: str,
    total: str,
    delta: str,
) -> dict:
    """`steps` are (label, change), kept as given. The end bar is start + the changes."""
    changes = [c for _, c in steps]
    gap = [None] * len(steps)
    return {
        "type": "waterfall",
        "title": title,
        "unit": unit,
        "categories": [start_label, *[label for label, _ in steps], end_label],
        "series": [
            series(total, [start, *gap, start + sum(changes)], "total"),
            series(delta, [None, *changes, None], "delta"),
        ],
    }
