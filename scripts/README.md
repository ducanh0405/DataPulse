# scripts/

One-off command-line scripts that are not part of the app.

| File | Purpose |
|---|---|
| `make_data.py` | Generates all files in `data/` with a fixed random seed and plants anomalies. Imported on 14/11/2026 from branch `origin/merge-milo2-docs` (author: Bảo) for review. NOT yet checked against our spec `docs/project-description/dac-ta-du-lieu-demo.md`: its data differs from that spec (different date range, regions and SKUs, no distributors, 19 incidents instead of 6). |
| `gendata.py` | Generates new demo data with an NPP level and data-quality problems Q1-Q5. Spec: [dac-ta-ban-tin-sang.md](dac-ta-ban-tin-sang.md). Replaces `make_data.py` after the 16/11/2026 submission (author: Bảo). |

Spec: [docs/project-description/dac-ta-du-lieu-demo.md](../docs/project-description/dac-ta-du-lieu-demo.md)
