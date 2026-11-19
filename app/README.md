# app/

The Python core of DataPulse: it loads data, calculates every number, runs the two modes and serves the results over an API. Code lives in `share/`, `ask/` and `watch/`, plus `gate.py`. The Watch core is built (baselines, cause split and the morning brief as text), but nothing runs it yet: there is no command-line runner. `api.py` serves Ask and speech only (voice, 19/11/2026); the brief and alert routes are not added yet. `schemas.py` does not exist yet.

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

- Every number comes from `share/tools.py`. The language model only fills a form (metric, period, filters, breakdown, or a refusal kind) from fixed lists; code checks the form and runs the tool, and the model never calculates.
- Every answer is written to the audit log (`share/audit.py`). `gate.py` holds the confidence gate (at least 2 of the 3 baselines agree) and the promotion check; the single exit that puts every alert and answer through it is not built yet.
- Only `share/store.py` touches the database, and only `share/llm.py` and `speech.py` call outside services, so each can be swapped by changing one file.

## Build order

Each module needs only the ones listed before it, so they are built and tested in this order.

| # | Module | Job | Needs | Features |
|---|---|---|---|---|
| 1 | `share/settings.py` | Read `config/demo.toml` and `.env`; the only place that reads configuration | | |
| 2 | `metrics.yaml` | Metric names, synonyms, formulas, allowed filters (stays in `app/`) | | F2 |
| 3 | `../scripts/gendata.py` | Synthetic data with planted incidents, written to `data/raw/` | 2 | |
| 4 | `share/store.py` | Load CSV files into DuckDB and run quality checks; `quality_gate` reports faulty sources, `aggregate` reads around them (one copy of a day loaded twice, unknown codes kept in totals, a faulty column left out only where it is read, a faulty distributor out of every compared period); clean ones keep running | 1, 3 | F1 |
| 5 | `share/tools.py` | `query_metric`; `explain_change` is in `watch/cause.py`, `search_docs` is `search` in `ask/docs.py`, `make_report` is not built | 2, 4 | F4, F7, F9, F11 |
| 6 | `share/audit.py`, `gate.py` | Confidence gate and audit log; the single exit for alerts and answers (`audit.py` and `gate.py` exist; the single exit is not built yet) | 1 | F12, F13 |
| 7 | `watch/` | Baselines (`baseline.py`), cause split with the cause-to-action lookup (`cause.py`), morning brief (`brief.py`); no runner or API yet | 5, 6 | F3, F5, F6 |
| 8 | `share/charts.py` | Pick the chart type by rule and return a chart description | 5 | F8 |
| 9 | `schemas.py` | Shapes of every API response; the contract in code (not yet) | | |
| 10 | `api.py` | HTTP endpoints: Ask and speech built (19/11/2026); the brief, alert, status and log routes are Đức Anh's to add | 7, 8, 9 | |
| 11 | `share/llm.py` | Language model calls | 1 | |
| 12 | `ask/` | Ask loop: `assistant.py`, `understand.py`, `language.py`, `answer.py`, `docs.py`, `doc_answer.py`; the model fills a form, which is checked against `metrics.yaml` (see [`ask/README.md`](ask/README.md)) | 5, 6, 11 | F7, F9, F12 |
| 13 | `share/speech.py`, `share/spoken.py` | Speech to text (the model, after a check that the recording holds speech) and text to speech (edge-tts for the demo); the short spoken version of an answer | 1 | F10 |

Layout: `share/` is code both modes use ([`share/README.md`](share/README.md)), `ask/` is the Ask mode, `watch/` is the Watch mode (`baseline.py`, `cause.py`, `brief.py`), `metrics.yaml` stays here.

Feature codes are defined in [dac-ta-san-pham.md](../docs/project-description/dac-ta-san-pham.md). Tests for each module live in [`../tests/`](../tests/README.md). The API contract is in [api-contract.md](../docs/api-docs/api-contract.md).
