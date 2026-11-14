# 0004. DuckDB in process, log on disk, context in memory

Status: accepted, 14/11/2026

## Context
The demo runs on one machine with synthetic CSV data. The pilot data source is unknown.

## Decision
- CSV files are loaded into one DuckDB file under `data/processed/`.
- SQL lives only in `store.py`.
- The audit log is one JSON record per line in `logs/`.
- The Watch result for a run date is cached as JSON.
- Conversation context is kept in process memory.
- Thresholds, λ, model names and the run date live in `config/demo.toml`, read only by `settings.py`.

## Alternatives considered
- PostgreSQL: a server to run for no demo benefit.
- SQLite: weaker for analytics.
- pandas only: no SQL, harder to check numbers by hand.

## Consequences
- Limits: one process, one writer. Context is lost on restart. The log cannot be queried by role.
- Upgrade path for the pilot, each a one-file change: `store.py` to Nestlé's data source, the log writer in `gate.py` to a database table, context to a shared store.
