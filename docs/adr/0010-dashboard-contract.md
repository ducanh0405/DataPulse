# 0010. Contract additions so the dashboard can show every wireframe screen

Status: accepted, 19/11/2026. Decided by Đức Anh, 19/11/2026.

## Context
The wireframes (`dashboard/wireframes_EN/`, screens 00 to 07) need fields the contract in `docs/api-docs/api-contract.md` did not have: the 12-week chart and the three-baseline table of the alert detail, a waterfall that says where the change comes from, a region filter and a big number for the phone, a way to carry an alert into Ask and to send back edited "understood" chips. At the same time the code and the contract had drifted: the issue file (`app/watch/issues.py`) holds `skus` and a `cause` object, while the contract has a single `sku` and a `cause` string; ADRs 0007 and 0008 were still proposals although Ask already returns some of their fields. The contract also did not say which endpoints are built. None exists as a route: `app/api.py` and `app/schemas.py` are not on disk.

## Decision
Stay inside v1 (ADR 0003): every change below is a new optional field or parameter.

1. **AlertSummary.** `sku` stays (a string, `null` when the alert covers several SKUs) and `skus` (a list) is added. `cause` stays the display sentence (string or null) and `cause_split` (object or null: `main`, `clear`, `outlets_share`, `per_outlet_share`, `price_share`) is added. The issue file uses the same names (amendment to ADR 0009).
2. **`GET /brief`** gets an optional `region` query parameter. It is a filter only, for the phone, where an RSM or ASM sees their own region. The computation is the same.
3. **AskRequest** gets optional `alert_id` (a follow-up from an alert card) and optional `form` (the "understood" parameters after the user edited the chips, same shape as `understood`).
4. **Answer** gets optional `headline` (`value`, `unit`, `deviation_pct`) for the phone: the big number next to the small chart.
5. **ADR 0007 is accepted in part:** item 1 (`refusal.kind`) and item 7 (`clarify`), which the code already returns. Its other items stay proposed. **ADR 0008 is accepted** (`lang` on the Answer). Both are in the contract now.
6. **`checked` and `status: insufficient_evidence`** stay in the contract, marked "not built yet".

Alert detail, as the issue file writes it:

- **A. `charts.trend`.** 12 weeks ending at the alert week. Series `actual` and one `baseline`: for each week the mean of the baselines available that week, summed over the alert's SKUs. Categories are ISO weeks, `YYYY-Www`; unit `VND`. On the last point the baseline equals the card's baseline only when every available baseline agreed.
- **B. `baseline_items`.** `yoy`, `l4w`, `seasonal`. `expected` is that baseline summed over the SKUs (`null` if it is missing for a SKU); `actual` is the alert's actual; `deviation_pct` is in percent units (`null` when `expected` is `null` or 0); `agrees` is `true` only if that baseline agreed for every SKU. So the table can show fewer agreeing baselines than `baselines.agree` on the card, which counts a baseline that agreed for at least one SKU.
- **C. `charts.breakdown`.** A waterfall. The start bar is the clean 4-week level used by the cause split (label "Mức nền 4 tuần" / "4-week level"), not the card's baseline. One step for the top member (the distributor code, or the SKU code when the alert's rows have no distributor), one "others" step (omitted when there is no other member), and the end bar is `actual`. The steps add up exactly. `null` for price alerts, or when the reference level is missing. Members are read with the same exclusions as the rest of Watch.

## Alternatives considered
- A v2 that renames `sku` to `skus` and `cause` to an object: the cleaner shape, but it breaks every client for two fields that can live side by side.
- Starting the waterfall at the card's baseline: the baseline is a mean of whole-series baselines, and splitting it by distributor would need a baseline per distributor that the data does not give. It would have to be invented. The 4-week level can be read per member from the data.

## Consequences
- The contract stays additive; clients that do not know the new fields lose nothing.
- The issue file renames its `cause` object to `cause_split` and carries `skus` next to `sku`; the writer in `app/watch/issues.py` has to follow (see the amendment in ADR 0009).
- The breakdown for Watch is by member (distributor or SKU), not by the three drivers that ADR 0006 mentioned for the waterfall; the drivers stay in `cause_split`. Ask's "where" split is still not wired.
- Still not built: the HTTP API (`app/api.py`, `app/schemas.py`), the evidence CSV and `evidence` rows, speech and transcription routes, conversation state, `checked`, `data_error`, reports, the `region` filter in code, `alert_id`, `form` and `headline`, and `status: insufficient_evidence`.
