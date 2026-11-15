# Prompt for drafting the Ask test questions

Copy everything inside the box below into a chat assistant. If you have earlier drafts, paste them where it says so. Then check and edit the result yourself, and paste it into `ask_questions.yaml` in this folder.

Use only an assistant you are allowed to use. The prompt holds no Nestlé data: everything in it describes our synthetic demo data.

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

## What the data contains (synthetic, the scenario's "today" is Thursday 12/11/2026)

Daily data from 01/01/2024 to 12/11/2026:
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

## After you get the result

1. Read every question and ask: would someone on the team really say this? Change the ones that sound odd.
2. Check each `type`, especially the refusals.
3. Paste the list into `ask_questions.yaml`, replacing the two examples there.
4. Tell me. I'll add the expected answer to each question (metric, period, filters, or refusal kind) from `app/metrics.yaml`, and you check those.
