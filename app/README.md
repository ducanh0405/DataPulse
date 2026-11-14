# app/

The Python core of DataPulse: it loads data, calculates every number, runs the two modes and serves the results over an API. No code yet; file names below are the plan and may change.

## How a request flows

```mermaid
flowchart LR
    D[("data/")] --> S["store.py<br/>load, quality check"]
    M["metrics.yaml"] --> T
    S --> T["tools.py<br/>tested calculations"]
    T --> W["watch.py<br/>baselines, flags, brief"]
    T --> A["assistant.py<br/>Ask loop"]
    L["llm.py"] --> A
    W --> G{{"gate.py<br/>confidence gate, audit log"}}
    A --> G
    G --> C["charts.py<br/>chart description"]
    C --> P["api.py<br/>endpoints"]
    V["speech.py"] <--> P
    P --> U["dashboard/<br/>empty for now"]
```

Three rules hold the design together:

- Every number comes from `tools.py`. The language model picks a tool and fills its parameters; it never calculates.
- Nothing reaches a user without passing `gate.py`, which also writes the audit log.
- Only `store.py` touches the database, and only `llm.py` and `speech.py` call outside services, so each can be swapped by changing one file.

## Build order

Each module needs only the ones listed before it, so they are built and tested in this order.

| # | Module | Job | Needs | Features |
|---|---|---|---|---|
| 1 | `settings.py` | Read `config/*.toml` and `.env`; the only place that reads configuration | | |
| 2 | `metrics.yaml` | Metric names, synonyms, formulas, allowed filters | | F2 |
| 3 | `../scripts/make_data.py` | Synthetic data with six planted anomalies, written to `data/raw/` | 2 | |
| 4 | `store.py` | Load CSV files into DuckDB and run quality checks; bad data stops here | 1, 3 | F1 |
| 5 | `tools.py` | `query_metric`, `explain_change`, `search_docs`, `make_report` | 2, 4 | F4, F7, F9, F11 |
| 6 | `gate.py` | Confidence gate and audit log; the single exit for alerts and answers | 1 | F12, F13 |
| 7 | `watch.py` | Baselines, flag rule, cause-to-action lookup, morning brief | 5, 6 | F3, F5, F6 |
| 8 | `charts.py` | Pick the chart type by rule and return a chart description | 5 | F8 |
| 9 | `schemas.py` | Shapes of every API response; the contract in code | | |
| 10 | `api.py` | HTTP endpoints for the brief, questions and speech | 7, 8, 9 | |
| 11 | `llm.py` | Language model calls | 1 | |
| 12 | `assistant.py` | Ask loop: the model picks a tool, parameters are checked against `metrics.yaml` | 5, 6, 11 | F7, F12 |
| 13 | `speech.py` | Speech to text and text to speech | 1 | F10 |

Feature codes are defined in [dac-ta-san-pham.md](../docs/project-description/dac-ta-san-pham.md). Tests for each module live in [`../tests/`](../tests/README.md). The API contract is in [api-contract.md](../docs/api-docs/api-contract.md).
