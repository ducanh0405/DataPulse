# docs/adr/

Architecture decision records. One file per decision, named `NNNN-short-title.md` (e.g. `0001-choose-llm-provider.md`), with: context, decision, alternatives considered, consequences.

| ADR | Title | Status |
|---|---|---|
| [0001](0001-python-core-ui-deferred.md) | Python core, user interface deferred | Accepted, 14/11/2026 |
| [0002](0002-confidence-gate.md) | Confidence gate for the demo | Accepted, 14/11/2026 |
| [0003](0003-api-contract.md) | Contract-first REST API that only grows | Accepted, 14/11/2026 |
| [0004](0004-storage-and-state.md) | DuckDB in process, log on disk, context in memory | Accepted, 14/11/2026 |
| [0005](0005-web-interface-for-demo.md) | Plain web interface for the demo | Proposed, 14/11/2026 |
| [0006](0006-shared-cause-split.md) | One cause split shared by Watch and Ask | Accepted, 18/11/2026 |
| [0007](0007-answer-contract-additions.md) | Small additions to the Answer shape for Ask | Accepted in part, 19/11/2026 (items 1 and 7) |
| [0008](0008-answer-language.md) | An optional `lang` field in the Answer | Accepted, 19/11/2026 |
| [0009](0009-issue-file-format.md) | Issue file format (resolves D7) | Accepted, 18/11/2026 |
| [0010](0010-dashboard-contract.md) | Contract additions so the dashboard can show every wireframe screen | Accepted, 19/11/2026 |
