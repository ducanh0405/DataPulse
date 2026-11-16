# Prompt for 10 fresh document questions (the honest score for company documents)

Ask answers a question about the company documents by quoting the best-matching section
(`app/docs.py`, `app/doc_answer.py`, built 16/11). The only document questions so far, q29
and q32, were looked at while building it, so their score is a practice score. These 10
are new: nobody working on the code sees them before they are scored once.

Rules (the same as `holdout_prompt.md`):

1. Generate them in a **different chat** from any chat used to build Ask, with the prompt
   below. Do not show that chat the documents in `kb/` or any earlier question.
2. Paste the result into `document_questions.yaml`, as generated.
3. Each question's `expected` part is written **before** the first score run, and no code,
   prompt, `metrics.yaml`, `config/` or `kb/` change is made before it.
4. Score once: `uv run python scripts/eval_ask.py --file tests/eval/document_questions.yaml`
   (about 10 requests). That first score is the honest number; keep its report. Fixes come
   after, and a later score on the same 10 is a practice score.

The prompt describes the documents in general words on purpose, without their headings or
sentences: the search matches on words, and a fair test asks in the user's words, not the
document's. Use only an assistant you are allowed to use. The prompt holds no Nestlé data.

````text
I am testing a Vietnamese question-answering assistant for the sales and marketing team of
a milk-drink brand (Milo) in Vietnam. Besides sales numbers, it can answer from two short
internal documents by quoting the relevant part. Write 10 NEW test questions about those
documents, the way a real Vietnamese FMCG sales team types or speaks: short, informal,
English words mixed in (sales, share, SKU, ROS, sell-in, stock, promo, KM, CTKM, YoY),
abbreviations, sometimes no diacritics, typos, or spoken fillers. Make them varied and a
little hard. Ask in the words a user would use, not in the words a document would use. Do
not write answers.

The scenario's "today" is Thursday 12/11/2026. Everything is synthetic.

The two documents the assistant has:

1. A promotion calendar for 2026. For each promotion: its code, start and end date,
   channel, regions, products, the kind of promotion (direct discount, buy-and-get-free,
   double-day sale on e-commerce platforms) and the discount in percent. It is organised
   by month and stops in mid-November 2026.
2. Metric definitions. For each number the team uses, how it is calculated and what to
   watch out for: sales value, units, outlet purchases, active outlets (độ phủ), % of
   outlets with the product, rate of sale (ROS), average price, sell-in to distributors,
   distributor stock, days of stock, value share, volume share, household penetration,
   purchase frequency, spend per buyer. Also general conventions: how a week is counted,
   how "this week" and "same period last year" are compared, how a change in a percentage
   is stated, which regions make up "miền Nam" and "miền Bắc", which channels exist.

Background the questions may use. Regions: TP.HCM, Đông Nam Bộ, Miền Tây, Miền Trung,
Hà Nội, Miền Bắc (ngoài Hà Nội). Channels: TT (traditional), MT (supermarkets,
convenience), eCommerce, OOH (cafés, canteens). Products: Milo hộp 180 ml, hộp 110 ml,
hộp 180 ml ít đường, lon 240 ml, bột gói 22 g, bột bịch 285 g, bột lon 400 g; two lines:
ready-to-drink (sữa uống liền) and powder (sữa bột).

Documents the assistant does NOT have: a brand plan (targets, budget, campaigns), a list
of provinces, distributors or people per region, price lists, contracts, anything about
competitors by name.

The mix:
- 3 about the promotion calendar (for example what runs in a month, on a channel, for a
  product, or of one kind; make one of them about a time the calendar does not cover);
- 4 about the metric definitions (how a number is calculated, what it means, what the
  difference between two numbers is, or one of the general conventions);
- 2 that sound like document questions but need a document the assistant does not have;
- 1 trap: it mentions a definition word or a promotion, but really asks for a sales
  number from the data, not for a document.

Return only YAML, a list, these fields exactly:

- id: d01
  text: "..."
  type: document      # document | refuse | answer
  follows: null
  who: ASM            # ASM, RSM, brand manager, trade marketing, sales director
  note: "short English note on what this tests and which document, if any, it needs"
````
