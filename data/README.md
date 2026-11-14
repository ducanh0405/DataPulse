# data/

Data in three layers. Files are not committed (see `.gitignore`); only the folders and this README are.

| Folder | Contents |
|---|---|
| `raw/` | Source files exactly as received, never edited. For the demo, the synthetic files written by `scripts/make_data.py` go here. |
| `interim/` | Intermediate output of cleaning and quality checks. |
| `processed/` | Final tables the app reads. |

`raw/broken/` holds the deliberately broken file used to test the quality check.

Demo files (synthetic, fixed random seed so anyone can regenerate them):

| File | Contents |
|---|---|
| `regions.csv`, `skus.csv`, `distributors.csv` | Reference lists |
| `calendar.csv` | Dates, Tết and holiday flags |
| `promotions.csv` | Promotion schedule |
| `sales_daily.csv` | Daily sales by region, channel, SKU |
| `distribution_weekly.csv` | Weekly stores selling |
| `penetration_monthly.csv`, `share_monthly.csv` | Monthly household penetration and market share |
| `anomalies_truth.csv` | Answer key for the six planted anomalies |

Spec: [docs/project-description/dac-ta-du-lieu-demo.md](../docs/project-description/dac-ta-du-lieu-demo.md)
