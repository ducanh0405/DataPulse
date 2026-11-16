# Prompt for 10 fresh English test questions (plan-english step E4)

Ask is being taught to read and answer typed English questions (`docs/notes/plan-english.md`). These 10 questions give its first honest English score. The rules are the same as for the Vietnamese fresh questions (`holdout_prompt.md`):

1. Generate them in a **different chat**, with the prompt below. Do not show that chat any other test questions.
2. Paste the result into `english_questions.yaml`.
3. The `expected` part of each question is written **before** the first score, and no code, prompt or `metrics.yaml` changes before it.
4. Score once: `uv run python -W ignore scripts/eval_ask.py --file tests/eval/english_questions.yaml`. That first score is the honest number; keep its report.

Use only an assistant you are allowed to use. The prompt holds no Nestlé data.

````text
I am testing an English question-answering assistant for the sales and marketing team of
a milk-drink brand (Milo) in Vietnam. Some managers are not Vietnamese and type in
English. Write 10 NEW test questions the way a busy FMCG manager types in a chat: short,
informal, abbreviations (YoY, MoM, LY, YTD, MTD, ROS, SKU, TT, MT, OOH), typos, sometimes
a Vietnamese place or product name inside an English sentence. Make them varied and a
little hard: dates written several ways ("Nov 2-8", "2/11 to 8/11", "week 45", "last 3
months", "Q3"), two filters in a row, unusual word order, a question that needs one
thing clarified. Do not write answers or numbers that look like results.

The scenario's "today" is Thursday 12 November 2026. The data is synthetic.

What the data has:
- Daily, 1 Jan 2024 to 12 Nov 2026. Regions: Ho Chi Minh City (HCMC), Southeast,
  Mekong Delta, Central, Hanoi, North (excluding Hanoi); groups "South" and "North".
  Channels: TT (traditional trade), MT (supermarkets, convenience), eCommerce, OOH
  (cafés, canteens; only ready-to-drink packs). Products: Milo carton 180 ml, carton
  110 ml, carton 180 ml reduced sugar, can 240 ml, powder sachet 22 g, powder bag 285 g,
  powder tin 400 g; segments RTD and powder.
- Numbers: sales value, units, outlet purchases, active outlets (distribution), % of
  outlets with the product, rate of sale, average price, sell-in to distributors (TT
  only), distributor stock and days of stock (TT only).
- Monthly, latest month September 2026: value and volume share (TT and MT only;
  competitors only as "competitor A, B, C"); household penetration, purchase frequency,
  spend per buyer (only "urban 4 cities" and "rural").
- Fictional company documents: brand plan, promotion calendar, region list, metric
  definitions.

What it does not have: forecasts or targets; real competitor names; people; provinces,
cities, distributors or single shops; profit, cost, margin, marketing spend; share or
penetration after September 2026; anything outside the project.

The mix: 6 the data can answer (different numbers, at least one breakdown "by ..."),
1 that misses something the number needs, 2 the assistant must refuse (pick any two
different reasons), 1 short follow-up to the question just before it.

Return only YAML, a list, these fields exactly:

- id: e01
  text: "..."
  type: answer        # answer | ask_back | refuse | why | follow_up | document
  follows: null       # for a follow_up: the id of the question before it
  who: ASM            # ASM, RSM, brand manager, trade marketing, sales director
  note: "short English note on what this tests"
````
