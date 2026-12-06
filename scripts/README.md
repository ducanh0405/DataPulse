# scripts/

One-off command-line scripts that are not part of the app.

| File | Purpose |
|---|---|
| `make_kb.py` | Writes the generated company document `kb/lich-khuyen-mai-2026.md` from `data/raw/promotions.csv`, so the promotion calendar always matches the data |
| `eval_ask.py` | Scores Ask against the test questions in `tests/eval/ask_questions.yaml` with the real model (`--file` picks another question set, `--model` another model); writes a report to `tests/eval/results/`, with each miss labelled harness gap or model misread |
| `gendata.py` | Generates the demo data in `data/raw/` and `data/answer_key/` with an NPP level and data-quality problems Q1-Q5, using `config/gendata.toml`. Spec: [dac-ta-ban-tin-sang.md](dac-ta-ban-tin-sang.md). Replaces the old `make_data.py` (author: Bảo). |
| `dump_site_data.py` | Writes `site/src/data.json`, every figure the explainer site shows, from the project's own code: the Watch brief of the demo run date, Ask answers to recorded forms (no model call), the metric list counts, the latest Ask score and the number of passing tests |
| `watch_scorecard.py` | Replays the morning brief (`app/watch/brief.py`) over past Mondays and scores it against `data/answer_key/`: planted incidents found, false alarms in quiet weeks, precision, cause, traps. Prints the table and writes `watch_scorecard_<date>.md` and `.json` to `tests/eval/results/` (`--limit N` times the first N run dates only) |

Data spec: [dac-ta-ban-tin-sang.md](dac-ta-ban-tin-sang.md) (current). The older [docs/project-description/dac-ta-du-lieu-demo.md](../docs/project-description/dac-ta-du-lieu-demo.md) is superseded.
