# tests/

Automated checks. Run them with `uv run pytest`.

| File | Checks | Status |
|---|---|---|
| `test_smoke.py` | Checks that pytest runs and the `app` package imports | Exists |
| `test_gendata.py` | The data generator (`scripts/gendata.py`): answer key codes, the planted incidents and quality problems Q1-Q5, and that a second run is byte-identical; output goes to a temp folder, never to `data/` | Exists |
| `test_kb.py` | The company documents in `kb/`: each says it is fictional, every metric has a definition marked as an assumption, the promotion calendar matches the data | Exists |
| `test_metrics_yaml.py` | `app/metrics.yaml` and `config/refusals.yaml` are complete and consistent | Exists |
| `test_periods.py` | Period words and comparison periods | Exists |
| `test_store.py` | Loading and reading the data | Exists |
| `test_tools.py` | `query_metric` returns the right numbers, checked against plain sums of the CSV | Exists |
| `test_answer.py` | `to_answer`: the Answer shape, number formatting, and that every figure is the lookup's | Exists |
| `test_quality.py` | Data quality check (B1): small fixtures for missing days, days loaded twice, impossible values and unknown codes; `quality_gate` names only the faulty series and days, one sentence each, and changes no data; `aggregate` reads around each problem as agreed (one copy of a day loaded twice, only the spoiled column); the planted incidents in `data/raw` are found (skipped when `data/raw` is absent) | Exists |
| `test_watch.py` | Catches A1, A2, A5; reports A6 as a data issue; does not flag A3 or A4 | Planned |
| `eval/` | The Ask question set and the prompt used to draft it | Exists |
| `test_assistant.py` | The Ask harness given a filled form: answers, follow-ups, questions back, refusals in three parts, the audit log | Exists |
| `test_understand.py` | The form the model fills, its instructions, and the fallback when the model is down; one live check with `DATAPULSE_LIVE=1` | Exists |
| `test_eval_questions.py` | The Ask questions are well formed and every expected call runs as written | Exists |
| `test_docs.py` | Search over the company documents (`app/ask/docs.py`): sections cut by headings, the section a question finds first, questions that find nothing | Exists |
| `test_doc_answer.py` | Answers from the company documents: the best section quoted word for word and named, a table kept as written, "not found" said, the audit log | Exists |
| `test_language.py` | Which language a question is in: every Vietnamese test question, English, jargon alone, a request to switch; Ask keeps it with the conversation and logs it | Exists |
| `test_wording.py` | Answers in two languages: every Vietnamese answer to the 62 test questions stays identical to `golden/answers_vi.json`; the English answer writes the same figures; English number and date formats | Exists |
| `golden/` | The saved Vietnamese answers the test above compares with. Rewritten on purpose with `DATAPULSE_WRITE_GOLDEN=1` | Exists |
| `test_charts.py` | Chart type rules: `waterfall` (`number`, `bar_h` and `line` are still checked in `test_answer.py`) | Exists |
