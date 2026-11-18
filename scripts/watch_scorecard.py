"""Scorecard of the Watch morning brief against the answer key (data/answer_key).

Replays `build_brief` over past Mondays, matches every incident of the brief to the key with the
helpers of tests/test_watch_incidents.py, prints the scores and the failing weeks, and writes
tests/eval/results/watch_scorecard_<date>.md and .json. Each run date is built twice: with the
3-incident cap lifted ("uncapped") and as shown to users ("capped"). Build logs go to a temp folder.
The engine never reads the key: only this scorer does.

    uv run python scripts/watch_scorecard.py             # the full replay
    uv run python scripts/watch_scorecard.py --limit 3   # the first 3 run dates, timing only

ALL DATA IS SYNTHETIC. The thresholds of config/demo.toml are placeholders: do not tune them to
this scorecard.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from app.share.settings import config  # noqa: E402
from app.share.store import Store  # noqa: E402
from app.watch import brief as brief_module  # noqa: E402
from app.watch.baseline import is_tet_week  # noqa: E402
from app.watch.brief import Brief, build_brief  # noqa: E402

# shortcut: imports helpers from a test module, coupling the script to it; upgrade by moving
# them to a shared module
from tests import test_watch_incidents as wi  # noqa: E402

RESULTS = ROOT / "tests" / "eval" / "results"
FIRST, LAST = date(2025, 4, 7), date(2026, 11, 9)  # compared weeks; the run date is 7 days later
CAPS = {"capped": brief_module.MAX_INCIDENTS, "uncapped": 10**6}
# The key rows that Watch can find: the DETECTED ids of the tests and the business rows still open
# at the end of the data (key column open_at_data_end; Q1, a data fault, is open too: left out).
BUSINESS = [c if isinstance(c, str) else c.values[0] for c in wi.DETECTED] + [
    c
    for c, r in wi.key().items()
    if r["open_at_data_end"] == "1" and r["true_driver"] not in ("pipeline", "data_quality")
]
EXPECTED_CAUSE = {"distribution": "outlets", "rate_of_sale": "per_outlet", "price": "price"}
CLASSES = ("correct", "not clear enough", "wrong")
# Offset 0 is the Tet week itself: build_brief gives no alert there (brief.py, tet_week), so the
# case always passes and is left out of every count.
TET_CASES = [(y, o) for y in (2025, 2026) for o in wi.TET_OFFSETS if o != 0]
TET_SKIPPED = [(y, 0) for y in (2025, 2026)]
CAVEATS = [
    "Quiet weeks exclude only tet, back_to_school and ecom_double_day "
    "(test_watch_incidents.py:349): summer_holiday, list_price_change and promotions weeks can "
    "add false alarms.",
    "The thresholds (config/demo.toml:35-38) are placeholders: do not tune them to the key.",
    "Q4 (overlapping territories) is not scored: no test checks it on the real data (it is only "
    "tested on synthetic data) and the brief has no outlet-count check to score.",
    "Precision leaves out the key rows whose true_driver is data_quality (I04, I12, Q1-Q5), so a "
    "data fault read as a move is not a correct incident. Pipeline rows (I05, I15) stay positive.",
    "Start week rule: a row closed before the data end must start in the week before its run "
    "date (run - 7 days); a row open at the data end (key column open_at_data_end) is read on the "
    "demo run date and must start in the Monday of its start_date; an open row driven by price is "
    "matched among the price incidents with no start_week test (test_watch_incidents.py:161-208).",
    "Wider clean weeks: summer_holiday, list_price_change and promotions weeks are NOT excluded "
    "and key rows are not kept 14 days apart, so false alarms can come from those events. The "
    "definition is wider than the 6-week quiet_cases pool of the tests (and than the quiet "
    "Mondays above). By construction no incident on such a week matches the key, so every "
    "incident shown there counts as false (the share is 100% unless the week has none).",
    "Traps use the uncapped brief, as the tests do; the false-alarm lines use both.",
]


class Replay:
    """The brief of a run date, built once per mode with a fresh log folder; the time of each."""

    def __init__(self, store: Store, cfg: dict, tmp: Path) -> None:
        self.store, self.cfg, self.tmp = store, cfg, tmp
        self.briefs: dict[tuple[str, date], Brief] = {}
        self.secs: dict[str, list[float]] = {"capped": [], "uncapped": []}

    def __call__(self, mode: str, run: date) -> Brief:
        if (mode, run) not in self.briefs:
            log = Path(tempfile.mkdtemp(dir=self.tmp))  # the log counts its lines to make an id
            start = time.perf_counter()
            with patch.object(brief_module, "MAX_INCIDENTS", CAPS[mode]):
                self.briefs[mode, run] = build_brief(self.store, run, self.cfg, log, lang="vi")
            self.secs[mode].append(time.perf_counter() - start)
            print(f"{mode:9} {run} {self.secs[mode][-1]:5.1f}s", file=sys.stderr, flush=True)
        return self.briefs[mode, run]


def quiet_mondays() -> list[date]:
    """All the weeks quiet_cases() picks 6 of: the largest count it accepts is the number of
    eligible weeks (a larger one makes its slice step 0)."""
    for count in range(80, 0, -1):
        try:
            return [p.values[0] for p in wi.quiet_cases(count)]
        except ValueError:
            continue
    return []


def is_open(row: dict) -> bool:
    return row["open_at_data_end"] == "1"


def week_of(code: str) -> tuple[dict, date, date]:
    """(key row, run date of its brief, start_week its incident must have). The key column
    open_at_data_end picks the rule, as the tests do: a row closed before the end of the data is
    read on the Monday after its first full week, start_week = run - 7 days
    (test_watch_incidents.py:161-169); an open row on the demo run date, start_week = the Monday of
    its start_date (test_watch_incidents.py:175-208, test_watch.py:53-66)."""
    row = wi.key()[code]
    if is_open(row):
        return row, config()["watch"]["run_date"], wi.monday(wi.day(row["start_date"]))
    run = wi.run_for(row)
    return row, run, run - timedelta(days=7)


def hits(brief: Brief, code: str, region: str, channel: str) -> list:
    """The incidents of a cell that count as the key row found. An open row driven by price is
    matched among the price incidents, with no start_week test (test_watch_incidents.py:192-195)."""
    row, _, week = week_of(code)
    if is_open(row) and row["true_driver"] == "price":
        return wi.found([i for i in brief.incidents if i.metric == "price"], row, region, channel)
    return [i for i in wi.found(brief.incidents, row, region, channel) if i.start_week == week]


def is_found(brief: Brief, code: str) -> bool:
    row, run, _ = week_of(code)
    return brief.week_start == run - timedelta(days=7) and all(
        hits(brief, code, region, channel) for region, channel in wi.cells(row)
    )


def unplanted(brief: Brief) -> list:
    return [i for i in brief.incidents if not wi.planted(i, brief.week_start)]


def cause_class(inc, driver: str) -> str:
    want = EXPECTED_CAUSE[driver]
    if (driver == "price" and inc.metric == "price") or (inc.cause and inc.cause.main == want):
        return "correct"
    return "not clear enough" if inc.cause is None or not inc.cause.clear else "wrong"


def causes(get: Replay) -> dict[str, Counter]:
    """Per key row, the class of the cause in each cell where the uncapped brief found it (the
    best class when a cell has several incidents)."""
    out: dict[str, Counter] = {}
    for code in BUSINESS:
        row, run, _ = week_of(code)
        brief = get("uncapped", run)
        out[code] = Counter()
        for region, channel in wi.cells(row):
            if found := hits(brief, code, region, channel):
                best = min((cause_class(i, row["true_driver"]) for i in found), key=CLASSES.index)
                out[code][best] += 1
    return out


def precision(get: Replay, mode: str) -> tuple[int, int]:
    """(incidents the key explains, incidents shown) over every brief built, without the key rows
    that are data faults."""
    real = {c: r for c, r in wi.key().items() if r["true_driver"] != "data_quality"}
    briefs = [b for (m, _), b in get.briefs.items() if m == mode]
    with patch.object(wi, "key", lambda: real):  # planted() reads the key of its module
        good = sum(wi.planted(i, b.week_start) for b in briefs for i in b.incidents)
    return good, sum(len(b.incidents) for b in briefs)


def traps(get: Replay, store: Store) -> list[tuple[str, bool]]:
    out = []
    excluded = store.quality_gate().excluded
    for code, (metric, direction) in wi.FALSE_READING.items():
        row = wi.key()[code]
        first, last = wi.day(row["start_date"]), wi.day(row["end_date"])
        window = {first + timedelta(days=k) for k in range((last - first).days + 1)}
        named = any(
            e.source == "sales_daily" and e.series.get("npp_id") == row["npp_id"]
            and window & set(e.days)
            for e in excluded
        )  # fmt: skip
        brief = get("uncapped", wi.run_for(row))
        mistaken = [
            i for region, channel in wi.cells(row) for i in brief.incidents
            if (i.region, i.channel, i.metric, i.direction) == (region, channel, metric, direction)
        ]  # fmt: skip
        out.append((f"{code} data fault excluded, not read as a move", named and not mistaken))
    row = wi.key()["Q2"]
    code = row["planted_effect"].removeprefix("sku_to=")
    after = get("uncapped", wi.day(row["end_date"]) + timedelta(days=1))
    named = any(
        e.rule == "unknown_code" and e.series.get("sku") == code
        and e.series.get("npp_id") == row["npp_id"]
        for e in excluded
    )  # fmt: skip
    out.append(("Q2 unknown code named", named and any(code in s for s in after.data_lines)))
    out.append(
        (
            "Q2 Mekong TT not assessable those weeks",
            any("Mekong TT" in s and "chưa đánh giá được" in s for s in after.data_lines),
        )
    )
    first = wi.monday(wi.day(row["start_date"]))
    drops = [
        i for k in (1, 2, 3) for i in get("uncapped", first + timedelta(weeks=k)).incidents
        if (i.region, i.channel, i.direction) == ("Mekong", "TT", -1) and "RTD-180" in i.skus
    ]  # fmt: skip
    out.append(("Q2 no false RTD-180 drop in Mekong TT", not drops))
    for double_day in wi.DOUBLE_DAYS:
        brief = get("uncapped", wi.monday(double_day) + timedelta(days=7))
        moves = [
            i for i in brief.incidents
            if i.channel == "eCommerce" and (i.metric, i.direction) in {("value", 1), ("price", -1)}
            and not wi.planted(i, brief.week_start)
        ]  # fmt: skip
        recorded = any("eCommerce" in s for s in brief.expected)
        out.append((f"eCommerce double day {double_day} not an alert", not moves and recorded))
    for year, offset in TET_CASES:
        brief = get("uncapped", wi.tet_run(store, year, offset))
        name = f"Tet {year} {wi.TET_OFFSETS[offset]} (week {brief.week_start}) no false alarm"
        out.append((name, not unplanted(brief)))
    return out


def wider_clean_mondays(store: Store, weeks: list[date]) -> list[date]:
    """The compared Mondays whose week overlaps no key row (an open row runs to the data end), is
    not a Tet week (is_tet_week, as the tests) and is 14 days clear of every ecom_double_day."""
    tets = store.tet_dates()
    windows = [
        (wi.day(r["start_date"]), date.max if is_open(r) else wi.day(r["end_date"]))
        for r in wi.key().values()
    ]
    doubles = [
        (wi.day(e["start_date"]), wi.day(e["end_date"] or e["start_date"]))
        for e in wi.events()
        if e["event"] == "ecom_double_day"
    ]
    return [
        w
        for w in weeks
        if not any(s <= w + timedelta(days=6) and w <= e for s, e in windows)
        and not is_tet_week(w, tets)
        and not any(
            s - wi.KEPT_APART <= w + timedelta(days=6) and w <= e + wi.KEPT_APART
            for s, e in doubles
        )
    ]


def pct(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else f"{n}/0"


def score(get: Replay, store: Store, runs: list[date]) -> dict:
    found = {m: {c: is_found(get(m, week_of(c)[1]), c) for c in BUSINESS} for m in CAPS}
    quiet = quiet_mondays()
    alarms = {
        m: {
            "quiet": {str(w): len(unplanted(get(m, w + timedelta(days=7)))) for w in quiet},
            "tet": {
                f"{y}/{o}": len(unplanted(get(m, wi.tet_run(store, y, o)))) 
                for y, o in TET_CASES
            },
        }
        for m in CAPS
    }  # fmt: skip
    detected_ids = [c for c in BUSINESS if not is_open(wi.key()[c])]
    weeks = [r - timedelta(days=7) for r in runs]
    wider = wider_clean_mondays(store, weeks)
    wide = {}
    for m in CAPS:
        false = {str(w): len(unplanted(get(m, w + timedelta(days=7)))) for w in wider}
        shown = sum(len(get(m, w + timedelta(days=7)).incidents) for w in wider)
        wide[m] = {"weeks": false, "incidents": shown, "false_incidents": sum(false.values())}
    six = [p.values[0] for p in wi.quiet_cases()]
    other_week = {}  # the missed rows: any hit in their cells, whatever its start week
    for code in BUSINESS:
        row, run, _ = week_of(code)
        if not found["uncapped"][code]:
            near = [
                i
                for r, c in wi.cells(row)
                for i in wi.found(get("uncapped", run).incidents, row, r, c)
            ]
            other_week[code] = sorted({str(i.start_week) for i in near})
    cause = causes(get)
    trap_list = traps(get, store)
    price_driver = [
        i for i in get("capped", config()["watch"]["run_date"]).incidents
        if (i.region, i.channel) == ("HCMC", "MT")
        and (i.metric == "price" or (i.cause and i.cause.main == "price"))
    ]  # fmt: skip
    check = {
        "I09 not detected (uncapped)": not found["uncapped"]["I09"],
        "every DETECTED id except I09 detected (uncapped)": all(
            found["uncapped"][c] for c in detected_ids if c != "I09"
        ),
        "I16, I17 and I18 detected (uncapped; open rows, test_watch_incidents.py:175-208)": all(
            found["uncapped"][c] for c in ("I16", "I17", "I18")
        ),
        "I18 detected uncapped": found["uncapped"]["I18"],
        "I18 not in the capped top 3 as a price driver": not price_driver,
        f"the {len(wi.TET_ALARMS)} TET_ALARMS cases raise a false alarm (uncapped)": all(
            alarms["uncapped"]["tet"][f"{y}/{o}"] for y, o in wi.TET_ALARMS
        ),
        f"the {len(wi.TET_ALARMS)} TET_ALARMS cases are all scored, none at offset 0": all(
            case in TET_CASES and case[1] != 0 for case in wi.TET_ALARMS
        ),
        f"the {len(wi.QUIET_ALARMS)} QUIET_ALARMS dates raise a false alarm (uncapped)": all(
            alarms["uncapped"]["quiet"].get(str(w), 0) for w in wi.QUIET_ALARMS
        ),
    }  # fmt: skip
    return {
        "compared_weeks": len(runs),
        "run_dates_built": len({r for _, r in get.briefs}),
        "found": found,
        "missed_start_weeks": other_week,
        "alarms": alarms,
        "quiet_eligible": len(quiet),
        "quiet_test_cases": [str(w) for w in six],
        "wider_clean": wide,
        "precision": {m: precision(get, m) for m in CAPS},
        "cause": {c: dict(n) for c, n in cause.items()},
        "traps": trap_list,
        "tet_not_applicable": [f"{y}/{o}" for y, o in TET_SKIPPED],
        "self_check": check,
        "seconds_per_build": {m: sum(s) / len(s) for m, s in get.secs.items() if s},
    }


def pools(res: dict, a: dict) -> list[str]:
    """The three pools of clean weeks: the 6 of the tests, all quiet Mondays, the wider one."""
    six = res["quiet_test_cases"]
    rows = [
        (
            "6 weeks of quiet_cases (the tests)",
            len(six),
            {m: sum(bool(a[m]["quiet"][w]) for w in six) for m in CAPS},
        ),
        (
            "all quiet Mondays (14 days clear of key rows, Tet, school, double days)",
            res["quiet_eligible"],
            {m: sum(bool(v) for v in a[m]["quiet"].values()) for m in CAPS},
        ),
        (
            "wider clean weeks (no key row overlap, not Tet week, 14 days clear of double days)",
            len(res["wider_clean"]["capped"]["weeks"]),
            {m: sum(bool(v) for v in res["wider_clean"][m]["weeks"].values()) for m in CAPS},
        ),
    ]
    return [
        f"| {name} | {n} | {pct(c['capped'], n)} | {pct(c['uncapped'], n)} |" for name, n, c in rows
    ]


def report(res: dict, today: date) -> str:
    f, a = res["found"], res["alarms"]
    n = len(BUSINESS)
    cause_total = Counter()
    for counts in res["cause"].values():
        cause_total.update(counts)
    skipped = [c for c, r in wi.key().items() if r["true_driver"] in ("pipeline", "data_quality")]
    traps_ok = sum(ok for _, ok in res["traps"])
    quiet_n = res["quiet_eligible"]
    near = "; ".join(f"{c} {w or 'no hit'}" for c, w in res["missed_start_weeks"].items())
    found_n = {m: sum(f[m].values()) for m in CAPS}
    missed = [c for c in BUSINESS if not f["uncapped"][c]]
    cut = [c for c in BUSINESS if f["uncapped"][c] and not f["capped"][c]]
    lines = [
        f"# Watch scorecard {today}",
        "",
        "ALL DATA IS SYNTHETIC. Replay of `build_brief` against `data/answer_key/`.",
        f"Compared weeks {FIRST} to {LAST} ({res['compared_weeks']}); run dates built in all: "
        f"{res['run_dates_built']} (the rest: planted and Tet weeks outside the range).",
        "Not replayable run dates: none (every build succeeded).",
        "",
        "## Metrics",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Planted incidents detected (uncapped brief) | {pct(found_n['uncapped'], n)} |",
        f"| Still in the top 3 (capped brief) | {pct(found_n['capped'], n)} |",
    ]
    for m in CAPS:
        q = sum(bool(v) for v in a[m]["quiet"].values())
        t = sum(bool(v) for v in a[m]["tet"].values())
        lines += [
            f"| Clean weeks with at least 1 false alarm (bad: lower is better), {m} | "
            f"{pct(q, quiet_n)} of {quiet_n} eligible quiet Mondays |",
            f"| Tet run cases with at least 1 false alarm (bad: lower is better), {m} | "
            f"{pct(t, len(TET_CASES))} |",
        ]
    for m in CAPS:
        good, shown = res["precision"][m]
        lines.append(
            f"| Precision of incidents shown, {m} (data faults excluded) | {pct(good, shown)} |"
        )
    wide = res["wider_clean"]
    wide_n = len(next(iter(wide.values()))["weeks"])
    for m in CAPS:
        w = wide[m]
        bad = sum(bool(v) for v in w["weeks"].values())
        lines += [
            f"| Wider clean weeks with at least 1 false alarm (bad: lower is better), {m} | "
            f"{pct(bad, wide_n)} of {wide_n} eligible weeks |",
            f"| Wider clean weeks, share of incidents that are false (bad: lower is better), "
            f"{m} | {pct(w['false_incidents'], w['incidents'])} |",
        ]
    total = sum(cause_total.values())
    lines += [
        f"| Cause correct, of matched incidents | {pct(cause_total['correct'], total)} |",
        f"| Cause not clear enough | {pct(cause_total['not clear enough'], total)} |",
        f"| Cause wrong | {pct(cause_total['wrong'], total)} |",
        f"| Traps passed (uncapped) | {pct(traps_ok, len(res['traps']))} |",
        "",
        "## Failing weeks",
        "",
        f"- Not detected (uncapped): {', '.join(missed) or 'none'}",
        "- Start weeks of the hits of the missed rows (need start_week = run date - 7 days; for a "
        "row open at the data end, the Monday of its start_date): "
        + (near or "none"),
        f"- Detected but out of the capped top 3: {', '.join(cut) or 'none'}",
        "- Quiet weeks with a false alarm (capped, number of unplanted incidents): "
        + (", ".join(f"{w} ({v})" for w, v in a["capped"]["quiet"].items() if v) or "none"),
        "- Tet cases with a false alarm (capped, year/offset): "
        + (", ".join(f"{k} ({v})" for k, v in a["capped"]["tet"].items() if v) or "none"),
        "",
        "## Clean weeks side by side (weeks with at least 1 false alarm)",
        "",
        "| Pool | Eligible weeks | capped | uncapped |",
        "|---|---|---|---|",
        *pools(res, a),
        "",
        "- Wider clean weeks with a false alarm (capped, number of unplanted incidents): "
        + (", ".join(f"{k} ({v})" for k, v in wide["capped"]["weeks"].items() if v) or "none"),
        "",
        "## Cause by planted incident (matched cells)",
        "",
        "| Key row | correct | not clear enough | wrong |",
        "|---|---|---|---|",
        *(f"| {c} | " + " | ".join(str(k.get(x, 0)) for x in CLASSES) + " |"
          for c, k in res["cause"].items()),
        "",
        f"Skipped (drivers pipeline or data_quality, not a cause Watch splits): {len(skipped)} key "
        f"rows ({', '.join(skipped)}); none of them is among the {n} rows above.",
        "",
        "## Traps",
        "",
        *(f"- {'PASS' if ok else 'FAIL'}: {name}" for name, ok in res["traps"]),
        f"- NOT APPLICABLE: Tet week itself (offset 0, {len(res['tet_not_applicable'])} cases: "
        f"{', '.join(res['tet_not_applicable'])}): Watch gives no alerts in a Tet week by design, "
        "so the cases are left out of the counts",
        "- NOT SCORED: Q4 (see caveats)",
        "",
        "## Self-check against the existing xfail tests",
        "",
        *(f"- {'ok' if ok else 'DISAGREES'}: {name}" for name, ok in res["self_check"].items()),
    ]  # fmt: skip
    if not all(res["self_check"].values()):
        lines += ["", "**SELF-CHECK DISAGREES with the xfail tests: the numbers above were not "
                  "adjusted. Read this before trusting them.**"]  # fmt: skip
    secs = res["seconds_per_build"]
    lines += ["", "## Caveats", "", *(f"- {c}" for c in CAVEATS), "", "## Timing", ""]
    lines += [f"- {m}: {s:.1f} s per build_brief call" for m, s in secs.items()]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    limit = None
    if "--limit" in argv:
        value = argv[argv.index("--limit") + 1 :][:1]
        if not value or not value[0].isdecimal() or int(value[0]) < 1:
            print("--limit needs a whole number of run dates, 1 or more", file=sys.stderr)
            return 2
        limit = int(value[0])
    weeks = [FIRST + timedelta(weeks=k) for k in range((LAST - FIRST).days // 7 + 1)]
    runs = [w + timedelta(days=7) for w in weeks]
    today = date.today()
    with tempfile.TemporaryDirectory(prefix=f"watch-scorecard-{today}-") as tmp:
        get = Replay(Store(), config()["watch"], Path(tmp))
        if limit:
            for run in runs[:limit]:
                get("capped", run)
                get("uncapped", run)
            for mode, secs in get.secs.items():
                print(f"{mode}: {sum(secs) / len(secs):.1f} s per build_brief call ({len(secs)})")
            return 0
        for run in runs:
            get("capped", run)
            get("uncapped", run)
        res = score(get, get.store, runs)
    text = report(res, today)
    print(text)
    RESULTS.mkdir(parents=True, exist_ok=True)
    stem = RESULTS / f"watch_scorecard_{today}"
    stem.with_suffix(".md").write_text(text, encoding="utf-8")
    stem.with_suffix(".json").write_text(
        json.dumps(res, default=str, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return 0 if all(res["self_check"].values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
