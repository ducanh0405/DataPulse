# 0008. An optional `lang` field in the Answer

Status: accepted, 19/11/2026 (Đức Anh). Proposed by Bảo, 16/11/2026. `lang` is now in the contract (ADR 0010).

Note, 19/11/2026: the line under "State on `feat/ask-core`" saying the text stays Vietnamese until step E2 may be stale, because `app/ask/answer.py` says each sentence has both forms. The rule text is not changed.

## Context

Ask is to answer in English as well as Vietnamese (`docs/notes/plan-english.md`). Bảo's decision (16/11): no language switch on the screen; Ask recognises the language of each question itself, the way a chat assistant does.

The recognition is plain code, not the model (`app/ask/language.py`, word lists in `config/language.yaml`):

- Vietnamese accents, or Vietnamese words typed without accents, mean Vietnamese, also next to English jargon ("share value T9 MT vs TT theo kênh").
- English words that are not trade jargon mean English.
- A question with neither ("Q3?", "MT?") keeps the conversation's language; a new conversation takes the default in `config/demo.toml` (`[language] default`, Vietnam: `vi`).
- "answer in English" / "trả lời tiếng Việt" switches the conversation, and that choice stays until the user asks for the other language, whatever language the next questions are typed in.

The screen needs to know the language of an answer to label its own parts (buttons, table headings it adds, the voice it reads with).

## Proposal

Add one optional field to the Answer of `POST /ask`:

| Field | Type | Meaning |
|---|---|---|
| `lang` | string | `vi` or `en`: the language of `text`, `speech.text`, `refusal.message` and `suggestions` |

It is additive, so it fits v1 ("the contract only grows"). A client that does not know it loses nothing.

Not proposed: a `lang` field in the request. The language comes from the question. If the screen later wants to force a language, an optional request field can be added the same way.

## State on `feat/ask-core`

Ask already returns `lang` and writes it to the audit log (`params.lang`). Until the sentences exist in both languages (plan-english step E2) the text is Vietnamese whatever `lang` says.

## Consequences

- The screen can pick its labels and the text-to-speech voice from `lang`.
- A wrong guess is possible on a short question with no previous turn; it then takes the default.
