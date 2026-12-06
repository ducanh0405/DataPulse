# DataPulse

A daily, reliable view of brand performance that flags unusual moves, explains them with evidence, and answers questions by voice or text.

DataPulse is our answer to **MILO-2 – AI Brand Performance Command Center** in the Nestlé Vietnam AI Reinvention programme (application deadline 22/11/2026).

> **Status (21/11/2026):** The core is Python. Ask mode (sales and company-document questions, Vietnamese and English, by text or by voice), the shared code and the data quality check are built and tested. The API serves Ask and speech (`app/api.py`), with a plain voice page in `dashboard/voice/`. The Watch core (baselines, cause split, the morning brief as text and the issue file) is built and tested, but there is no runner, no API endpoint and no screen for it yet. The full dashboard's technology is not chosen.

Contributing: see [CONTRIBUTING.md](CONTRIBUTING.md).

## The problem

The Milo brand team (office) and the commercial team (RSM/ASM, in the field) gather numbers by hand. Meetings wait for data, unusual moves surface weeks late, and people on the road cannot look up figures.

## How it works

- **Watch mode (core built, no runner or API yet):** every morning, check data quality, compare each metric with independent baselines (same period last year by lunar Tết, last four weeks, seasonality), flag a move only when at least two baselines agree, explain it, and send a short brief.
- **Ask mode:** ask in Vietnamese or English, by text or by voice. The assistant runs the query, answers briefly (a short spoken answer when asked by voice), and shows the numbers, a chart and the source.

Rules: functions calculate and the model explains; speak only when sure; exclude and report a faulty source, keep clean ones running; log every answer; answer only from project data and documents.

## Use cases

| # | Use case | Users |
|---|---|---|
| 1 | Morning brief: up to 3 alerts, each with cause, evidence and suggested action | Brand team, RSM/ASM |
| 2 | Anomaly detection that ignores predictable moves (Tết, scheduled promotions) | Brand team |
| 3 | Cause explanation by region, channel and SKU | Brand team, RSM/ASM |
| 4 | Ask about numbers by voice or text, with follow-up questions | Both |
| 5 | Automatic charts | Both |
| 6 | Questions about company information, answered with the document name | Both |
| 7 | On-demand report, e.g. a weekly report for one region | Brand team |
| 8 | Refuse when out of scope or evidence is weak | Both |
| 9 | Later: voice notes from the field, Teams delivery, access by role | Pilot |

Related Nestlé use cases: SC-3 and SALES-2 (feed the metrics), NH-2 (explains share), CMS-1, FOOD-1 and BUC-2.2 (same pain), DNF-2 (voice precedent).

## Quick start

Needs Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run pre-commit install
uv run python scripts/gendata.py
uv run pytest
uv run ruff check .
uv run ruff format .
uv run uvicorn app.api:create_app --factory   # then open http://localhost:8000/ for the voice page
```

## Folder structure

```
.github/workflows/        CI on push and pull request: ruff check, ruff format --check, pytest
app/                      Python core: api.py (Ask and speech API), share/ (shared code), ask/ (Ask mode), watch/ (core built, no runner or API yet), metrics.yaml; module plan in app/README.md
config/                   settings and word lists: demo.toml, gendata.toml, language.yaml, refusals.yaml
dashboard/                user interface: voice/ (plain page for asking by voice), wireframes_EN/ and wireframes_VI/ (8 images each); full dashboard technology not chosen
data/                     raw/ answer_key/ interim/ processed/ layers; files not committed
deck/                     deck source (project/deck.json)
docs/
  project-description/    specs (Vietnamese) and architecture; start with datapulse.md
  adr/                    architecture decision records 0001 to 0010
  api-docs/               API contract, version 1
  notes/                  working notes
kb/                       fictional company documents (2 written, 2 planned)
logs/                     audit log of questions and answers (not committed)
scripts/                  one-off scripts: gendata.py (data generator), make_kb.py, eval_ask.py, eval_voice.py, watch_scorecard.py, dump_site_data.py
site/                     explainer website for the judges (Vite, plain JS), deployed on Vercel; see site/README.md
tests/                    automated checks for the shared code, Ask, voice, Watch, the data generator and the knowledge base
```

Files in the root:

```
pyproject.toml           dependencies and tool settings; the single dependency file
uv.lock                  locked dependency versions
.pre-commit-config.yaml  checks that run before each commit
.env.example             names of the environment variables, no values
.gitignore               files git ignores
CONTRIBUTING.md          workflow and project rules
```

Each top-level folder has its own README listing its files, except `.github/` and `deck/`.
