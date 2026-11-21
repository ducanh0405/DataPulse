# site/

The explainer website for judges: one scrolling page that shows how DataPulse works (the problem, Watch, Ask, the metric ontology, trust rules, results, architecture, cost and the pilot), in Vietnamese and English. It is not the product: it makes no call to the API and plays no audio.

**Every figure on the page comes from `src/data.json`**, which `scripts/dump_site_data.py` writes from the project's own code: the Watch brief for the demo run date, Ask answers to recorded forms (no model call), counts from `app/metrics.yaml`, the latest Ask score in `tests/eval/results/` and the number of passing tests. Only the cost section adds outside figures (Azure list prices and an exchange rate); they are constants at the top of the cost part of `src/main.js`, and the page labels them as estimates.

| File | What |
|---|---|
| `index.html` | The page skeleton; every sentence is filled from `src/text.js` |
| `src/text.js` | Every sentence, in `vi` and `en` |
| `src/main.js` | Renders the sections, the scroll steps, the ontology graph and the cost calculator |
| `src/style.css` | Styles, light and dark |
| `src/data.json` | Generated; do not edit by hand |
| `check.mjs` | Run before each build: fails when a sentence is in one language and not the other, empty, or has different `{placeholders}` |
| `vercel.json` | Build settings for Vercel |

## Run and build

Needs Node 20.19 or newer.

```
cd site
npm ci
npm run dev        # http://localhost:5173
npm run build      # text check, then the static site in dist/
```

After changing the data, the code or the test questions, write the data again from the repo root: `uv run python scripts/dump_site_data.py` (it runs the test suite to count passing tests, about two minutes).

## Deploy on Vercel

1. In Vercel, **Add New → Project** and import the `DataPulse` repository.
2. Set **Root Directory** to `site`. The framework (Vite), build command and output folder come from `vercel.json`.
3. Deploy. The page takes `?lang=vi` or `?lang=en` in the link; without it, it follows the reader's saved choice, then the browser language.

ALL DATA ON THE PAGE IS SYNTHETIC. The page says so in a banner on every screen.
