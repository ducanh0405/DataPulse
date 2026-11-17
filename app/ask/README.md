# app/ask/

Ask mode: understand the question, look up numbers or search the company documents, then answer, ask back or refuse. Uses the shared code in [`../share/`](../share/README.md).

| Module | Purpose |
|---|---|
| `assistant.py` | One fixed path per question (C3, C4): understand, check, run, then answer / ask back / refuse, then log |
| `understand.py` | Understands the question (C3): the model fills a form and code checks it; every field comes from the fixed lists in `metrics.yaml` and `config/refusals.yaml` |
| `language.py` | Detects whether a question is in Vietnamese or English (step E1), in plain code with no model call |
| `answer.py` | Turns a lookup result (`Lookup`) into the Answer shape of the API contract, with template sentences; `fmt` is the only way a number is written for the user |
| `docs.py` | Searches the company documents in `kb/` (C7, F9): cut by heading, ranked with BM25, no model call |
| `doc_answer.py` | Answers from the company documents (C7, F9): quotes the best-matching section word for word and names the document; the model writes nothing |
