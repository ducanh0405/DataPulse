"""Cause split for a change in sales: lost outlets or lower sales per buying outlet.

Sales = buying outlets x sales per buying outlet (tu-dien-chi-so.md, 2.5).
Signature follows docs/adr/0006-shared-cause-split.md so Ask can share it later.
"""

from dataclasses import dataclass
from math import log

# Approved action and recipient per cause (tu-dien-chi-so.md, section 4).
_ACTIONS = {
    "outlets": ("Kiểm tra tồn kho và giao hàng của NPP đó", "RSM/ASM vùng"),
    "per_outlet": ("Kiểm tra khuyến mãi đối thủ, giá bán tại điểm bán", "ASM, brand team"),
}


@dataclass(frozen=True)
class CauseSplit:
    outlets_share: float  # outlets_share + per_outlet_share == 1
    per_outlet_share: float
    main: str  # "outlets" | "per_outlet"
    clear: bool  # main factor's share >= clear_share
    action: str
    recipient: str


def explain_change(
    metric: str,
    current: dict,
    baseline: dict,
    filters: dict | None = None,  # filters, by: in the ADR 0006 signature, unused for now
    by: str | None = None,
    *,
    clear_share: float = 0.6,
) -> CauseSplit:
    if metric != "net_value_vnd":
        raise ValueError(f"unsupported metric: {metric!r}")
    v1, o1 = current["net_value_vnd"], current["buying_outlets"]
    v0, o0 = baseline["net_value_vnd"], baseline["buying_outlets"]
    if min(v1, o1, v0, o0) <= 0:
        raise ValueError("net_value_vnd and buying_outlets must be > 0")

    total = log(v1 / v0)
    if abs(total) < 1e-9:
        outlets_share = 0.5
        main, clear = "per_outlet", False
    else:
        outlets_share = log(o1 / o0) / total
        # Shares sum to 1, so the larger one is at least 0.5; a tie goes to per_outlet.
        main = "outlets" if outlets_share > 0.5 else "per_outlet"
        clear = max(outlets_share, 1 - outlets_share) >= clear_share
    action, recipient = _ACTIONS[main]
    return CauseSplit(outlets_share, 1 - outlets_share, main, clear, action, recipient)
