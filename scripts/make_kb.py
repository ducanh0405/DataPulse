"""Write the generated company documents in kb/ (work item C7).

    uv run python scripts/make_kb.py

Writes kb/lich-khuyen-mai-2026.md from data/raw/promotions.csv, so the promotion calendar
always matches the promotions in the data. Names of regions, channels and products come
from app/metrics.yaml. The other documents in kb/ are written by hand.

ALL DATA IS SYNTHETIC. The documents are fictional, made for the demo.
"""

from __future__ import annotations

import csv
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.share.tools import metric_list  # noqa: E402

PROMOTIONS = ROOT / "data" / "raw" / "promotions.csv"
CALENDAR = ROOT / "kb" / "lich-khuyen-mai-2026.md"
YEAR = 2026
HEADER = "TÀI LIỆU GIẢ LẬP CHO DEMO"
MECHANICS = {
    "price_off": "Giảm giá trực tiếp",
    "buy_x_get_y": "Mua kèm tặng (quy ra mức giảm)",
    "double_day": "Ngày đôi trên sàn",
}


def main() -> int:
    rows = [r for r in _read(PROMOTIONS) if r["end_date"] >= f"{YEAR}-01-01"]
    CALENDAR.write_text(calendar(rows), encoding="utf-8")
    print(f"{len(rows)} promotions -> {CALENDAR.relative_to(ROOT)}")
    return 0


def _read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def calendar(rows: list[dict]) -> str:
    """The calendar as Markdown: one section per month a promotion starts in."""
    last_end = max(r["end_date"] for r in rows)
    lines = [
        HEADER,
        "",
        f"# Lịch khuyến mãi Milo {YEAR}",
        "",
        "Tài liệu giả lập, không phải lịch của Nestlé. Khớp với bảng `promotions.csv` của dữ "
        'liệu mô phỏng. Mức giảm là phần trăm trên giá bán; với "mua kèm tặng" là mức giảm '
        "quy đổi.",
        "",
        f"Lịch ghi các chương trình đến hết ngày {_d(last_end)}. Sau ngày đó chưa có chương "
        "trình nào trong lịch.",
        "",
    ]
    by_month: dict[str, list[dict]] = {}
    for r in sorted(rows, key=lambda r: (r["start_date"], r["promo_id"])):
        by_month.setdefault(r["start_date"][:7], []).append(r)
    for key, items in by_month.items():
        y, m = map(int, key.split("-"))
        lines += [
            f"## Tháng {m}/{y}",
            "",
            "| Mã | Từ ngày | Đến ngày | Kênh | Vùng | Sản phẩm | Cách khuyến mãi | Mức giảm |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for r in items:
            lines.append(
                f"| {r['promo_id']} | {_d(r['start_date'])} | {_d(r['end_date'])} "
                f"| {_label('channel', r['channel'])} | {_regions(r['regions'])} "
                f"| {_skus(r['skus'])} | {MECHANICS[r['mechanic']]} | {r['depth_pct']}% |"
            )
        lines.append("")
    return "\n".join(lines)


def _d(iso: str) -> str:
    return f"{date.fromisoformat(iso):%d/%m/%Y}"


def _label(dim: str, code: str) -> str:
    return metric_list()["dimensions"][dim]["members"][code]["label"]["vi"]


def _regions(value: str) -> str:
    codes = value.split("|")
    if set(codes) == set(metric_list()["dimensions"]["region"]["members"]):
        return "Toàn quốc"
    return ", ".join(_label("region", c) for c in codes)


def _skus(value: str) -> str:
    codes = value.split("|")
    members = metric_list()["dimensions"]["sku"]["members"]
    if set(codes) == set(members):
        return "Tất cả sản phẩm"
    for segment, name in (("RTD", "Sữa uống liền"), ("Powder", "Sữa bột")):
        group = {k for k, m in members.items() if m["segment"] == segment}
        if set(codes) == group:
            return f"{name} ({len(group)} sản phẩm)"
    return ", ".join(_label("sku", c) for c in codes)


if __name__ == "__main__":
    sys.exit(main())
