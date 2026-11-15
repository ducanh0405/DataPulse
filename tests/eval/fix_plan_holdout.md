# Fix plan after the honest score (Ask plan step 5)

15/11/2026. ALL DATA IS SYNTHETIC. The honest score on 10 fresh questions was **5 of 10**
(`results/holdout-20261115-1952.md`). This plan says why each miss happened, what to change
and in what order. All fixes built on 15/11 (Bảo: "just do it all" for 8–10). Decisions D-a, D-b, D-c taken 15/11.

## What the misses have in common

Trust matters most, and the worst misses are the ones where Ask **showed a wrong number
as if it were right** (h01, h06). Three gaps cause them:

1. **The form cannot hold what the user said.** "tuần 2-8/11" has no slot (the form takes
   only period words and months), so the model picked the nearest thing it had,
   "2026-11", and Ask answered for the wrong dates.
2. **Nothing checks the form against the question.** Code checks that every value is
   allowed, but not that it is what the question asked. A wrong period passes.
3. **The model guesses when it has nothing to go on.** h06 ("còn MT thì s, cùng kỳ năm
   ngoái nữa") came with no previous turn, so the model made up "sales, last week".

The other misses make Ask look weak rather than wrong: an ask-back for something the user
already named (h07), and "Mình chưa hiểu rõ" when it understood almost everything (h05).

## Each miss, with the cause found in the log

| Id | What the model filled | Why the answer went wrong |
|---|---|---|
| h01 | period `2026-11` | No slot for a date range or a week, so it chose the month. Ask showed 01–12/11 (+6,2%) instead of 02–08/11 (−4,5%). |
| h02 | channel `[MT, TT]` and by `channel` | Nothing wrong for the user: the answer was right. The extra filter lists every share channel; `tidy` keeps it and the scorer counts it. |
| h05 | rate_of_sale, filters right, period empty, by `segment` | "3 tháng gần đây, từng tháng" has no slot. The lookup failed ("a daily metric needs a period"), Ask said "chưa hiểu rõ", and the turn was **not kept**. |
| h06 | sales, last_week, yoy, MT | No previous turn (h05 was dropped), so the model guessed a metric and a period. |
| h07 | penetration + purchase_frequency, 2026-09, yoy, area `[Rural, Urban 4 cities]` | The model got it right, including Q3 as September. Code then refused a list of areas (the metric needs one area) and asked back which one, though the user named both. |

Correction: the first version of the report notes said h07 "got no period" and "dropped
the second number". Wrong: the log shows both were understood; the ask-back hid them.

## The fixes, in order

### Group 1: never show a wrong number with confidence (h01, h06)

**Fix 1. A time check in code (the safety net).** Done 15/11: `periods.times_in`, `periods.time_matches`, `Assistant._check_time`.
Before answering, code looks for time in the question text: dates (`2-8/11`, `12/11`),
months (`T9`, `tháng 10`), weeks (`tuần 45`), quarters (`Q3`, `quý 3`), years, and spans
("3 tháng gần đây"). It compares them with the period the form chose. If the question
names a time the period does not match, Ask does **not** answer. It confirms instead:
"Mình hiểu là 01–12/11/2026. Bạn muốn xem tuần 02–08/11 phải không?", offering the dates it
found as a tappable choice. This catches the h01 kind of miss even when the model is wrong
in a new way. It is plain code, no model, and gets its own tests.
- **D-a decided (Bảo, 15/11): confirm first**, never answer on a mismatch.

**Fix 2. Let the form hold a date range.** Done 15/11: `date_from`/`date_to` in the form, `periods.span`.
Add `date_from` and `date_to` (YYYY-MM-DD) to the form, used when the question names dates.
Code builds the period, checks it is inside the data (01/01/2024–12/11/2026), and labels a
Monday–Sunday span as its week ("Tuần 45/2026 (02/11–08/11/2026)"). The comparison
"tuần trước" then means the 7 days before. Fix 1 checks the dates against the question.

**Fix 3. No guessing without context.** Done 15/11: `metric_named` and `period_named` in the form; `ask_for_metric`.
Add `metric_named` (like the existing `compare_named`): true only when the question itself
names the number. If the question names no metric and there is no previous turn, Ask asks
"Bạn muốn xem số nào?" with the main numbers as choices, instead of guessing. The same for
the period: a follow-up with no previous turn never gets a period made up.

**Fix 4. Keep the turn when the metric was understood, even if the lookup failed.** Done 15/11 for a missing period, with the period part of Fix 6: `ask_for_period` keeps the turn.
h05 understood "rate of sale, OOH, Hà Nội, lon 240" but was dropped, so h06 had nothing to
follow. Keep it, so "còn MT thì sao" works after Fix 7 or after a reply.

### Group 2: do not look weak when the question was understood (h05, h07)

**Fix 5. Several members named for a dimension that needs one → one row each.** Done 15/11. The lookup already listed rows for one open dimension; h07 broke because the model also asked for a breakdown by product line while naming one (Total Milo). Now `tidy` drops a breakdown by a dimension named once, an ask-back never asks for a named dimension, and `area` is a breakdown the form may ask for.
"nông thôn vs thành thị" becomes a breakdown by area with those two rows, as already
decided for one missing filter ("lists one row per member"). Add `area` to the breakdowns
the form may ask for. Rule in code: an ask-back never asks for a dimension the user named.

**Fix 6. Ask only for what is missing.**
When the metric and filters are understood and only the period is missing or impossible,
say what was understood and ask for the period, with choices: "Mình hiểu: sức bán, Milo lon
240 ml, ngoài gia đình, Hà Nội. Bạn muốn xem kỳ nào? (tháng 10, tháng 9, 3 tháng gần
nhất)". "Mình chưa hiểu rõ" stays only for a question with no metric at all.

**Fix 5b. Wording of answers with rows (added 15/11, after Fix 5).** Done 15/11. Up to 3
rows: each row with its change ("Nông thôn 22,2%, giảm 0,5 điểm phần trăm so với cùng kỳ
năm trước (22,7%)"). More rows: highest, lowest, and how many rose and fell. No "không gộp
được" when the user named the rows. Household numbers show their 12 weeks
("Tháng 9/2026 (12 tuần 09/07–30/09/2026)"), from `rolling_weeks` in `app/metrics.yaml`.

**Fix 5c. Changes worked out from the figures as shown (added 15/11).** Done 15/11. Every
figure shows at least 3 significant digits (4,52 lần, not 4,5), and every change in the
sentence and the table is worked out from the figures as shown, so the reader's own
division always gives the same number (Bảo, 15/11). Cost: up to about 0,1 away from the
exact change (h01: 4,4% instead of 4,5%). The exact values stay in the audit log. Asked of
Đức Anh as item 8 in ADR 0007, since the contract says numbers are sent raw.

### Group 3: new things Ask can answer (asked for by Bảo or by the questions)

**Fix 7. Months one by one (h05, h06).** Done 15/11: `last_months` and `by: month` in the form, `periods.months_in`, `tools._by_month`, `charts.line`. Each month has its own comparison; a total only when the number adds up over time; a level says the day it is read; months not published yet are named ("Tháng 10/2026 chưa có số liệu").
A period "3 tháng gần đây" / "N tháng gần nhất" and a breakdown `by: month`: one row per
month, each with its comparison, and a column chart. Works for daily numbers (summed per
month) and the monthly ones (share, household panel).
- **D-b decided (Bảo, 15/11):** "3 tháng gần đây" means the last 3 complete months
  (on 12/11: Aug–Oct 2026), and the answer says which months it shows.

**Fix 8. Quarters (Bảo, 15/11).** Done 15/11: "YYYY-Qn", "quý này", "quý trước"; daily numbers get the exact quarter; household numbers the 12 weeks to its last day, saying the days it misses; share one row per month, saying there is no figure for the whole quarter.
"Q3", "quý 3", "quý này", "quý trước". For daily numbers an exact quarter (Q3 =
01/07–30/09), compared with the same quarter last year or the quarter before; "quý này" is
to date, like for like. For household numbers an exact quarter cannot be made from the
data (12-week figures only), so Ask gives the 12 weeks ending in the quarter's last month
and says the dates: "12 tuần 09/07–30/09, gần trùng Q3 nhưng thiếu 01–08/07".

**Fix 9. Cut-offs: "dưới 7 ngày", "trên 5%" (Bảo, 15/11).** Done 15/11: `cutoff` in the form (value below/above, rise, fall); kept only when its number is written in the question; `answer.cutoff_sentence` lists the rows that pass from the figures as shown, or says none does and names the closest.
Optional `threshold` in the form (below/above and a value). Code checks the value appears
in the question, then picks out the matching rows and writes the sentence: "Không có sản
phẩm nào dưới 7 ngày (thấp nhất: …)" or "2 sản phẩm dưới 7 ngày: …". The model never writes
the number; it only copies the user's.

### Group 4: tidying

**Fix 10. h02.** Done 15/11. `tidy` drops a filter that lists every allowed member of the dimension
being broken down (channel `[MT, TT]` with by `channel` for share). The answer does not
change; the form gets cleaner.

## How each fix is checked

- Every fix comes with tests that need no model (CONTRIBUTING.md): the time check gets a
  table of question texts and periods, matching and not.
- After all fixes, re-run the first 32 (must stay 32 of 32) and the 10 fresh ones. The
  10 can no longer give an honest score: the report says "after fixes, not honest".
- **D-c decided (Bảo, 15/11):** for a new honest number, generate 10 more fresh questions
  in the other chat with the same prompt, scored once after the fixes.

## Order and size (my estimate)

| Order | Fix | Size |
|---|---|---|
| 1 | Fix 1 time check | half a day |
| 2 | Fix 2 date range | 2–3 hours |
| 3 | Fix 3 no guessing, Fix 4 keep the turn | 2–3 hours |
| 4 | Fix 5 several members, Fix 6 ask for what is missing | 2–3 hours |
| 5 | Fix 7 months one by one | half a day |
| 6 | Fix 8 quarters | 2–3 hours |
| 7 | Fix 9 cut-offs | 2–3 hours |
| 8 | Fix 10 tidy | under an hour |

Each fix is one or two small commits on `feat/ask-core`, with the folder README and the
trackboard updated. One fix at a time, explained, then done after Bảo's OK.

## Not fixed by this plan

- The model can still misread in new ways; Fix 1 catches time, not everything. Design rule
  7 (show "what I understood" first, on screen) is the other safety net and comes with C6.
- 10 questions is a small sample: one miss moves the score by 10 points.
