# 0006. One cause split shared by Watch and Ask

Status: accepted, 18/11/2026. Proposed by Bảo, 15/11/2026. The 60% threshold of the clarity rule is confirmed; see Implementation status for what is built.

## Context
Watch needs a cause for every alert (`cause` and the `breakdown` waterfall in AlertDetail). Ask needs the same thing for any question "why did X change?" (`explain_change`), on any region, channel, product and period, not only on flagged series. If the two halves compute causes differently, the brief and the answer to "why?" can disagree on the same number.

The synthetic data makes the split exact. On every row of `sales_daily.csv`:

    net_value_vnd = buying_outlets × (units / buying_outlets) × (net_value_vnd / units)
    sales value   = buying_outlets × units per buying outlet  × net price per unit

The same holds for any sum of rows, using sums of `net_value_vnd`, `units` and `buying_outlets`.

## Decision
One function, `explain_change`, used by the morning brief (`app/watch/brief.py`) and by Ask (`app/ask/assistant.py`). The design put it in `tools.py`; it is built in `app/watch/cause.py` (see Implementation status):

```python
explain_change(metric, current, baseline, filters, by) -> CauseSplit
```

| Input | Meaning |
|---|---|
| `metric` | `sales` for now; other daily metrics later |
| `current`, `baseline` | Two periods (`from`, `to` dates), e.g. last full week and the same week last year |
| `filters` | Region, channel, SKU; any may be absent |
| `by` | Dimensions to break the change down by, e.g. `["region", "channel", "sku"]` |

**Driver split.** Sales value = outlets buying × units per buying outlet × net price. Over a period, "outlets buying" is the sum of daily `buying_outlets` (outlet-days, not distinct outlets; the data has no outlet ids). Units per buying outlet is `units / buying_outlets`, by volume, not by value. Coverage figures use `active_outlets_28d` instead (outlets that bought in the 28 days up to the last day of the period); the split never does. The change is split with the log method (LMDI): each driver gets `ln(x_now / x_before) / ln(S_now / S_before) × (S_now − S_before)`. The three parts add up to the total change exactly, with no left-over "interaction" term. When the two totals are equal, the logarithmic-mean form is used (each driver gets `S × ln(x_now / x_before)`); when either period has zero sales, the split is reported as not computable.

**Where split.** For each dimension in `by`, each member's contribution is its own change in sales value. These add up to the total. Return the largest few and group the rest as "others".

**Clarity rule** (Bảo's product rule, 15/11). The split names a main driver only when every driver points the same way as the total change (share ≥ 0) and the largest driver accounts for at least 60% (0.6) of the change. Otherwise it reports "not clear" and still shows every driver's share in percent, so the person can judge. With two drivers a threshold of 0.5 can never give "not clear", which is why it is 0.6. 0.6 is the team's proposal, since Nestlé has not published a threshold; calibrate when Nestlé's figures are available. It is a setting in `config/` (`clear_share` in `config/demo.toml`, section `[watch]`), not a constant.

**Output (`CauseSplit`):**

| Field | Meaning |
|---|---|
| `value_now`, `value_before`, `change`, `change_pct` | Sales value in each period and the difference |
| `drivers` | Three items: `distribution`, `rate_of_sale`, `price`, each with `change_vnd`, `share_pct` and a Vietnamese `label` |
| `main_driver` | The key of the main driver, or `null` when not clear |
| `clear` | `true` or `false`, from the clarity rule |
| `by` | Per dimension, a list of `member`, `change_vnd`, `share_pct` |
| `query` | The exact filters and periods used, for the audit log and the evidence download |

The `breakdown` waterfall in AlertDetail is drawn from `drivers` or from one entry of `by`. `cause` text is written from `main_driver`, or says the cause is not clear.

## Not covered
- Share and penetration are monthly and have no driver split here. Asked "why did share fall?", Ask shows the numbers and says the cause cannot be split from this data.
- How ADR 0002's gate combines with the clarity rule: proposed that Ask gives a cause only when the change passes the Watch rule (as ADR 0002 says) and the split is clear. Either failing gives `insufficient_evidence` with the raw shares shown. Decided 18/11/2026: whenever the cause is not clear, the shares of all three factors are shown in percent and no suggested action is given. The brief does this; the rule is meant for Ask too, which does not call `explain_change` yet.
- Pack mix. Across several products, "price" is total value / total units, so a shift towards cheaper packs shows up as a price fall. milo2's driver tree reports a separate mix term; proposed for later. Until then the answer says "giá bình quân (gồm thay đổi cơ cấu sản phẩm)" when more than one product is in scope.
- Open with milo2's draft driver tree (`assumptions_register.md` Part 3, §5): it uses active outlets as "distribution". The data's exact identity uses `buying_outlets`, so the split follows the data; coverage figures keep `active_outlets_28d`.

## Alternatives considered
- Simple step-by-step split (change one driver at a time): leaves a left-over term that has to be explained, and the order of steps changes the answer.
- Shapley split: also exact, but more code for the same result with three drivers.
- Each half writes its own: fastest today, but the brief and Ask can then disagree.

## Implementation status (18/11/2026)
- Built: `explain_change` and `CauseSplit` in `app/watch/cause.py`, used by `app/watch/brief.py`. Tests: `tests/test_watch_cause.py` and `tests/test_watch_brief.py`.
- It is a smaller form of the design. Signature: `explain_change(metric, current, baseline, filters=None, by=None, *, clear_share=0.6) -> CauseSplit | None`. Only `net_value_vnd` is supported. `current` and `baseline` are dicts of totals (`net_value_vnd`, `buying_outlets`, `units`), not date ranges. `filters` and `by` are accepted but not used, so there is no "where" split and no `query` field.
- `CauseSplit` holds `outlets_share`, `per_outlet_share` and `price_share` (fractions of 1, not percent), `main` (`outlets`, `per_outlet`, `price` or `None`), `clear`, `action` and `recipient`. It does not have the `drivers`, `by` and `query` fields of the table above.
- It returns `None` when any of the six totals is zero or negative (not computable). When the two sales totals are equal it returns "not clear" with all shares 0, not the logarithmic-mean form.
- The clarity rule is as decided: no share below zero, and the largest share at least `clear_share` (0.6).
- The brief splits against the mean of the last clean weeks (the l4w rule of `app/watch/baseline.py`), not against the mean of the baselines that agreed for the headline percentage. This shortcut is marked in `app/watch/brief.py`.
- The brief sentence is a template filled with numbers by code; no language model writes it.
- Ask is not connected. `app/share/tools.py` has no `explain_change`, and `_why_note` in `app/ask/assistant.py` still returns a sentence saying the cause split is not in this version. Watch and Ask cannot disagree on a cause today only because Ask gives none.

## Consequences
- Tests so far: the three shares add up to 1, and the clarity rule is checked case by case (`tests/test_watch_cause.py`); the brief finds the three open planted incidents of the week 09 to 15/11/2026 (`tests/test_watch.py`). Still to do, as proposed: check that each planted incident gets the right main driver.
- Until Ask calls `explain_change`, it uses the stand-in sentence above.
- Once Ask calls it, Watch and Ask cannot disagree on a cause.
