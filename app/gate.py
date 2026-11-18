"""Confidence gate (ADR 0002) and the promotion check. The audit log is not written here: Watch
(app/watch/brief.py) and Ask write it through app/share/audit.py."""

from __future__ import annotations

from datetime import date


def gate(directions: list[int], lam: int = 2) -> int:
    """Return +1 or -1 when at least `lam` baselines point that way, else 0 (no alert)."""
    for sign in (1, -1):
        if directions.count(sign) >= lam:
            return sign
    return 0


# {(region, channel, sku): [(start, end), ...]} of the planned promotions
Promotions = dict[tuple[str, str, str], list[tuple[date, date]]]

# The direction a promotion explains, per watched metric: sales go up, net price goes down.
EXPECTED = {"value": 1, "price": -1}


def load_promotions(store) -> Promotions:
    """The promotion calendar, one entry per region, channel and SKU it covers. Load it once."""
    rows = store.aggregate(
        "promotions",
        [],
        group_by=["promo_id", "channel", "regions", "skus", "start_date", "end_date"],
    )
    out: Promotions = {}
    for r in rows:
        for region in r["regions"].split("|"):
            for sku in r["skus"].split("|"):
                out.setdefault((region, r["channel"], sku), []).append(
                    (r["start_date"], r["end_date"])
                )
    return out


def promo_overlaps(
    promos: Promotions, region: str, channel: str, sku: str, start: date, end: date
) -> bool:
    """True when a promotion for this region, channel and SKU overlaps start..end."""
    return any(s <= end and e >= start for s, e in promos.get((region, channel, sku), ()))


def promo_expected(
    promos: Promotions,
    metric: str,
    direction: int,
    region: str,
    channel: str,
    sku: str,
    week_start: date,
    week_end: date,
) -> bool:
    """True when a promotion explains the move: a value rise (+1) or a net price drop (-1)."""
    return direction == EXPECTED.get(metric) and promo_overlaps(
        promos, region, channel, sku, week_start, week_end
    )
