# app/share/

Code shared by Ask and Watch: reading configuration, loading data, working out numbers, calling the language model, writing the log. Each module does one job; only `store.py` runs SQL, only `settings.py` reads `config/demo.toml` and `.env`, only `llm.py` calls the language model.

| Module | Purpose |
|---|---|
| `settings.py` | The only place that reads `config/demo.toml` and `.env` (ADR 0004). `ask/language.py` and `ask/assistant.py` read their own word lists, `config/language.yaml` and `config/refusals.yaml` |
| `store.py` | Loads the data files into DuckDB and reads them; the only place that runs SQL (ADR 0004); `check_quality` and `quality_gate` find faulty sources and report them without changing data; `aggregate` reads around them by default, `exclusions` and `bad_days` say what a read lost |
| `notes.py` | The plain sentences about faulty data, one place for Ask, the morning brief and the quality report |
| `tools.py` | Number tools (C1): `query_metric` answers one metric for one period, with filters and a comparison period; every number is worked out from sums in `Store`. A single-day figure is read on the latest clean day; a period that lost whole faulty days of a region or channel is not given; a figure is refused when the distributors left out usually make more than `[quality] max_left_out_share` of it |
| `periods.py` | Turns words about time into exact date ranges and finds the period to compare with |
| `wording.py` | The language an answer is written in and what depends on it: which sentence is used, how numbers and dates are written, the unit words |
| `charts.py` | Chart rules (C5): a chart is data, Python picks the type, the interface only draws it |
| `llm.py` | The only module that calls the language model; the model only fills a form whose fields are fixed lists and never produces a number |
| `audit.py` | Audit log (A4): one JSON record per line in `logs/`, per ADR 0004 |

Metric definitions are in [`../metrics.yaml`](../metrics.yaml). For the Ask side, see [`../ask/`](../ask/README.md).
