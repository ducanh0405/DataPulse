"""Audit log (work item A4): one JSON record per line in logs/, per ADR 0004.

Each record has the shape of an item in `GET /logs` (API contract, "Log list"): log_id,
time, type, content, params, result, passed_gate. The gate (A5) will call `write` too;
until it exists, Ask writes its own records here.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent.parent
LOG_DIR = ROOT / "logs"
TZ = ZoneInfo("Asia/Ho_Chi_Minh")
PREFIX = {
    "answer": "A",
    "refusal": "A",
    "alert": "W",
    "weak_signal": "W",
    "brief": "B",
    "data_error": "E",
}


def now() -> datetime:
    return datetime.now(TZ)


def new_id(kind: str, log_dir: Path = LOG_DIR) -> str:
    """ "A-20261116-0007": prefix, day, and the next number in that day's file."""
    day = now()
    path = _file(day, log_dir)
    count = sum(1 for _ in path.open(encoding="utf-8")) if path.exists() else 0
    return f"{PREFIX[kind]}-{day:%Y%m%d}-{count + 1:04d}"


def write(record: dict, log_dir: Path = LOG_DIR) -> None:
    """Append one record. `record` must already hold log_id and type."""
    when = now()
    record = {"time": when.isoformat(timespec="seconds"), **record}
    log_dir.mkdir(parents=True, exist_ok=True)
    with _file(when, log_dir).open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def read(log_dir: Path = LOG_DIR) -> list[dict]:
    """Every record, oldest first."""
    out = []
    for path in sorted(log_dir.glob("*.jsonl")):
        with path.open(encoding="utf-8") as f:
            out += [json.loads(line) for line in f if line.strip()]
    return out


def _file(day: datetime, log_dir: Path) -> Path:
    return log_dir / f"{day:%Y-%m-%d}.jsonl"
