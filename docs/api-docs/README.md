# docs/api-docs/

Reference for the code interfaces: the HTTP API that the interface calls, the assistant tools (`query_metric`, `explain_change`, `search_docs`, `make_report`), their parameters and outputs, and the metric dictionary format. The HTTP API is designed first; the tool reference document is not written yet. The tools live in code: `query_metric` in `app/share/tools.py`, and the document search behind `search_docs` in `app/ask/docs.py`; `explain_change` is in `app/watch/cause.py` (the morning brief uses it; Ask does not yet), and `make_report` does not exist yet.

| File | Content |
|---|---|
| [api-contract.md](api-contract.md) | HTTP API version 1: rules, endpoints, response shapes, errors (accepted, 14/11/2026) |
