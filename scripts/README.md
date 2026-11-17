# scripts/

One-off command-line scripts that are not part of the app.

| File | Purpose |
|---|---|
| `make_kb.py` | Writes the generated company document `kb/lich-khuyen-mai-2026.md` from `data/raw/promotions.csv`, so the promotion calendar always matches the data |
| `eval_ask.py` | Scores Ask against the test questions in `tests/eval/ask_questions.yaml` with the real model (`--file` picks another question set, `--model` another model); writes a report to `tests/eval/results/`, with each miss labelled harness gap or model misread |
| `gendata.py` | Generates the demo data in `data/raw/` and `data/answer_key/` with an NPP level and data-quality problems Q1-Q5, using `config/gendata.toml`. Spec: [dac-ta-ban-tin-sang.md](dac-ta-ban-tin-sang.md). Replaces the old `make_data.py` (author: Bảo). |

Data spec: [dac-ta-ban-tin-sang.md](dac-ta-ban-tin-sang.md) (current). The older [docs/project-description/dac-ta-du-lieu-demo.md](../docs/project-description/dac-ta-du-lieu-demo.md) is superseded.
