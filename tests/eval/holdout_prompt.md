# Prompt for 10 fresh test questions (the honest score)

The 32 questions in `ask_questions.yaml` were used to fix Ask, so their score (32 of 32) is too flattering. These 10 are new: nobody working on the code sees them before they are scored once.

Rules:

1. Generate them in a **different chat** from the one used for the first 32, with the prompt below. Do not show that chat the first 32.
2. Paste the result into `holdout_questions.yaml`.
3. Write each question's `expected` part **before** the first score run, and do not change code, prompts or `metrics.yaml` before it.
4. Score once: `uv run python scripts/eval_ask.py --file tests/eval/holdout_questions.yaml`. That first score is the honest number; keep its report. Fixes come after, and a later score on the same 10 is no longer honest.

Use only an assistant you are allowed to use. The prompt holds no Nestlé data.

````text
I am testing a Vietnamese question-answering assistant for the sales and marketing team of
a milk-drink brand (Milo) in Vietnam. Write 10 NEW test questions, the way a real
Vietnamese FMCG sales team types or speaks: short, informal, English words mixed in
(sales, share, SKU, ROS, sell-in, stock, YoY, MTD), abbreviations, sometimes no
diacritics, typos, or spoken fillers. Make them varied and a little hard: unusual word
order, two filters in a row, slang, a time written as a date ("tuần 2-8/11"), a question
that needs one thing clarified. Do not write answers or numbers that look like results.

The scenario's "today" is Thursday 12/11/2026. The data is synthetic.

What the data has:
- Daily, 01/01/2024 to 12/11/2026. Regions: TP.HCM, Đông Nam Bộ, Miền Tây, Miền Trung,
  Hà Nội, Miền Bắc (ngoài Hà Nội); groups "miền Nam", "miền Bắc". Channels: TT
  (traditional), MT (supermarkets, convenience), eCommerce, OOH (cafés, canteens; only
  ready-to-drink packs). Products: Milo hộp 180 ml, hộp 110 ml, hộp 180 ml ít đường,
  lon 240 ml, bột gói 22 g, bột bịch 285 g, bột lon 400 g; segments RTD and powder.
- Numbers: sales value, units, outlet purchases, active outlets (độ phủ), % of outlets
  with the product, rate of sale, average price, sell-in to distributors (TT only),
  distributor stock and days of stock (TT only).
- Monthly, latest month 09/2026: value and volume share (TT and MT only; competitors only
  as "đối thủ A, B, C"); household penetration, purchase frequency, spend per buyer
  (only "thành thị 4 thành phố" and "nông thôn").
- Fictional company documents: brand plan, promotion calendar, region list, metric
  definitions.

What it does not have: forecasts or targets; real competitor names; people; provinces,
cities, distributors or single shops; profit, cost, margin, marketing spend; share or
penetration after 09/2026; anything outside the project.

The mix: 6 the data can answer (different numbers, at least one breakdown "theo ..."),
1 that misses something the number needs, 2 the assistant must refuse (pick any two
different reasons), 1 short follow-up to the question just before it.

Return only YAML, a list, these fields exactly:

- id: h01
  text: "..."
  type: answer        # answer | ask_back | refuse | why | follow_up | document
  follows: null       # for a follow_up: the id of the question before it
  who: ASM            # ASM, RSM, brand manager, trade marketing, sales director
  note: "short English note on what this tests"
````
