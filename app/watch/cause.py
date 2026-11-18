"""Cause split for a change in sales: buying outlets, units per buying outlet or net price.

Sales = buying outlets x units per buying outlet x net value per unit (tu-dien-chi-so.md, 2.5).
Signature follows docs/adr/0006-shared-cause-split.md so Ask can share it later.
"""

from dataclasses import dataclass
from math import log

from app.share.wording import say


def _actions() -> dict:
    """Approved action and recipient per cause (tu-dien-chi-so.md, section 4), in the current
    language."""
    return {
        # + where: brief.py names it
        "outlets": (
            say("Kiểm tra tồn kho và giao hàng", "Check stock and delivery"),
            say("RSM/ASM vùng", "Regional RSM/ASM"),
        ),
        "per_outlet": (
            say(
                "Kiểm tra khuyến mãi đối thủ, giá bán tại điểm bán",
                "Check competitor promotions and shelf prices at outlets",
            ),
            "ASM, brand team",
        ),
        "price": (
            say(
                "Kiểm tra giá niêm yết, mức chiết khấu và khuyến mãi đang chạy",
                "Check list price, discount level and running promotions",
            ),
            "ASM, brand team",
        ),
    }


_SHARE_EPS = 1e-9  # a factor that is exactly 1 in theory can show a share of -1e-17 from rounding


@dataclass(frozen=True)
class CauseSplit:
    outlets_share: float  # the three shares sum to 1, or are all 0 when sales did not change
    per_outlet_share: float  # units per buying outlet
    main: str | None  # "outlets" | "per_outlet" | "price"; None when not clear
    clear: bool  # no share is negative and the largest is >= clear_share
    action: str | None
    recipient: str | None
    price_share: float = 0.0  # net value per unit


def _unclear(shares: tuple[float, float, float]) -> CauseSplit:
    return CauseSplit(*shares[:2], None, False, None, None, shares[2])


def explain_change(
    metric: str,
    current: dict,
    baseline: dict,
    filters: dict | None = None,  # filters, by: in the ADR 0006 signature, unused for now
    by: str | None = None,
    *,
    clear_share: float = 0.6,
) -> CauseSplit | None:
    if metric != "net_value_vnd":
        raise ValueError(f"unsupported metric: {metric!r}")
    # LMDI: share_i = L x ln(x1_i / x0_i) / (V1 - V0) with L = (V1 - V0) / ln(V1 / V0), so L
    # cancels and share_i = ln(x1_i / x0_i) / ln(V1 / V0); the three shares sum to 1.
    v1, o1, u1 = current["net_value_vnd"], current["buying_outlets"], current["units"]
    v0, o0, u0 = baseline["net_value_vnd"], baseline["buying_outlets"], baseline["units"]
    if min(v1, o1, u1, v0, o0, u0) <= 0:
        return None  # ADR 0006: a zero or negative value has no log, the split is not computable
    total = log(v1 / v0)
    if abs(total) < 1e-9:
        # shortcut: no change in sales has no split; upgrade if a flat total must show its factors
        return _unclear((0.0, 0.0, 0.0))
    shares = tuple(log(a) / total for a in (o1 / o0, (u1 / o1) / (u0 / o0), (v1 / u1) / (v0 / u0)))
    names = ("outlets", "per_outlet", "price")
    lead = max(range(3), key=lambda i: shares[i])
    if min(shares) < -_SHARE_EPS or shares[lead] < clear_share:
        return _unclear(shares)
    action, recipient = _actions()[names[lead]]
    return CauseSplit(*shares[:2], names[lead], True, action, recipient, shares[2])
