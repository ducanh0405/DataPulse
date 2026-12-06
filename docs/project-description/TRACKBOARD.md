# MILO-2 trackboard

Last updated: 21 Nov 2026 (voice merged in PR #8, the document search for spoken dates, Part E still not started with the final deadline on 22 Nov; earlier, 18 Nov: Watch status in Part B and A5, the data set, decisions D9 and D10, B11, C2 and the Ask score; the Owner and Days columns are unchanged). Mark a task done by changing `[ ]` to `[x]`.

Two people: **Bảo** and **Đức Anh**. "milo2" below means Bảo's earlier local folder; everything from it except the transcript and slides is now in this repo. From 15 Nov milo2 is no longer used: all work and tracking happen here. The work list below gives every piece of work an ID (A1, B4, …), where it comes from, an owner and a state. Đức Anh confirmed D1, D2, D3, D5 and D6 on 18 Nov; the work list is not recorded as confirmed.

Fixed dates: early submission 16 Nov 23:59 ICT, final deadline 22 Nov 23:59 ICT (applications stay editable until then). Other dates are our own targets.

| Part | What | Owner | Status |
|---|---|---|---|
| — | Research | Bảo | Done (12 Nov) |
| — | Synthetic data | Bảo | Done (13 Nov) |
| — | Questions to Nestlé | Bảo | Sent 13 Nov; waiting for answers |
| — | Team setup and decisions | Both | Partly decided |
| A | Shared base | Both | In progress: A2 done, A3 first version by Bảo |
| B | Morning check | Đức Anh | In progress (18 Nov): B1 done; B4, B5, B7 done for the demo; B2, B3, B6, B10 in progress; B8, B9 not started; B11 changed to a template; the core is in app/watch/, no runner or API yet; Đức Anh has not yet written his own plan |
| C | Questions | Bảo | In progress: C1, C3, C4 done for the demo; C5 started; C7 in progress (spoken dates fixed 21/11); C6 not started; C2: explain_change exists in app/watch/cause.py but is not wired into Ask yet |
| D | Voice | Bảo | Built for the demo and merged (PR #8, 19/11): D1, D2; honest voice score waits for recordings |
| E | Proof and proposal | Both | Not started (21/11); final deadline 22 Nov 23:59 ICT |

Nothing in parts A to E starts without Bảo's go-ahead for Bảo's items.

## Team setup and decisions

- [x] Match DataPulse against the 28 use cases (`docs/research/research_report.md` §10)
- [x] Agree the product shape: the two pipelines (both, 13 Nov)
- [x] Agree the proposal approach: real problems shown end to end with the product (both, 13 Nov)
- [x] Write the newcomer overview: `README.md`
- [x] D1 one repo in the end; merge only when Bảo says so (Bảo, 13 Nov; confirmed by Đức Anh, 18 Nov)
- [x] D2 use milo2's synthetic data, unchanged before the first submission (Bảo, 13 Nov; confirmed by Đức Anh, 18 Nov)
- [x] D3 build order: morning check, questions by text, voice (13 Nov; confirmed by Đức Anh, 18 Nov)
- [x] D5 use cases: MILO-2 primary, SC-3 and CMS-1 sections (13 Nov; confirmed by Đức Anh, 18 Nov)
- [x] D6 work split with owners per piece of work (Bảo, 13 Nov; confirmed by Đức Anh, 18 Nov)
- [x] Check the synthetic data against the three headline examples (`data/README.md`, status log)
- [x] Confirm an early submission can be edited afterwards: yes (briefing 01:14:51)
- [ ] Đức Anh confirms D1, D2, D3, D5, D6 and the work list (D1, D2, D3, D5, D6 confirmed 18 Nov; the work list not recorded as confirmed)
- [ ] D4 tools: voice decided (Bảo, 15 Nov): chained, speech to text, then the question pipeline, then text to speech; edge-tts for the demo only, Azure Speech and an Azure-hosted model by design. The rest is proposed in ADRs 0001 to 0005, not yet accepted by Bảo
- [x] D8 Bảo builds on `feat/...` branches in this repo, merged by pull request; code rules are `CONTRIBUTING.md`, accepted (Bảo, 15 Nov)
- [x] A rise or fall with no comparison named ("sao tụt vậy", "tăng hay giảm") is answered against both the same period last year and the previous period; the answer says when they disagree (Bảo, 15 Nov)
- [x] Demo language model: Gemini `gemini-3.1-flash-lite` on the AI Studio free tier, synthetic data only; Azure-hosted model by design (Bảo, 15 Nov)
- [x] Monthly numbers: a question without a month gets the latest published month, says so and offers other months; a change in a % number is said in points (Bảo, 15 Nov)
- [x] D9 how Ask says no: every refusal gives why not, the closest thing it can show, and where the information might be (from a fixed table, marked "(ví dụ)" in the demo). A cause is named only when the largest driver explains at least 60% of the change and no driver points the other way (Bảo, 15 Nov; "at least half" changed to 60% on 18 Nov, ADR 0006 accepted 18 Nov)
- [x] Fixes after the honest score (`tests/eval/fix_plan_holdout.md`): when the time in a question does not match the period Ask chose, it confirms first and never answers; "3 tháng gần đây" means the last 3 complete months, and the answer names them; a new set of 10 fresh questions gives the next honest score (Bảo, 15 Nov)
- [x] Every change Ask says is worked out from the figures as shown (at least 3 significant digits), so a reader's own sum gives the same number; the exact values stay in the audit log (Bảo, 15 Nov). Asked of Đức Anh in ADR 0007 item 8
- [x] D10 Alert wording is a template, no model; unclear cause shows factor shares; Ask uses the model only to fill a form (18 Nov)
- [x] D7 issue file format: one JSON file per run day, same shape as `GET /brief`; fields in ADR 0009 (Đức Anh, 18 Nov). Unblocks C2, B10, B11 in design; B6 still has to write the file
- [x] D11 dashboard contract: additive fields for every wireframe screen (`skus`, `cause_split`, `region` filter, `alert_id`, `form`, `headline`, alert detail trend, baseline table and waterfall); ADR 0007 accepted in part (items 1 and 7), ADR 0008 accepted; ADR 0010 (Đức Anh, 19 Nov)
- [ ] Đức Anh writes his own plan for the morning check, including how flagging works underneath (`README.md` §10, item 4)
- [ ] Decide where shared code lives until the merge
- [ ] Decide whether to submit early on 16 Nov (date has passed on 18 Nov; confirm and tick)
- [ ] Choose new names for "Watch" and "Ask"
- [x] Get collaborator access to the DataPulse repo (write access, 15 Nov)
- [x] Reduce the Markdown files from 14 to 7 kept up to date, plus frozen sources (13 Nov)
- [x] Remove the old morning check plan; Đức Anh decides his own (13 Nov)
- [x] Write the merge plan (`README.md` §12)
- [x] Move the overview, task board, assistant rules and research documents into the DataPulse repo, on branch `merge-milo2-docs` (13 Nov)
- [ ] Đức Anh reviews and merges that branch
- [x] Move the data generator, its settings and the data description; output re-generated and checked identical (13 Nov)
- [ ] After the merge: `STATUS.md`, decision records, matching `CLAUDE.md` and `AGENTS.md`
- [ ] Settle the briefing date (DataPulse's design says 11 Nov, the research notes 12 Nov)

## Phase 1 — Research (done)

- [x] Transcribe the 12 Nov briefing and pull key slides
- [x] Briefing notes with timestamps
- [x] Domain research (FMCG, Vietnam market, Milo, Microsoft tools)
- [x] Draft metric spec and driver tree
- [x] Assumptions register
- [x] Open questions for Nestlé, prioritised
- [x] Consolidated research report

## Questions to Nestlé (runs alongside everything)

- [x] Find the channels named in the briefing: BeyondPilot, WhatsApp group (link decoded from the closing slide), support email (address unverified)
- [x] Draft the formal email and the WhatsApp message
- [x] Join the WhatsApp group
- [x] Send the email and post the WhatsApp message (13 Nov)
- [ ] Find out where on BeyondPilot use-case questions are posted
- [ ] Read Nestlé's written answers, expected around Sun 15 Nov (date has passed on 18 Nov; confirm and tick)
- [ ] Update Parts 1, 2 and 3 of `docs/research/assumptions_register.md` together for each answer
- [ ] Attend Final Briefing Day (19 or 20 Nov, tentative)

## Phase 2 — Synthetic data (done)

Output: `scripts/gendata.py`, `config/gendata.toml` (settings and planted incidents), `data/raw/`, `data/answer_key/`. Schema in `data/README.md`.

- [x] Decide the data shape: 6 regions, 4 channels (TT, MT, eCommerce, OOH), 7 SKUs, 1 Jan 2024 to 15 Nov 2026
- [x] Daily sales, distribution, rate of sale and price (195,125 rows in `sales_daily.csv`, from `data/raw/manifest.json`)
- [x] Daily sell-in and distributor stock for TT
- [x] Monthly penetration and share, each with its publication date
- [x] Tết and school-year seasonality
- [x] Promotions calendar (109 promotions) and planned price changes
- [x] Plant incidents: 18 business incidents (I01 to I18 without I13, plus S01) and 5 data problems Q1 to Q5, 23 answer-key rows in `data/answer_key/incidents.csv`; four still open on the last day (I16, I17, I18, Q1)
- [x] Separate answer key for the incidents, plus a list of normal events that must not be flagged
- [x] Label every file as synthetic
- [x] Sanity check: generator self-checks pass; Tết, stock-out, late load and share patterns inspected by hand
- [x] Design rationale for the proposal: `data/README.md`, Part 2

Carried forward: every level in the data is a placeholder; settings change when Nestlé answers.

## Work list

Every piece of work is listed once, with the pipeline step or document it comes from, and one owner. "Step" refers to a box in the two pipelines (`README.md` §6). "F" numbers are the features in DataPulse's product spec (`dac-ta-san-pham.md`). Days are rough estimates, not measurements. Change the State column as work moves: Not started, In progress, Done.

### Part A — Shared base (both pipelines stand on it)

| ID | Work | Comes from | Owner | Days | State |
|---|---|---|---|---|---|
| A1 | Synthetic data and answer key | `scripts/gendata.py`, `config/gendata.toml`, `data/` | Bảo | — | Done |
| A2 | Metric list: each number's Vietnamese and English name, other names people use, formula, allowed filters, how often it updates; mapped to the real columns | Ask step "Validate"; F2; DataPulse `tu-dien-chi-so.md`; `docs/research/assumptions_register.md` Part 3 | Bảo | 0.5 | Done: `app/metrics.yaml` (15 metrics), `config/refusals.yaml`, tests; branch `feat/ask-core` |
| A3 | Loader: reads the data files into one place for both pipelines | Step "Load" in both; F1 | Đức Anh | 0.25 | First version by Bảo for Ask: `app/share/store.py` (load and read; quality checks now live in the same file, see B1); Đức Anh to take over |
| A4 | Record of every alert and every answer, traceable to source rows | Step "Audit log" in both; F13 | Bảo | 0.25 | In progress: Ask writes one JSON line per question to `logs/` (`app/share/audit.py`), with the queries behind each answer; Watch writes its alerts, weak signals and brief through the same writer (`app/watch/brief.py`) |
| A5 | "Sure enough?" rule: when to send, when to stay silent, when to refuse | Step "Gate" in both; DataPulse `datapulse.md` §3 | Đức Anh | 0.5 | In progress (18 Nov): `app/gate.py` has the gate (λ = 2, at least 2 of the 3 baselines agree) and `promo_overlaps` and `promo_expected`, used by Watch (`app/watch/baseline.py`, `app/watch/brief.py`); Watch writes the audit log (alert, weak_signal and brief records, `app/watch/brief.py` through `app/share/audit.py`); `gate.py` only decides |

### Part B — Morning check (the first pipeline)

The rows below are what the morning check has to deliver, taken from the agreed pipeline. **How it is built, in what order, and whether the rows are split differently is Đức Anh's decision**; he writes his own plan. The days are placeholders until he does.

| ID | Work | Comes from | Owner | Days | State |
|---|---|---|---|---|---|
| B1 | Quality check: missing days, days loaded twice, impossible values, unknown codes; on failure exclude the faulty source and report it in one line; clean sources keep running | Step "Quality check"; F1 | Đức Anh | 0.5 | Done: `check_quality` and `quality_gate` in `app/share/store.py`, tests in `tests/test_quality.py`. Each fault is read around by kind and reported in one line (agreed 17 Nov, docstring of `app/share/store.py`): a day loaded twice keeps one copy; an unknown code keeps its rows in totals and leaves them out only of a read by that code (Ask); Watch goes further (18 Nov, Q2): a week holding a day with an unknown code of a region and channel leaves that region and channel (every SKU and distributor) out as "chưa đánh giá được" and out of history, and the brief still names the code; the whole region and channel because no table maps the code to its SKU (`weekly_scope` in `app/watch/baseline.py`); an impossible value or units written as cartons spoil only their own columns; a faulty distributor goes out of the whole read; a faulty region or channel loses its bad days. Used by `build_brief` (`app/watch/brief.py`); no runner or API yet. I04 late load cannot be detected from rows; Q3 unit mix-up is caught by the unit-price rule (price over 5x the median) |
| B2 | Day-by-day runner that sees only the past, and the normal level for each series: weekday, Tết by lunar date, school calendar, recorded promotions, price changes | Step "Compare"; F3 | Đức Anh | 1 | In progress (18 Nov): `app/watch/baseline.py` has the three baselines (yoy Tết to Tết, l4w, seasonal), Tết weeks left out of history, weeks with a promotion kept out of history, and the net price watched as its own series (`app/watch/brief.py`). Missing: the school calendar (nothing in `app/watch/`) and a day-by-day runner; `build_brief` takes the last full week before the run date. `min_pct`, `k_sigma` and `sigma_weeks` in `config/demo.toml` are placeholders, kept as provisional until the Watch scorecard exists (Đức Anh, 18 Nov) |
| B3 | Scoring against the answer key, built before the flagging rules | Answer key (`data/answer_key/`) | Đức Anh | 0.5 | In progress (18 Nov): `tests/test_watch.py` checks that I16, I17 and I18 are found in the brief for the week 9 to 15 Nov, at most 3 incidents, no incident in the Tết 2026 week, and that the missing NPP-HCMC-01 data is reported as data, not as a drop; Q2 (18 Nov): the unknown code is named and Mekong TT is "chưa đánh giá được" in its weeks, with no false RTD-180 drop (`tests/test_watch_incidents.py`); no separate scorecard script yet |
| B4 | Flagging unusual moves: one-day, several-day, slow drift | Step "Flag"; F3 | Đức Anh | 1 | Done for the demo: weekly comparison against the three baselines with the threshold max(min_pct, k_sigma × sigma) (`app/watch/baseline.py`) and the 2-of-3 gate (`app/gate.py`); no one-day or slow-drift detection yet |
| B5 | Cause split: fewer shops buying, less sold per shop, or price; then by region, channel, product | Step "Explain"; F4 | Đức Anh | 0.5 | Done for the demo (core): `explain_change` in `app/watch/cause.py` splits a change into outlets buying, units per buying outlet and net price; the cause is clear when the largest share is at least 60% and no share is negative (ADR 0006 accepted 18 Nov); Watch now has a "where" split for the alert detail waterfall, by distributor or by SKU (ADR 0010, 19 Nov, built in the issue file); Ask's split by region, channel or product is still not wired (`by` is not used by `explain_change`) |
| B6 | Merge related alerts into one issue, rank by money at stake, write the daily issue file | Step "Morning brief" | Đức Anh | 0.5 | In progress (18 Nov): `build_brief` (`app/watch/brief.py`) merges flagged series of one region, channel, metric, direction and start week into one incident, ranks by `gap_vnd`, keeps at most 3 and says "đang mở từ tuần X" (looks back at most 12 weeks); no issue file is written yet: the format is fixed by ADR 0009 (D7, 18 Nov); the writer is built (`app/watch/issues.py`, 19 Nov), and so are the alert detail fields: `charts.trend`, the baseline table `baseline_items` and the `charts.breakdown` waterfall (ADR 0010); the evidence CSV is not built; money at stake is one week's gap, not multiplied by days open |
| B7 | Suggested next step for each kind of cause, from a fixed table | Step "Morning brief"; F5; DataPulse `tu-dien-chi-so.md` §4 | Đức Anh | 0.25 | Done for the demo: the table `_ACTIONS` in `app/watch/cause.py` (from `tu-dien-chi-so.md` §4), used by `app/watch/brief.py`; when the cause is not clear no suggested step is printed. The step for fewer buying outlets now names the distributor with the largest move in buying outlets (TT, `_npp_behind`), or says "tại đầu mối kênh" when the rows name none (MT, eCommerce, OOH; the 16 Nov brief does so for Hanoi MT); fixed 18 Nov. The 16 Nov brief prints no distributor code yet: the Southeast TT incident (I17) is held back by the cause rule (units per buying outlet −0,5%), so it carries no step; `_npp_behind` itself returns NPP-Southeast-01 for it, as in the answer key (`tests/test_watch.py`) |
| B8 | Monthly share and penetration handled apart from daily numbers, always shown "as of" their period | Slow numbers are monthly (`CLAUDE.md`, facts) | Đức Anh | 0.25 | Not started |
| B9 | Early warning when distributor stock is running out (the SC-3 part) | `data/README.md` fit check; `README.md` §8 | Đức Anh | 0.5 | Not started |
| B10 | Brief on screen: at most three issues, each with cause, evidence, suggested step | Step "Morning brief"; F6 | Đức Anh | 0.75 | In progress (18 Nov): `build_brief` returns the brief text (`Brief.text`, `app/watch/brief.py`) with at most 3 incidents, each with cause and suggested step (or the shares of the three factors when the cause is not clear), data-problem lines, a source line ("Nguồn: Doanh số đến 15/11") with a "dữ liệu chưa cập nhật" warning when the data is stale (no "no incident" claim then), a line counting the weak signals with the first 3 log codes, and moves matched to a promotion; the text shows no evidence list; no screen, runner or API (the interface is not chosen, `demo-tro-ly-giong-noi.md`) |
| B11 | Wording of alerts by the language model, and a check that every figure in the text matches the computed one; Vietnamese and English | milo2 Phase 4; rule "numbers from code, words from the model" | Đức Anh | 1 | Changed 18 Nov: alert wording is a fill-in-the-numbers template, no language model (`scripts/dac-ta-ban-tin-sang.md` section 3.8; `app/watch/brief.py`); the brief comes out in Vietnamese or English, chosen by the `lang` argument of `build_brief` or `[language] default` in the config (the same source as Ask), default `vi`; the text is still a template, no model (18 Nov: this reverses the earlier "Vietnamese only" decision, at the project user's request; Vietnamese and English confirmed by Đức Anh, 18 Nov; Bảo to confirm); when the cause is not clear the sentence shows the share of each factor. Ask uses the model only to fill a form |

### Part C — Questions (the second pipeline)

| ID | Work | Comes from | Owner | Days | State |
|---|---|---|---|---|---|
| C1 | Number lookup: one tested function that answers "this number, this period, these filters, compared with what" | Step "Run tool"; F7 | Bảo | 1 | Done: `query_metric` (`app/share/tools.py`) for all 15 metrics: sums, ratios, levels read on the last day, numeric distribution, monthly panel and share (worked out again from values, latest published month by default); `to_answer` (`app/ask/answer.py`) gives the contract's Answer shape with a template sentence; 129 tests |
| C2 | "Why did it change?": calls the cause split from B5 for any region, channel or product | Step "Run tool"; F4 | Bảo | 0.5 | In progress (18 Nov): `explain_change` and `CauseSplit` exist in `app/watch/cause.py` (ADR 0006 accepted 18 Nov); it works on totals given by the caller, with no split by region, channel or product. Not wired into Ask: `_why_note` in `app/ask/assistant.py` still returns a stand-in sentence. Wiring into Ask still open |
| C3 | Understanding the question: the model picks a tool and fills in a form; follow-up questions keep the earlier context | Step "Understand"; F7 | Bảo | 0.75 | Done for the demo: the model (`gemini-3.1-flash-lite`, free tier, synthetic data only) fills a form whose fields are fixed lists from `metrics.yaml` (`app/ask/understand.py`, `app/share/llm.py`); follow-ups merge with the previous turn (`app/ask/assistant.py`). Score on the 32 test questions: 32 of 32 after fixes made by looking at them (`tests/eval/results/`); a fresh set of 10 is next for an honest score |
| C4 | Refusals with a reason: outside the project's data, unknown metric or filter, weak evidence | Steps "Refuse"; F12 | Bảo | 0.25 | Done for the demo: refusals in three parts from `config/refusals.yaml` (new kind `not_measured`), questions back with `clarify` (ADR 0007 item 7), the closest question offered first, `service_unavailable` when the model is down |
| C5 | Chart rules written in code: line over time, bars by category, waterfall for causes, one big number | Step "Answer"; F8 | Bảo | 0.5 | In progress: all four types (`number`, `bar_h`, `line`, `waterfall`) exist in `app/share/charts.py`; Watch does not call them yet |
| C6 | Chat screen: what was understood, the answer, table, chart, source | Step "Answer"; F7 | Bảo | 0.5 | Not started |
| C7 | Fictional company documents (brand plan, promotion calendar, region list, metric definitions) and questions about them, answered with the document name | F9; DataPulse `dac-ta-du-lieu-demo.md` §6 | Bảo | 0.5 | In progress (16 Nov): two documents in `kb/` (promotion calendar, metric definitions); search by section in plain code (`app/ask/docs.py`), the best section quoted word for word with its name (`app/ask/doc_answer.py`). Spoken dates (21/11): a month said aloud ("tháng mười một năm 2026", "tháng 11 năm 2026") is written as the documents write it ("tháng 11/2026") before the search, and a section whose heading the question writes in full is found even when the rest of the question has words it lacks ("tháng 3/2026 ở miền Bắc"); `written_dates` in `app/ask/docs.py`. Still wrong: a month with no section of its own written with its year ("tháng 12/2026") lands on another month's table, because the "12" of a day in that table matches; "tháng 12" without the year still gets the calendar's opening lines. Not written: brand plan, region list. Not scored yet on fresh document questions |
| C8 | On-demand report, such as a weekly page for one region | F11 | Bảo | 0.5 | Optional; first to be cut |

#### Bảo's plan for Ask (the order Part C is built in)

Agreed with Bảo, 15 Nov. One step at a time; each step is explained, then done after Bảo's OK.

| # | Step | Work items | State |
|---|---|---|---|
| 0 | Decisions: chained voice, how Ask says no, design rules | D4 (voice), D9 | Done |
| 1 | Metric list | A2 | Done: `app/metrics.yaml`, `config/refusals.yaml` |
| 2 | Number lookup | C1 | Done: `query_metric` for all 15 metrics, `to_answer` |
| 3 | About 30 test questions, written before the harness | — | Done: 32 in `tests/eval/ask_questions.yaml`, each with `expected` |
| 4 | Harness: the model fills a form, code checks it, runs the lookup, answers, asks back or refuses; audit log | C3, C4, A4 | Done for the demo: `app/ask/assistant.py`, `app/ask/understand.py`, `app/share/llm.py`, `app/share/audit.py` |
| 5 | Score and fix | — | 32 of 32 on the first set after fixes (flattering). Honest score on 10 fresh questions: **5 of 10** (15 Nov, `tests/eval/results/holdout-20261115-1952.md`); 2 of the 5 misses showed a wrong number. Fixes in `tests/eval/fix_plan_holdout.md`: 1 (time check), 2 (named dates), 3 (no guessing), 4 (keep the turn), 5 (several values named) 5b (wording of rows) all 10 done 15 Nov, plus 5b (wording of rows) and 5c (changes from the figures as shown). Next: 10 more fresh questions for a new honest score (D-c). Latest score: **17 of 20** on `tests/eval/holdout_questions.yaml` (16 Nov 21:10, `tests/eval/results/holdout-20261116-211041.md`); its 3 misses (h05, h06, h11) are harness gaps that showed a wrong number |
| 6 | Voice trial | D1, D2 | Built and merged (PR #8, 19 Nov), Vietnamese and English; trial questions in `tests/eval/voice_questions.yaml`; the honest voice score waits for recordings |
| 7 | Company documents | C7 | In progress: search and quoting built 16 Nov; spoken dates fixed 21 Nov; fresh questions and a score next |

Also needed for the demo, after step 5: the chat screen (C6) and the chart rules still missing (C5). C2 ("why" split): `explain_change` exists in `app/watch/cause.py` (ADR 0006 accepted 18 Nov) but is not wired into Ask; wiring into Ask still open. Until then Ask shows the numbers and says the split is not in this version.

### Part D — Voice

| ID | Work | Comes from | Owner | Days | State |
|---|---|---|---|---|---|
| D1 | Spoken question to text, in Vietnamese; shows "what I understood" before answering | Step "Speech to text"; F10 | Bảo | 0.5 | Done for the demo (19/11, PR #8): `POST /speech/transcribe`, Vietnamese and English; the page (`dashboard/voice/`) shows what was heard (editable) and understood before the answer |
| D2 | Short spoken answer | Step "Answer"; F10 | Bảo | 0.5 | Done for the demo (19/11, PR #8): `speech.text` (app/share/spoken.py) read by `GET /speech/{log_id}`, edge-tts, Vietnamese and English |

### Part E — Proof and proposal

| ID | Work | Comes from | Owner | Days | State |
|---|---|---|---|---|---|
| E1 | Final scorecard: thresholds set on 2025 only, 2026 scored once, second random seed; misses reported | Answer key; `README.md` §11 (risk of tuning to our own key) | Đức Anh | 0.5 | Not started |
| E2 | Demo put online with a link | Submission form | Đức Anh | 0.25 | Not started |
| E3 | Demo script and video, about three minutes | DataPulse `demo-tro-ly-giong-noi.md` §6 | Bảo | 1 | Not started |
| E3b | Explainer website for the judges, Vietnamese and English: the problem, Watch, Ask, the metric ontology, trust rules, results, architecture, cost estimate, pilot; every figure from the project's code (`scripts/dump_site_data.py`) | Bảo's request, 21 Nov | Bảo | 0.5 | In progress (21 Nov): built in `site/` on branch `feat/site`; deploy on Vercel by Bảo |
| E4 | Proposal: the problem, the examples with their basis, how the product solves each | `README.md` §3, §7; `docs/research/` | Bảo | 1 | Not started |
| E5 | Proposal: CMS-1 section | `docs/research/research_report.md` §10 | Bảo | 0.25 | Not started |
| E6 | Proposal: SC-3 section | `data/README.md` fit check; B9 | Đức Anh | 0.25 | Not started |
| E7 | Proposal: measured results | E1 | Đức Anh | 0.25 | Not started |
| E8 | Proposal: running cost and indicative pricing | Briefing: cost is "one of the biggest measures" | Đức Anh | 0.25 | Not started |
| E9 | Proposal: pilot plan, data protection | DataPulse `milo2-thuc-te-va-voice.md` §5; `datapulse.md` §7 | Đức Anh | 0.25 | Not started |
| E10 | Assemble the PDF, fill the form, submit; early on 16 Nov, final on 21 Nov | Programme rules | Bảo | 0.5 | Not started |
| E11 | Follow up Nestlé's answers and update the assumptions | `docs/research/assumptions_register.md` Part 2 | Bảo | as needed | Waiting |

### Totals

| | Bảo | Đức Anh |
|---|---|---|
| Part A | 0.75 | 0.75 |
| Part B | — | 6.75 |
| Part C | 4 (4.5 with C8) | — |
| Part D | 1 | — |
| Part E | 2.75 | 1.75 |
| **Total** | **8.5** | **9.25** |

Đức Anh is slightly heavier. If either side falls behind, the first things to move are B10 (brief on screen, to Bảo) or C7 (company documents, to Đức Anh).

## The contract between the two halves

D7 is decided (Đức Anh, 18 Nov): the issue file format is fixed by ADR 0009 (`docs/adr/0009-issue-file-format.md`). C2 and B10 both read what B5 and B6 produce, so both can build against it.

1. **Data schema:** `data/README.md` as it stands.
2. **Issue file (B6):** one file per run day. Fields to agree: issue id, metric, scope (region, channel, product), period, size of the move, money at stake, cause split, evidence, confidence, suggested action, source rows.
3. **Functions:** the number lookup (C1) and the cause split (B5).
4. **Metric list (A2):** column names from the data schema.

What can start before D7 is settled: A2 and C1 need only the data; B1 to B3 need only the data and the answer key.

The data generator is in this repo, so each person runs `python3 scripts/gendata.py` and builds against identical data.

## Day by day

Dates are targets, not commitments, and assume both accept the split.

| Day | Bảo | Đức Anh | Together |
|---|---|---|---|
| Fri 13 | Finish the milo2 folder | — | — |
| Sat 14 | A2, C1 | A3, B1, B2, B3 | Settle D4 and D7. Send Đức Anh the data |
| Sun 15 | C3, C4, C5, C6 by text | B4, B5, B6; first scorecard | Read Nestlé's answers if they arrive |
| Mon 16 | C2; A4; E4 first version; E10 | A5, B10, E2 | **Early submission by 23:59** |
| Tue 17 | C7; D1 | B7, B8, B9 | — |
| Wed 18 | D2; E5 | B11 | — |
| Thu 19 | Run the demo script twice by voice without error | E1; apply feedback | Final Briefing Day (19 or 20 Nov, tentative). Feature freeze at night |
| Fri 20 | E3 | E6, E7, E8, E9 | Review each other's part |
| Sat 21 | E4 final; E10 | Final check of the demo link | **Submit; status must read "Submitted"** |
| Sun 22 | — | — | Spare day. Deadline 23:59 |

## What gets cut if time runs short, in this order

1. On-demand report ("make a weekly report for the Mekong region").
2. Spoken answers (keep spoken questions).
3. Questions about company documents.
4. SC-3 in the demo (keep its section in the PDF).
5. Spoken questions (keep text).

Never cut: the morning brief from real engine output, the scorecard, asking by text with refusals, the synthetic-data label on every screen.
