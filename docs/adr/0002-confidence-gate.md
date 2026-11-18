# 0002. Confidence gate for the demo

Status: accepted, 14/11/2026

## Context
The docs said: send when p > λ/(1+λ), with λ = 2 giving 2/3, and p estimated from agreement among three baselines. The flag rule said: at least 2 of 3 baselines agree. With p exactly 2/3, "greater than" blocks an alert that the flag rule lets through. The gate for Ask mode was not defined.

## Decision
- Watch: p is the share of baselines that agree the metric is off, in the same direction. Send when p ≥ λ/(1+λ). With λ = 2 that means at least 2 of 3. At equality the expected cost of sending equals the cost of staying silent; we send.
- Ask, for the demo: the gate is a set of fixed checks. Parameters are valid against `metrics.yaml`. The data covers the requested period. For `explain_change`, a cause is given only when the change itself passes the Watch rule; otherwise the answer says the evidence is not enough and shows the raw numbers.
- Agreement between alternative query plans is left for the pilot.

## Known limits
- With two years of data, the seasonality baseline and the same-period-last-year baseline carry almost the same information, so the three baselines are not independent.
- Monthly metrics have 24 points.
- The share of agreeing baselines is not a calibrated probability. λ and the thresholds are to be calibrated with Nestlé on historical data in the pilot.

## Consequences
`gate.py` decides; it does not write. Watch (`app/watch/brief.py`) and Ask write one audit record for each decision, including the silent ones (weak signals), through `app/share/audit.py`.
