# app/

The Python core of DataPulse: it loads data, calculates every number, runs the two modes and serves the results over an API. Code lives in `share/` and `ask/`; `watch/` holds only an empty package marker, and `schemas.py`, `api.py`, `speech.py` and `gate.py` do not exist yet.

## How a request flows

```mermaid
flowchart LR
    D[("data/")] --> S["share/store.py<br/>load, quality check"]
    M["metrics.yaml"] --> T
    S --> T["share/tools.py<br/>tested calculations"]
    T --> W["watch/<br/>baselines, flags, brief"]
    T --> A["ask/assistant.py<br/>Ask loop"]
    L["share/llm.py"] --> A
    W --> G{{"gate.py<br/>confidence gate, audit log"}}
    A --> G
    G --> C["share/charts.py<br/>chart description"]
    C --> P["api.py<br/>endpoints"]
    V["speech.py"] <--> P
    P --> U["dashboard/<br/>wireframes only, UI not chosen"]
```

Three rules hold the design together:

- Every number comes from `share/tools.py`. The language model picks a tool and fills its parameters; it never calculates.
- Nothing reaches a user without passing `gate.py`, which also writes the audit log.
- Only `share/store.py` touches the database, and only `share/llm.py` and `speech.py` call outside services, so each can be swapped by changing one file.

## Build order

Each module needs only the ones listed before it, so they are built and tested in this order.

| # | Module | Job | Needs | Features |
|---|---|---|---|---|
| 1 | `share/settings.py` | Read `config/demo.toml` and `.env`; the only place that reads configuration | | |
| 2 | `metrics.yaml` | Metric names, synonyms, formulas, allowed filters (stays in `app/`) | | F2 |
| 3 | `../scripts/gendata.py` | Synthetic data with planted incidents, written to `data/raw/` | 2 | |
| 4 | `share/store.py` | Load CSV files into DuckDB and run quality checks; `quality_gate` reports faulty sources, `aggregate` reads around them (one copy of a day loaded twice, unknown codes kept in totals, a faulty column left out only where it is read, a faulty distributor out of every compared period); clean ones keep running | 1, 3 | F1 |
| 5 | `share/tools.py` | `query_metric`, `explain_change`, `search_docs`, `make_report` | 2, 4 | F4, F7, F9, F11 |
| 6 | `share/audit.py`, `gate.py` | Confidence gate and audit log; the single exit for alerts and answers (`audit.py` exists, `gate.py` not yet) | 1 | F12, F13 |
| 7 | `watch/` | Baselines, flag rule, cause-to-action lookup, morning brief: only an empty `__init__.py` so far; the logic comes with the first Watch feature | 5, 6 | F3, F5, F6 |
| 8 | `share/charts.py` | Pick the chart type by rule and return a chart description | 5 | F8 |
| 9 | `schemas.py` | Shapes of every API response; the contract in code (not yet) | | |
| 10 | `api.py` | HTTP endpoints for the brief, questions and speech (not yet) | 7, 8, 9 | |
| 11 | `share/llm.py` | Language model calls | 1 | |
| 12 | `ask/` | Ask loop: `assistant.py`, `understand.py`, `language.py`, `answer.py`, `docs.py`, `doc_answer.py`; the model picks a tool, parameters are checked against `metrics.yaml` (see [`ask/README.md`](ask/README.md)) | 5, 6, 11 | F7, F9, F12 |
| 13 | `speech.py` | Speech to text and text to speech (not yet) | 1 | F10 |

Layout: `share/` is code both modes use ([`share/README.md`](share/README.md)), `ask/` is the Ask mode, `watch/` is the Watch mode (empty package for now), `metrics.yaml` stays here.

Feature codes are defined in [dac-ta-san-pham.md](../docs/project-description/dac-ta-san-pham.md). Tests for each module live in [`../tests/`](../tests/README.md). The API contract is in [api-contract.md](../docs/api-docs/api-contract.md).
