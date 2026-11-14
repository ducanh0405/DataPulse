# tests/

Automated checks. Run them with `uv run pytest`.

| File | Checks | Status |
|---|---|---|
| `test_smoke.py` | Checks that pytest runs and the `app` package imports | Exists |
| `test_data.py` | Generated data passes the post-generation checks | Planned |
| `test_tools.py` | Calculation functions return the right numbers | Planned |
| `test_watch.py` | Catches A1, A2, A5; reports A6 as a data issue; does not flag A3 or A4 | Planned |
| `test_charts.py` | Chart type rules | Planned |
