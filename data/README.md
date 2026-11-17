# data/

All files here are synthetic demo data, not Nestlé data. The files are not committed (see `.gitignore`); only the folders and this README are.

Range: 2024-01-01 to 2026-11-15. Spec: [scripts/dac-ta-ban-tin-sang.md](../scripts/dac-ta-ban-tin-sang.md) (current, 15/11). The older [docs/project-description/dac-ta-du-lieu-demo.md](../docs/project-description/dac-ta-du-lieu-demo.md) is superseded.

## raw/

Written by `uv run python scripts/gendata.py` with `config/gendata.toml`. The seed is fixed, so it regenerates identically.

| File | Contents |
|---|---|
| `sales_daily.csv` | Daily secondary sales by region, channel, SKU, distributor |
| `sellin_daily.csv` | Daily sell-in and distributor stock |
| `share_monthly.csv` | Monthly value and volume share |
| `penetration_monthly.csv` | Monthly household penetration |
| `dim_date.csv` | Dates, Tết and holiday flags |
| `dim_product.csv` | SKU list |
| `dim_region_channel.csv` | Regions and channels, with outlet universe |
| `dim_distributor.csv` | Distributor list |
| `promotions.csv` | Promotion schedule |
| `price_changes.csv` | List price changes |

Also `manifest.json` (seed, dates, row count per file) and `_SYNTHETIC_DATA_NOTICE.txt`.

## answer_key/

`incidents.csv` (23 planted incidents) and `expected_events.csv`. Used only for scoring, never loaded by the app.

## processed/

`datapulse.duckdb`: the 10 raw CSVs as tables, same names as the files. Rebuild:

```
uv run python -c "from app.share.store import Store; Store(db_path='data/processed/datapulse.duckdb')"
```

The app itself loads the CSVs into an in-memory DuckDB on each `Store()` and does not read this file. It is for querying by hand.

## New machine

```
uv sync
uv run python scripts/gendata.py
uv run python -c "from app.share.store import Store; Store(db_path='data/processed/datapulse.duckdb')"
```
