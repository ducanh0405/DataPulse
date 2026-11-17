# Plan: Ask in English as well as Vietnamese

16/11/2026. A plan only: nothing is built until Bảo says go. ALL DATA IS SYNTHETIC.

## 1. The idea in plain words

Ask has two halves: **understanding** the question (the model fills a form) and **saying** the answer (code writes the sentence from fixed templates and checks every number). English touches both halves, plus the documents, the screen and the voice.

The good news: the hard part is language-free. The form, the lookups, the checks and the numbers are the same in both languages. Only the words around them change. And the metric list was built for this: every metric, region, channel and product already has a Vietnamese and an English name, and the refusals have English text.

## 2. Where Vietnamese is fixed today

| Part | State | Work for English |
|---|---|---|
| Names of metrics, regions, channels, products, comparisons (`app/metrics.yaml`) | Vietnamese and English | None |
| Refusals (`config/refusals.yaml`) | Vietnamese and English | None |
| Units ("điểm bán", "lần / hộ mua", "tỷ đồng") | Vietnamese only | English units |
| Number format | Vietnamese (1.066,54) | English (1,066.54), "billion VND" for "tỷ đồng" |
| Answer sentences (`app/ask/answer.py`): change, highest and lowest, rows, cut-offs, notes | Vietnamese only, written inside the code | All templates in both languages, in one file |
| Ask-backs, confirmations, "Thực ra…", "Còn tùy…" (`app/ask/assistant.py`) | Vietnamese only | Same |
| Period labels (`app/share/periods.py`) | Mostly both; some only Vietnamese | Finish |
| Understanding: the model's instructions | English, with Vietnamese examples | Say questions may be English; add English examples |
| The code checks on the question text: times ("T9", "2-8/11", "3 tháng gần đây"), period words, comparison phrases | Vietnamese only | English patterns: "Oct", "Nov 2–8", "week 45", "last 3 months", "vs last week" |
| Company documents (`kb/`) | Vietnamese only | English versions |
| API contract | No language field | Ask Đức Anh: a `lang` field (new ADR) |
| Screen (C6), voice (step 6) | Not built | Build both languages in from the start |
| Test questions | 52, all Vietnamese | A fresh English set, scored once for an honest number |

## 3. Decisions for Bảo

1. **Who uses English, and why?** Unknown to me. If it is for the judges (who may not read Vietnamese), the demo video and the screen matter most. If it is for English-speaking Nestlé managers, typed questions in English matter most. This sets the order of the steps below.
2. **How the language is chosen.** Recommended: **a switch on the screen (VI / EN), remembered for the conversation.** Detecting it from each question is unreliable here: Vietnamese users type many English words ("share value T9 MT vs TT"), so "mostly English words" does not mean "wants English". Option: the switch sets the answer language, and Ask understands both whatever the switch says.
3. **Mixed questions.** Recommended: understand Vietnamese, English and mixed questions in both modes; only the answer language follows the switch.
4. **Documents.** Recommended: an English version of each document (the calendar is generated, so it costs nothing; the definitions are written by hand). Answers quote the document in the answer's language.
5. **Voice in English for the demo.** Recommended: not for the demo. Voice is optional and not the headline; English voice can follow the Vietnamese one with the same design (Azure Speech has both).

## 3b. Bảo's decisions (16/11)

1. Typed English questions first; the screen and the demo video later.
2. Ask recognises the language itself, like ChatGPT or Claude: no switch. A country
   setting in `config/demo.toml` (Vietnam: Vietnamese) is the default when a question is
   too short to tell.
3. Mixed questions are understood whatever the language; the answer follows the
   language detected.
4. Voice waits.

How the language is recognised (proposed, plain code, no model call): Vietnamese
diacritics, or Vietnamese words typed without them ("so voi", "thang", "bao nhieu",
"ko"), mean Vietnamese; otherwise English. A question too short to tell ("Q3?", "MT?")
keeps the conversation's language, or the country default for a new conversation.
"answer in English" / "trả lời tiếng Việt" switches the conversation's language. English
jargon inside a Vietnamese sentence ("share value T9 MT vs TT theo kênh") stays Vietnamese.

## 4. Steps (each one small, with tests; one at a time)

| # | Step | Size (my estimate) |
|---|---|---|
| E1 | **Done 16/11** (`app/ask/language.py`, `config/language.yaml`, ADR 0008 proposed; the sentences are still Vietnamese until E2). Recognise the language (rule above), keep it with the conversation, country default in `config/demo.toml`, write it to the audit log. Propose an optional `lang` in the Answer to Đức Anh as ADR 0008 | 2–3 hours |
| E2 | **Changed 16/11 (Bảo's OK): no `config/wording.yaml`.** Most sentences are built by code with logic inside (word order, tăng/giảm, điểm %), so they do not fit a list of fixed templates; moving them would mean rewriting the sentence code in the last week. Instead the Vietnamese code stays as it is and each sentence gets its English form beside it (`say(vi, en)` in `app/share/wording.py`), chosen by the language from E1. Safety net: `tests/golden/answers_vi.json` holds the Vietnamese answer to all 62 test questions and `tests/test_wording.py` keeps each one identical, and checks that the English answer writes the same figures. **E2a done 16/11:** number format (1,066.54), units (billion VND, outlets), dates (2 Nov–8 Nov 2026), names, period labels, tables, charts, sources and the answer sentences of `app/ask/answer.py`. **E2b done 16/11:** what Ask says around the answer in `app/ask/assistant.py` (questions back, confirmations, "Thực ra…", refusals, suggestions, the spoken text) and the document answers. A test checks that no string of an English answer holds Vietnamese, except the titles of the company documents. Left: the documents themselves are Vietnamese, so an English answer quotes them in Vietnamese and says so (E5); and the document search matches Vietnamese words, so an English document question mostly finds nothing. Original plan: Every sentence in both languages: move all templates from `answer.py` and `assistant.py` into one file (`config/wording.yaml`), add English units and number format. A test checks every template exists in both, and that the **numbers in the Vietnamese and the English answer are the same** | half a day |
| E3 | **Done 16/11.** Code checks: English times (`Nov 2-8`, `2 to 8 Nov`, `12 Nov`, `Oct 2025`, `week 45`, `Q3 2025`, `last 3 months`, `last 4 weeks`, `last 7 days`; a/b is read as day/month), comparison phrases (`vs last year`, `compared to Q2`, `week on week`), `by week / weekly / daily`; English names and period words added to `app/metrics.yaml`; a few English examples in the model's instructions (same form for both languages). Not read: `H1`, `first half`, `3rd quarter`, US month/day order. Original plan: Understanding English: English words in `metrics.yaml` where missing, English time patterns and comparison phrases in the code checks, English examples in the instructions | half a day |
| E4 | **Scored once 16/11** on `gemini-3.1-flash-lite` (`tests/eval/results/english-20261116-213316.md`): scorer **5 of 10**, 1 wrong number shown (e03: compared with the week before, not last year), 4 safe misses. The questions were written by a Claude session in the repo, not a separate chat: not fully independent. **Checked by hand, the answer language: 4 of the 10 answers are in Vietnamese** (e01, e03, e04, e08): an English sentence with a Vietnamese place or product name typed without accents ("goi 22g", "Mien Tay", "Ha Noi", "hop 180 giam duong") or with them ("bột 285g") is read as Vietnamese by the E1 rule. The scorer does not check the language; with it, **4 of 10**. **Fixed 17/11** (after the score, which stands): names of places, channels and products (`app/metrics.yaml`) are set aside before the language is told, and "wk" counts as English; all 10 English questions and every Vietnamese one are now recognised (tests/test_language.py). Original plan: English test questions: about 10–15, generated in a separate chat with the English prompt in `tests/eval/question_prompts.md` (section 3), expected parts written before scoring, scored once (about 15 requests) | 1 hour plus the score |
| E5 | English versions of the company documents | 1–2 hours |
| E6 | Screen and voice: both languages from the start, when C6 and step 6 are built | with C6 and step 6 |

Order: E1, E2, E3, E4 (the honest English score), then E5; E6 later (Bảo, 16/11). All after the honest score on h11–h20, since each changes Ask. E2 first because it also makes the Vietnamese sentences easier to read and change.

## 5. Risks

- **E2 is a change across most of the answer code.** It must not change any Vietnamese sentence by accident: the tests compare the Vietnamese texts before and after, word for word.
- **English time words open new ways to misread** ("last week" vs "the last week", "this quarter" in a fiscal sense). The time and period-word checks are the safety net; the English test set is where we find out.
- **Quota:** the free tier allows 500 requests a day. E3 and E4 need about 50 more for checks and scores.
