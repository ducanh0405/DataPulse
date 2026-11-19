# 0009. Issue file format (resolves D7)

Status: accepted, 18/11/2026. Decided by Đức Anh, 18/11/2026.

## Context
The morning check (B6) has to write one issue file per run day, and two other pieces read it: the brief on screen (B10) and the "why did it change?" answer in Ask (C2). D7 left the format open, so neither side could be designed against it. The brief code already holds everything the file needs: `Incident` and `Brief` in `app/watch/brief.py`. `GET /brief?date=` in `docs/api-docs/api-contract.md` already shows the same content as a response.

## Decision
One JSON file per run day, with the same shape as the response of `GET /brief` in `docs/api-docs/api-contract.md`. No new format.

The file is not kept between runs as state. The status "open since week X" is computed from the data on each run (`scripts/dac-ta-ban-tin-sang.md`, section 3.6).

An issue is an `Incident` in `app/watch/brief.py`. Field mapping:

| Wanted | In the file |
|---|---|
| Issue id | `log_id` (`W-YYYYMMDD-NNNN`) |
| Metric, scope | `metric`, `region`, `channel`, `skus`. `skus` is a list, so one incident can cover several SKUs (e.g. I17) |
| Period | `week_start`, `week_end`, and `start_week` for "open since" |
| Size of the move | `change_pct` |
| Money at stake | `gap_vnd`: one week's gap, summed over the SKUs of the incident. It is not multiplied by days open (TRACKBOARD B6). This supersedes the old "gap × days" wording in `scripts/dac-ta-ban-tin-sang.md` (section 3.5, "× số ngày"); the spec was updated on 18/11/2026 |
| Cause split | `CauseSplit` (`outlets_share`, `per_outlet_share`, `price_share`, `main`, `clear`); `null` is allowed, as for price incidents |
| Evidence | actual and baseline values per baseline (`yoy`, `l4w`, `seasonal`), and the evidence CSV |
| Confidence | which baselines agree out of 3 (`agreed`); no new score |
| Suggested action | `action` and `recipient`; `null` when the cause is not clear |
| Source rows | the evidence CSV |

Also in the file: a list of "recorded, not alerted" lines (moves matched to a promotion), and the weak-signal count with its log ids.

This answers the open questions in `docs/api-docs/api-contract.md` ("Open questions", the first three items): `cause` is structured and may be `null`; `skus` is a list; the lines for recorded promotion matches and for open-since are included. That file is not edited by this decision.

## Not covered
- The code that writes the file: B6, a separate step.
- Schemas for the file.
- Where the file is stored: to be set when B6 is built.

## Alternatives considered
- A separate issue-file format next to the API response: two shapes for the same content, which can drift apart.
- Storing issue status between runs: needs state to keep correct; the status is cheap to recompute from the data, and the script already does it so.

## Consequences
- C2, B10 and B11 can be designed against a fixed shape.
- B6 still has to write the file. (Outdated, see the amendment of 19/11/2026: the writer exists.)

## Amendment, 19/11/2026
Field names follow ADR 0010 and the contract:
- The cause is two fields: `cause`, the display sentence (string or `null`), and `cause_split`, the object (`main`, `clear`, `outlets_share`, `per_outlet_share`, `price_share`, or `null`). The mapping table above, "Cause split: `CauseSplit`...", now means `cause_split`.
- A scope has `sku` (a string, `null` when the alert covers several SKUs) and `skus` (the list).
- New per-alert fields: `baseline_items`, `charts.trend` and `charts.breakdown`; the definitions are in ADR 0010 (A to C).
- The writer exists (`app/watch/issues.py`), so the Consequences line "B6 still has to write the file" is outdated. The history above is left as written.
- Code note: when this amendment was written, `app/watch/issues.py` still wrote the `cause` object and `skus` only (no `sku`, no `cause_split`); the writer has to follow these names.
