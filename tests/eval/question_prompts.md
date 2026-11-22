# Prompts for generating test questions

One file for every prompt used to draft Ask's test questions with a chat assistant. Each
prompt describes only our synthetic demo data: it holds no Nestlé data. Use only an
assistant you are allowed to use.

| Set | File the result is pasted into | Ids | Kind |
|---|---|---|---|
| [1. First set](#1-first-set-about-30-questions) | `ask_questions.yaml` | q01–q32 | Used to build and fix Ask: a practice score |
| [2. Fresh Vietnamese](#2-fresh-vietnamese-questions-10) | `holdout_questions.yaml` | h01–h20 | Honest score, once |
| [3. Fresh English](#3-fresh-english-questions-10) | `english_questions.yaml` | e01–e10 | Honest score, once (plan-english step E4) |
| [4. Fresh document questions](#4-fresh-document-questions-10) | `document_questions.yaml` | d01–d10 | Honest score, once |
| [5. Fresh voice questions](#5-fresh-voice-questions-10) | `voice_questions.yaml` | v01–v10 | Honest voice score, once (voice step V6) |

Changed 17/11/2026: the data now ends Sunday 15/11/2026, so "today" in every prompt below moved
from Thursday 12/11 to Sunday 15/11. The sets already drafted were written with 12/11; their
honest scores stand (each question file says what changed in it).

## Rules for a fresh set (2, 3 and 4)

A set that was looked at while fixing Ask gives a flattering score. A fresh set gives the
honest one, on these conditions:

1. Generate it in a **different chat** from any chat used to build Ask. Do not show that
   chat earlier questions or the documents in `kb/`.
2. Paste the result into its file, as generated.
3. Each question's `expected` part is written **before** the first score run, and no code,
   prompt, `metrics.yaml`, `config/` or `kb/` change is made before it.
4. Score once: `uv run python -W ignore scripts/eval_ask.py --file tests/eval/<file>.yaml`
   (about one request per question). That first score is the honest number; keep its
   report. Fixes come after, and a later score on the same set is a practice score.

## 1. First set (about 30 questions)

If you have earlier drafts, paste them where the prompt says so. Afterwards: read every
question and ask whether someone on the team would really say it; check each `type`,
especially the refusals; paste the list into `ask_questions.yaml`; then the expected
answer of each question is added from `app/metrics.yaml` and checked by hand.

````text
You are helping me write a test set for a Vietnamese question-answering assistant used by
the sales and marketing team of a milk-drink brand (Milo) in Vietnam. People type or speak
short questions in Vietnamese; the assistant answers from sales data, or politely refuses
when the data cannot answer.

I need about 30 questions, written the way a real Vietnamese FMCG sales team talks: short,
informal, with the English words they mix in (sales, share, MT, TT, SKU, ROS, sell-in,
stock, YoY), abbreviations, and sometimes no diacritics or small typos, as people type on
a phone. Some should sound spoken (for voice input): "ờ cho anh xem...", "em ơi...".

Who asks: area sales manager (ASM), regional sales manager (RSM), brand manager, trade
marketing, sales director. Vary the person and the tone.

## What the data contains (synthetic, the scenario's "today" is Sunday 15/11/2026)

Daily data from 01/01/2024 to 15/11/2026:
- Regions: TP.HCM, Đông Nam Bộ, Miền Tây, Miền Trung, Hà Nội, Miền Bắc (ngoài Hà Nội).
  Groups people may say: "miền Nam" (TP.HCM + Đông Nam Bộ + Miền Tây), "miền Bắc".
- Channels: TT (truyền thống, tạp hóa, chợ), MT (siêu thị, cửa hàng tiện lợi),
  eCommerce (Shopee, Lazada, TikTok Shop), OOH (quán, căng tin). OOH sells only the
  three ready-to-drink cartons/cans.
- Products: Milo hộp 180 ml, Milo hộp 110 ml, Milo hộp 180 ml ít đường, Milo lon 240 ml,
  Milo bột gói 22 g, Milo bột bịch 285 g, Milo bột lon 400 g.
  Segments: sữa uống liền (RTD), sữa bột (powder).
- Numbers: doanh số (sales value), sản lượng (units), lượt điểm bán có mua,
  độ phủ / số điểm bán hoạt động (active outlets), tỷ lệ điểm bán có hàng (%),
  sức bán mỗi điểm (rate of sale), giá bán bình quân, sell-in (bán vào nhà phân phối,
  TT only), tồn kho nhà phân phối, số ngày tồn kho (TT only).

Monthly data, published late, latest month available is 09/2026:
- Thị phần giá trị and thị phần sản lượng (value and volume share), TT and MT only, by
  region and segment; competitors appear only as "đối thủ A, B, C".
- Household panel: tỷ lệ hộ mua (penetration), số lần mua mỗi hộ, chi tiêu mỗi hộ mua;
  only "thành thị 4 thành phố" and "nông thôn".

Company documents (fictional): brand plan, promotion calendar, region list, metric
definitions.

Time words people use: hôm qua, tuần này, tuần rồi/tuần trước, tháng này, tháng trước,
năm nay/từ đầu năm, a named month ("tháng 8"), compared with "cùng kỳ", "tuần trước",
"trung bình 4 tuần".

## What the data does NOT contain (the assistant must refuse these)

Forecasts or targets for the future; real competitor brand names (e.g. Ovaltine, Cô Gái
Hà Lan); individual people or salespeople ("ai bán kém nhất"); provinces, cities,
distributors or single shops (the data stops at region); profit, cost, margin, marketing
spend; share or penetration for October or November 2026 (not published yet); anything
outside the project (stock price, weather, news).

## The mix I need

- 17 questions the data can answer. Cover every number above at least once; most often
  sales, active outlets and share. Vary region, channel, product, period and comparison.
  Include 3 that ask "theo vùng / theo kênh / theo sản phẩm" (a breakdown).
- 3 that miss something the number needs, so the assistant should ask back, e.g. stock
  days without saying which region and product, or volume share without region, channel
  and segment.
- 6 the assistant must refuse, one of each: forecast, real competitor name, a person,
  a province or distributor, share for October 2026, outside the project.
- 2 "why" questions ("vì sao doanh số miền Tây giảm").
- 2 short follow-ups that only make sense after the question before them
  ("còn miền Bắc thì sao?", "so với tháng trước?").
- 2 about the company documents ("tháng 12 có chương trình khuyến mãi nào?").

Do not write any answers or numbers that look like results. Do not invent data that is
not listed above.

[If you have earlier drafts, paste them here and say: "Rewrite these in the same style and
keep them in the set."]

## Output format

Return only YAML, a list, one item per question, exactly these fields:

- id: q01
  text: "doanh số miền tây tuần rồi so cùng kỳ sao em"
  type: answer        # answer | ask_back | refuse | why | follow_up | document
  follows: null       # for a follow_up: the id of the question before it
  who: ASM
  note: "short English note on what this tests"
````

## 2. Fresh Vietnamese questions (10)

````text
I am testing a Vietnamese question-answering assistant for the sales and marketing team of
a milk-drink brand (Milo) in Vietnam. Write 10 NEW test questions, the way a real
Vietnamese FMCG sales team types or speaks: short, informal, English words mixed in
(sales, share, SKU, ROS, sell-in, stock, YoY, MTD), abbreviations, sometimes no
diacritics, typos, or spoken fillers. Make them varied and a little hard: unusual word
order, two filters in a row, slang, a time written as a date ("tuần 2-8/11"), a question
that needs one thing clarified. Do not write answers or numbers that look like results.

The scenario's "today" is Sunday 15/11/2026. The data is synthetic.

What the data has:
- Daily, 01/01/2024 to 15/11/2026. Regions: TP.HCM, Đông Nam Bộ, Miền Tây, Miền Trung,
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

## 3. Fresh English questions (10)

For the first honest English score, after Ask reads and answers typed English
(`docs/notes/plan-english.md`).

````text
I am testing an English question-answering assistant for the sales and marketing team of
a milk-drink brand (Milo) in Vietnam. Some managers are not Vietnamese and type in
English. Write 10 NEW test questions the way a busy FMCG manager types in a chat: short,
informal, abbreviations (YoY, MoM, LY, YTD, MTD, ROS, SKU, TT, MT, OOH), typos, sometimes
a Vietnamese place or product name inside an English sentence. Make them varied and a
little hard: dates written several ways ("Nov 2-8", "2/11 to 8/11", "week 45", "last 3
months", "Q3"), two filters in a row, unusual word order, a question that needs one
thing clarified. Do not write answers or numbers that look like results.

The scenario's "today" is Sunday 15 November 2026. The data is synthetic.

What the data has:
- Daily, 1 Jan 2024 to 15 Nov 2026. Regions: Ho Chi Minh City (HCMC), Southeast,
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

## 4. Fresh document questions (10)

For answers quoted from the company documents (`app/ask/docs.py`, `app/ask/doc_answer.py`). The
prompt describes the documents in general words on purpose, without their headings or
sentences: the search matches on words, and a fair test asks in the user's words, not the
document's.

````text
I am testing a Vietnamese question-answering assistant for the sales and marketing team of
a milk-drink brand (Milo) in Vietnam. Besides sales numbers, it can answer from two short
internal documents by quoting the relevant part. Write 10 NEW test questions about those
documents, the way a real Vietnamese FMCG sales team types or speaks: short, informal,
English words mixed in (sales, share, SKU, ROS, sell-in, stock, promo, KM, CTKM, YoY),
abbreviations, sometimes no diacritics, typos, or spoken fillers. Make them varied and a
little hard. Ask in the words a user would use, not in the words a document would use. Do
not write answers.

The scenario's "today" is Sunday 15/11/2026. Everything is synthetic.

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

## 5. Fresh voice questions (10)

For the first honest voice score (`scripts/eval_voice.py`). Generated in a separate chat like
the other sets; then **Bảo reads each one aloud** on the voice page (`/voice/`, "Save
recording") and saves it as `tests/eval/voice/<id>.wav`. The recordings stay out of git.
`expected` is written before the first run, as for every set.

````text
I am testing a voice assistant for the sales and marketing team of a milk-drink brand
(Milo) in Vietnam. People ask it out loud, on the way to a store or in a meeting. Write 10
NEW questions the way they would be SAID, not typed: spoken word order, filler words
("ờ", "cho anh hỏi", "um", "so"), numbers and dates said as words or digits ("tuần
trước", "tháng mười", "last week", "the second to the eighth of November"), jargon said
aloud (MT, TT, SKU, ROS). 5 in Vietnamese and 5 in English; the English ones may name a
Vietnamese place or product ("Miền Tây", "hộp 180"). No abbreviations that only work in
writing (no "2/11", no "YoY" spelled oddly). Do not write answers or numbers that look like
results.

The scenario's "today" is Sunday 15 November 2026. The data is synthetic.

What the data has: the same as section 3 above (daily sales, distribution, price, sell-in
and stock by region, channel and product, 1 Jan 2024 to 15 Nov 2026; monthly share and
penetration to September 2026; four fictional company documents).

What it does not have: the same as section 3.

The mix: 6 the data can answer (at least one in each language with a comparison), 1 that
misses something the number needs, 2 the assistant must refuse (different reasons), 1 short
spoken follow-up to the question just before it ("còn miền Bắc thì sao?", "and in MT?").

Return only YAML, a list, these fields exactly:

- id: v01
  said: "..."         # the sentence to read aloud, exactly
  lang: vi            # vi | en
  type: answer        # answer | ask_back | refuse | why | follow_up | document
  follows: null       # for a follow_up: the id of the question before it
  who: ASM            # ASM, RSM, brand manager, trade marketing, sales director
  note: "short English note on what this tests"
````
