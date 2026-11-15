# tests/

Automated checks. Run them with `uv run pytest`.

| File | Checks | Status |
|---|---|---|
| `test_smoke.py` | Checks that pytest runs and the `app` package imports | Exists |
| `test_data.py` | Generated data passes the post-generation checks | Planned |
| `test_metrics_yaml.py` | `app/metrics.yaml` and `config/refusals.yaml` are complete and consistent | Exists |
| `test_periods.py` | Period words and comparison periods | Exists |
| `test_store.py` | Loading and reading the data | Exists |
| `test_tools.py` | `query_metric` returns the right numbers, checked against plain sums of the CSV | Exists |
| `test_answer.py` | `to_answer`: the Answer shape, number formatting, and that every figure is the lookup's | Exists |
| `test_watch.py` | Catches A1, A2, A5; reports A6 as a data issue; does not flag A3 or A4 | Planned |
| `test_charts.py` | Chart type rules (`number` and `bar_h` are checked in `test_answer.py` for now) | Planned |
