# Plan: improve the harness, not the model

16/11/2026. A plan only: each step waits for Bảo's OK. ALL DATA IS SYNTHETIC.

## Why this direction

Gemini (`gemini-3.1-flash-lite`) is only for the demo; the product is proposed on an Azure
model, not chosen yet. So the work goes where it survives a model change:

- **The harness and the lookups** (code): periods, comparisons, filters, the checks on the
  question text, the answer sentences, the number checks. Same for every model.
- **The model** fills a form. Its prompt is kept small and plain; we do not tune wording
  to Gemini's habits.

Two numbers tell them apart (`scripts/eval_ask.py`, since 16/11):

| Number | What it rates | Depends on the model |
|---|---|---|
| Replay: every question with the right form, no model, no requests | Harness and lookups | No |
| Live score: the real model reads the question | The whole chain | Yes |

Each live miss is labelled **harness gap** (the replay misses too: our code) or **model
misread** (the replay is right: the model filled the form wrong and no code check caught
it). A model misread is still worth a code check on the question text when one can catch
it, because that check works for any model. A live score is quoted with its model's name,
never as the product's score.

## Steps, in order

| # | Step | Kind | Depends on the model |
|---|---|---|---|
| 1 | Honest score on h11–h20 with causes: done 16/11 on `gemini-3.5-flash-lite`, 5/10, 2 wrong numbers shown (both harness gaps). No 3.1 run now: the model comparison is made at the end (step 7), Bảo 16/11 | Measure | Score yes, causes no |
| 2 | Fix the two wrong numbers: h16/h17 household quarter compared with the quarter before, not August (done 16/11); h11 "theo tuần" said to be missing, not dropped (done 16/11). h15: done in step 4 | Harness | No |
| 3 | q06 rule: a level metric (stock, days of stock, distribution) with no time means the latest day, and the answer says so (approved; done 16/11, h14). Also done 16/11: a province or city in the question is refused by code (h19) | Harness | No |
| 4 | More code checks on the question text. Done 16/11: h15 (several brands one row each, never added up; pick one of the named when rows are needed twice); h12 ("so vs" between two numbers is not a comparison of time); a region, channel, product, area or brand the question names must be filtered, or Ask confirms (no false alarm on the 52 questions). Not done: the reverse (a filter the question never names): it shows in the answer's label, and the model sometimes infers one rightly (TT for sales next to sell-in, h12) | Harness | No: catches misreads from any model |
| 5 | Company documents (`kb/`) into Ask (q29, q32). Changed 16/11 (Bảo): not the whole document in the prompt, which cannot work for a company's real documents. (a) Search in plain code, `app/ask/docs.py`: sections cut by headings, matched on words with the other names of the metric list; done 16/11. (b) Ask quotes the best section word for word, with the document and section named, and names the other sections found as "see also"; the model writes nothing; nothing found is said (`no_document`), with the documents Ask has: done 16/11 (`app/ask/doc_answer.py`). (c) Score q29, q32 and a few new document questions. Limits: word matching misses a question in other words than the document's (search by meaning would be Azure AI Search, same file to swap); two documents do not prove it at scale | Harness | No |
| 6 | English E1–E3 (`plan-english.md`): language recognised by code, all wording in vi and en, English time patterns in the checks | Harness | E1, E2 no; E3 a little |
| 7 | Show it fits Azure **without an Azure key** (we may never get one, Bảo 16/11): (a) the replay score, which needs no model; (b) at the end, once the harness is good: a fresh set no fix has seen (kept unseen until then) scored on two or more different models with no change between, showing the harness gaps are the same and the checks catch each model's misreads; (c) a short note that the model is only asked for one JSON form, which Azure's models can return. If a key comes, add one file next to `app/share/llm.py` and run every set once | Evidence | That is the point |

Step 5, state on 16/11: honest score on 10 fresh document questions (`tests/eval/document_questions.yaml`, d01–d10) on `gemini-3.1-flash-lite`: **3 of 10**, no wrong section quoted, no wrong number shown; 6 of the 7 misses are harness gaps (`tests/eval/results/document-20261116-201346.md`). Safe, but weak. Two fixes are **parked** (Bảo 16/11: English first, to have a demo): (1) the promotion calendar as a lookup on the promotions table (rows filtered by channel, region, product, kind and time), not as a document: d01, d02, d03; (2) more forgiving matching for prose documents (everyday words such as "promo", "deal", "KM"; example numbers and chat words not counted against a match): d05, d06. Any fix makes d01–d10 practice questions. Bảo's first 10 pasted questions (nearly all need a document Ask does not have) were replaced in the file and never scored.

Waiting on others, not in this plan: the "why" split (C2, ADR 0006, Đức Anh); a breakdown by
week (h11, needs Bảo's OK); the brand plan and the region list (Bảo and Đức Anh).

## Unknown

Which Azure model, and whether Nestlé approves it for real data: unknown. Ask Đức Anh or
Nestlé. Azure offers OpenAI models with structured output like the one we use, so the
form should carry over; that is to be checked on the real model, not assumed.
