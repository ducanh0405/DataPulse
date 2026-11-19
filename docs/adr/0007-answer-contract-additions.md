# 0007. Small additions to the Answer shape for Ask

Status: proposed by Bảo, 15/11/2026, for Đức Anh to accept or change. Nothing in `docs/api-docs/api-contract.md` has been edited.

Accepted in part, 19/11/2026 (Đức Anh): items 1 and 7; the rest stay proposed.

Note, 19/11/2026: items 1 and 7 are now in the contract (ADR 0010); the sentence above, "nothing has been edited", described the state on 15/11.

## Context

While building the number lookup for Ask (`query_metric` in `app/share/tools.py`), I checked its output against the Answer shape in the API contract. Most of it fits. A few things have no field yet, and a few examples use names that are not in `app/metrics.yaml`. All proposals below are optional new fields, which the contract allows within v1 ("only grows").

Until you decide, Ask works with the contract as it is: the extra information goes into `text` or `table`, and nothing breaks on your side.

## Proposals

### 1. `refusal.kind` (optional string)

`config/refusals.yaml` has 9 refusal kinds (forecast, competitor_named, people, finer_than_data, unknown_metric, outside_project, no_data_for_period, weak_evidence, service_unavailable). Each one already maps to one of your 5 `refusal.reason` values, so your screen keeps working. But the mapping loses detail: in the audit log "asked for a forecast" and "asked about Nestlé's share price" both become `out_of_scope`. In a pilot we would want to count those separately (which questions people ask that we can't answer yet).

Proposal: keep `reason` as is, add `kind` with the detailed value.

### 2. `refusal.where` (optional string)

Decision D9 (milo2 README §5): every refusal has three parts: why not, the closest thing we can show, and where the information might be. The first is `refusal.message`, the second is `refusal.suggestions`. The third has no field. It comes from the fixed table (`look_in` in `refusals.yaml`), never from the model, and in the demo it is marked "(ví dụ)", e.g. "Báo cáo nghiên cứu thị trường (ví dụ)".

Proposal: add `where`, ready to display, or `null`. Until then it is appended to `message`.

### 3. The value it is compared with

A `number` chart has `value` and `deviation_pct`, but not the value before. "Doanh số giảm 8%" is more trustworthy when it also shows "1,84 tỷ so với 2,00 tỷ" (product principle 3: show how the figure was worked out).

Proposal: add optional `compare_value` and `compare_label` to the `number` chart. Until then Ask puts both values in `table`.

### 4. Codes and labels in `understood.filters`

The example shows a display label (`{"region": "Miền Tây"}`). The lookup works with codes from `metrics.yaml` (`Mekong`). When a user says "miền Nam", the answer has to say which regions that covers (HCMC, Southeast, Mekong).

Proposal: each filter is `{"code": ..., "label": ...}`, e.g. `{"region": {"code": ["HCMC", "Southeast", "Mekong"], "label": "Miền Nam (TP.HCM, Đông Nam Bộ, Miền Tây)"}}`. This one changes the meaning of an existing field, so if you prefer, keep `filters` as labels and add `filter_codes` beside it.

### 5. What `understood.compare` says

In example (a) it is the label of the compared period ("Tuần 45/2025"). For the 4-week average there are four periods. Proposal: it stays one display string, e.g. "Trung bình 4 tuần trước (05/10–01/11/2026)".

### 6. Names in the examples that differ from `metrics.yaml`

Only examples, but the interface may be built from them:

| Contract example | `metrics.yaml` |
|---|---|
| metric `distribution` | `active_outlets` (or `numeric_distribution` for %) |
| metric `share` | `value_share` |
| channel `GT` | `TT` (Nestlé Vietnam's own names: TT, MT, eCommerce, OOH) |
| a question by store or distributor (for example one store of distributor `NPP-Southeast-01` in Southeast) | not answerable: Ask stops at region, channel and product, so a question finer than that (province, single distributor, single store) gets the `finer_than_data` refusal |
| `this week` = latest complete week (contract line changed 17/11: in Ask it is the week to date) | `this_week` = current week to date (partial, dates shown); `last_week` = latest complete week (see the note on `this_week` in `metrics.yaml`) |

### 7. A question back: `clarify` (optional object)

Some questions miss something the number needs: "còn mấy ngày tồn kho?" without a region or a product. Days of cover cannot be added across regions or products, and a 42-row table is too much to read, so Ask asks back. The contract has no `status` for that, and a new `status` value could break a screen that knows only three.

Proposal: send it as a normal `answered` answer whose `text` is the question ("Số ngày tồn kho cần chọn một vùng và một sản phẩm. Bạn muốn xem vùng nào, sản phẩm nào?"), with the choices in `suggestions`, plus an optional `clarify: {"ask_for": ["region", "sku"]}` so a screen can tell it apart. A screen that ignores `clarify` still shows the question and the choices. Ask already sends it this way (added 15/11).

### 8. Numbers in `table` and `chart` are rounded as the sentence shows them

The contract says "Numbers are raw; the interface formats them." Ask now sends the figures in `table` and `chart` already rounded the way the sentence writes them (at least 3 significant digits: 4,52 lần, 7,58 tỷ đồng, 22,2%), and works out every change from those figures (Bảo, 15/11). Then a reader who divides the figures on screen gets exactly the change in the sentence. The exact values stay in the audit log. They are still numbers, not text.

Proposal: change that line to "Numbers in `table` and `chart` are rounded as shown in `text`; the interface writes them without further rounding (Vietnamese digits: dot for thousands, comma for decimals)." If the screen rounds 4,52 to 4,5 again, the sentence and the table disagree. Added 15/11.

## Consequences

- If accepted: add the fields to `app/schemas.py` when it exists and a line to the contract's change log (your file).
- If not: Ask keeps putting the information in `text` and `table`. Nothing to undo.
