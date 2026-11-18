# Watch scorecard 2026-11-19

ALL DATA IS SYNTHETIC. Replay of `build_brief` against `data/answer_key/`.
Compared weeks 2025-04-07 to 2026-11-09 (84); run dates built in all: 88 (the rest: planted and Tet weeks outside the range).
Not replayable run dates: none (every build succeeded).

## Metrics

| Metric | Result |
|---|---|
| Planted incidents detected (uncapped brief) | 12/13 (92%) |
| Still in the top 3 (capped brief) | 8/13 (62%) |
| Clean weeks with at least 1 false alarm (bad: lower is better), capped | 6/6 (100%) of 6 eligible quiet Mondays |
| Tet run cases with at least 1 false alarm (bad: lower is better), capped | 5/6 (83%) |
| Clean weeks with at least 1 false alarm (bad: lower is better), uncapped | 6/6 (100%) of 6 eligible quiet Mondays |
| Tet run cases with at least 1 false alarm (bad: lower is better), uncapped | 5/6 (83%) |
| Precision of incidents shown, capped (data faults excluded) | 35/252 (14%) |
| Precision of incidents shown, uncapped (data faults excluded) | 49/782 (6%) |
| Wider clean weeks with at least 1 false alarm (bad: lower is better), capped | 27/27 (100%) of 27 eligible weeks |
| Wider clean weeks, share of incidents that are false (bad: lower is better), capped | 81/81 (100%) |
| Wider clean weeks with at least 1 false alarm (bad: lower is better), uncapped | 27/27 (100%) of 27 eligible weeks |
| Wider clean weeks, share of incidents that are false (bad: lower is better), uncapped | 288/288 (100%) |
| Cause correct, of matched incidents | 11/21 (52%) |
| Cause not clear enough | 10/21 (48%) |
| Cause wrong | 0/21 (0%) |
| Traps passed (uncapped) | 11/16 (69%) |

## Failing weeks

- Not detected (uncapped): I09
- Start weeks of the hits of the missed rows (need start_week = run date - 7 days; for a row open at the data end, the Monday of its start_date): I09 no hit
- Detected but out of the capped top 3: I03, I07, I14, I18
- Quiet weeks with a false alarm (capped, number of unplanted incidents): 2025-04-07 (3), 2025-04-14 (3), 2025-06-09 (3), 2025-06-16 (3), 2025-07-28 (3), 2025-12-29 (3)
- Tet cases with a false alarm (capped, year/offset): 2025/-1 (3), 2025/2 (3), 2026/-1 (3), 2026/1 (2), 2026/2 (3)

## Clean weeks side by side (weeks with at least 1 false alarm)

| Pool | Eligible weeks | capped | uncapped |
|---|---|---|---|
| 6 weeks of quiet_cases (the tests) | 6 | 6/6 (100%) | 6/6 (100%) |
| all quiet Mondays (14 days clear of key rows, Tet, school, double days) | 6 | 6/6 (100%) | 6/6 (100%) |
| wider clean weeks (no key row overlap, not Tet week, 14 days clear of double days) | 27 | 27/27 (100%) | 27/27 (100%) |

- Wider clean weeks with a false alarm (capped, number of unplanted incidents): 2025-04-07 (3), 2025-04-14 (3), 2025-04-21 (3), 2025-04-28 (3), 2025-05-26 (3), 2025-06-02 (3), 2025-06-09 (3), 2025-06-16 (3), 2025-06-23 (3), 2025-06-30 (3), 2025-07-14 (3), 2025-07-21 (3), 2025-07-28 (3), 2025-08-04 (3), 2025-08-11 (3), 2025-12-29 (3), 2026-01-05 (3), 2026-01-12 (3), 2026-01-19 (3), 2026-01-26 (3), 2026-02-02 (3), 2026-02-09 (3), 2026-03-16 (3), 2026-04-06 (3), 2026-05-04 (3), 2026-06-29 (3), 2026-07-06 (3)

## Cause by planted incident (matched cells)

| Key row | correct | not clear enough | wrong |
|---|---|---|---|
| I01 | 0 | 1 | 0 |
| I02 | 0 | 1 | 0 |
| I03 | 6 | 0 | 0 |
| I06 | 1 | 0 | 0 |
| I07 | 1 | 3 | 0 |
| I08 | 0 | 1 | 0 |
| I09 | 0 | 0 | 0 |
| I10 | 1 | 0 | 0 |
| I11 | 0 | 1 | 0 |
| I14 | 0 | 2 | 0 |
| I16 | 1 | 0 | 0 |
| I17 | 0 | 1 | 0 |
| I18 | 1 | 0 | 0 |

Skipped (drivers pipeline or data_quality, not a cause Watch splits): 9 key rows (I04, I05, I12, I15, Q1, Q2, Q3, Q4, Q5); none of them is among the 13 rows above.

## Traps

- PASS: Q1 data fault excluded, not read as a move
- PASS: Q3 data fault excluded, not read as a move
- PASS: Q5 data fault excluded, not read as a move
- PASS: Q2 unknown code named
- PASS: Q2 Mekong TT not assessable those weeks
- PASS: Q2 no false RTD-180 drop in Mekong TT
- PASS: eCommerce double day 2025-10-10 not an alert
- PASS: eCommerce double day 2025-11-11 not an alert
- PASS: eCommerce double day 2026-10-10 not an alert
- PASS: eCommerce double day 2026-11-11 not an alert
- FAIL: Tet 2025 build-up (week 2025-01-20) no false alarm
- PASS: Tet 2025 recovery1 (week 2025-02-10) no false alarm
- FAIL: Tet 2025 recovery2 (week 2025-02-17) no false alarm
- FAIL: Tet 2026 build-up (week 2026-02-09) no false alarm
- FAIL: Tet 2026 recovery1 (week 2026-03-02) no false alarm
- FAIL: Tet 2026 recovery2 (week 2026-03-09) no false alarm
- NOT APPLICABLE: Tet week itself (offset 0, 2 cases: 2025/0, 2026/0): Watch gives no alerts in a Tet week by design, so the cases are left out of the counts
- NOT SCORED: Q4 (see caveats)

## Self-check against the existing xfail tests

- ok: I09 not detected (uncapped)
- ok: every DETECTED id except I09 detected (uncapped)
- ok: I16, I17 and I18 detected (uncapped; open rows, test_watch_incidents.py:175-208)
- ok: I18 detected uncapped
- ok: I18 not in the capped top 3 as a price driver
- ok: the 5 TET_ALARMS cases raise a false alarm (uncapped)
- ok: the 5 TET_ALARMS cases are all scored, none at offset 0
- ok: the 6 QUIET_ALARMS dates raise a false alarm (uncapped)

## Caveats

- Quiet weeks exclude only tet, back_to_school and ecom_double_day (test_watch_incidents.py:349): summer_holiday, list_price_change and promotions weeks can add false alarms.
- The thresholds (config/demo.toml:35-38) are placeholders: do not tune them to the key.
- Q4 (overlapping territories) is not scored: no test checks it on the real data (it is only tested on synthetic data) and the brief has no outlet-count check to score.
- Precision leaves out the key rows whose true_driver is data_quality (I04, I12, Q1-Q5), so a data fault read as a move is not a correct incident. Pipeline rows (I05, I15) stay positive.
- Start week rule: a row closed before the data end must start in the week before its run date (run - 7 days); a row open at the data end (key column open_at_data_end) is read on the demo run date and must start in the Monday of its start_date; an open row driven by price is matched among the price incidents with no start_week test (test_watch_incidents.py:161-208).
- Wider clean weeks: summer_holiday, list_price_change and promotions weeks are NOT excluded and key rows are not kept 14 days apart, so false alarms can come from those events. The definition is wider than the 6-week quiet_cases pool of the tests (and than the quiet Mondays above). By construction no incident on such a week matches the key, so every incident shown there counts as false (the share is 100% unless the week has none).
- Traps use the uncapped brief, as the tests do; the false-alarm lines use both.

## Timing

- capped: 3.7 s per build_brief call
- uncapped: 3.7 s per build_brief call
