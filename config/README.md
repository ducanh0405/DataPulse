# config/

Settings that change between environments (demo, pilot), so switching provider is a config change rather than a code change. Examples: which language model and speech service to use, confidence-gate threshold, paths. Secrets do not go here; they live in `.env` (see `.env.example`). Empty for now.

Planned file `demo.toml` holds the run date, λ and the deviation thresholds, the language model and speech provider names and the voice. `settings.py` in `app/` is the only code that reads it. Secrets stay in `.env`.
