# DataPulse

A daily, reliable view of brand performance that flags unusual moves, explains them with evidence, and answers questions by voice or text.

DataPulse is our answer to **MILO-2 – AI Brand Performance Command Center** in the Nestlé Vietnam AI Reinvention programme (application deadline 22/11/2026).

> **Status:** build started on 14/11/2026. The core is Python; the user interface technology is not chosen yet. Steps and dates: [roadmap](docs/project-description/ke-hoach-trien-khai.html).

Contributing: see [CONTRIBUTING.md](CONTRIBUTING.md).

## The problem

The Milo brand team (office) and the commercial team (RSM/ASM, in the field) gather numbers by hand. Meetings wait for data, unusual moves surface weeks late, and people on the road cannot look up figures.

## How it works

- **Watch mode:** every morning, check data quality, compare each metric with independent baselines (same period last year by lunar Tết, last four weeks, seasonality), flag a move only when at least two baselines agree, explain it, and send a short brief.
- **Ask mode:** ask in Vietnamese by voice or text. The assistant runs the query, answers briefly, and shows the numbers, a chart and the source.

Rules: functions calculate and the model explains; speak only when sure; stop on bad data; log every answer; answer only from project data and documents.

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

## Folder structure

```
.github/workflows/        CI: ruff and pytest on every push
app/                      Python core and API; module plan in app/README.md (no modules yet)
config/                   settings per environment (demo, pilot); empty so far
dashboard/                user interface; only wireframes/ (8 images) for now, technology not chosen
data/                     raw/ interim/ processed/ layers; files not committed
deck/                     solution deck (datapulse-deck.html)
docs/
  project-description/    specs (Vietnamese), architecture, roadmap, wireframes; start with datapulse.md
  adr/                    architecture decision records 0001 to 0005
  api-docs/               API contract, version 1
kb/                       fictional company documents (planned)
logs/                     audit log of questions and answers (not committed)
scripts/                  one-off scripts (data generator not written yet)
tests/                    automated checks (smoke test only so far)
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

Each folder has its own README listing its files, except `.github/` and `deck/`.
