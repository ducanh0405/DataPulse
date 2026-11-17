# config/

Settings that change between environments (demo, pilot), so switching provider is a config change rather than a code change. Examples: which language model and speech service to use, confidence-gate threshold, paths. Secrets do not go here; they live in `.env` (see `.env.example`).

| File | What |
|---|---|
| `demo.toml` | Demo settings. Now: the language model (`[llm]`) and the search over the company documents (`[docs]`: folder, how many sections, how much of the question a section must match, filler words). Still to add: run date, λ, deviation thresholds, speech provider and voice. `app/share/settings.py` is the only code that reads it |
| `language.yaml` | Word lists that tell Vietnamese from English, and the phrases that ask to switch; read by `app/ask/language.py`. The default language is `[language] default` in `demo.toml` |
| `refusals.yaml` | How Ask says no: each refusal kind with why, the closest offer and where to look; under `finer_than_data`, the province and city names that code refuses directly; `no_document` is said by code when no document section matches |
| `gendata.toml` | Settings and planted incidents for the synthetic data generator `scripts/gendata.py` |

Secrets stay in `.env`.
