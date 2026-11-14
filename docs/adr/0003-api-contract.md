# 0003. Contract-first REST API that only grows

Status: accepted, 14/11/2026

## Context
The interface technology is not chosen (ADR 0001), and the core must serve whatever is chosen, plus Teams later. The interface and the core will be built at the same time, so they need an agreed shape for every response before either is finished.

## Decision
- REST with JSON under `/api/v1`. The contract is in [api-contract.md](../api-docs/api-contract.md).
- Additive only inside a version: new endpoints and new optional fields. Renaming, removing or changing the meaning of a field needs `/api/v2` and an ADR.
- The pydantic models in `app/schemas.py` become the source of truth, and FastAPI generates the OpenAPI document from them.
- Charts are returned as data, not pictures.
- A refusal is a normal 200 answer with a `status`. HTTP errors are for broken requests and broken services.
- Speech is fetched by log id, so the system only reads aloud what it logged.

## Alternatives considered
- GraphQL: more machinery than nine endpoints need.
- WebSocket streaming: may come later to cut voice delay; not needed to start.
- Server-rendered pages: ties the interface to the core.

## Consequences
- Sample responses in `tests/` act as contract tests.
- The interface can be built against those samples before the core is finished.
- The hand-written contract shrinks once the generated one exists.
