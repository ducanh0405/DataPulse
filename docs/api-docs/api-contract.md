# API contract, version 1

Status: accepted, 14/11/2026; amended 19/11/2026 (ADR 0010, all additive). This file is the design until `app/schemas.py` exists. After that, the pydantic models and the OpenAPI document FastAPI generates from them are the source of truth, and this file keeps only the rules and examples.

## Rules

- Base path `/api/v1`. JSON, UTF-8.
- Within version 1 the contract only grows: new endpoints and new optional fields. Renaming or removing a field, or changing its meaning, needs `/api/v2` and an ADR.
- Clients ignore fields they do not know.
- Every response that logs a decision (an answer, a refusal, a brief, an alert, an error) carries `log_id`, which finds the record in the audit log. The id is `<A|W|B|E>-YYYYMMDD-NNNN`: A answer or refusal, W alert or weak signal, B brief, E data error; `NNNN` is four digits, the record's number in that day's log (`app/share/audit.py`). Read-only responses (status, transcription, report) have no `log_id`.
- Dates are `YYYY-MM-DD`. Timestamps are ISO 8601 with offset `+07:00`. Numbers are raw; the interface formats them. `deviation_pct` is in percent units, for example `-35.0`.
- Text meant for the user comes ready to display, in the language of the response (`lang`: `vi` or `en`). An Ask answer follows the language of the question (ADR 0008, accepted 19/11/2026). The brief follows the `lang` argument of `build_brief`, or else `[language] default` in `config/demo.toml`, `vi` when unset. Most examples below are Vietnamese.
- A week is Monday to Sunday (ISO). `this week` means a different thing in each mode: in Ask it is the week to date (Monday to today), compared with the same number of days, same weekdays, in the comparison period; Watch compares the latest complete week before the run date.
- A refusal is a normal answer, HTTP 200 with a `status`. HTTP errors are for broken requests and broken services only.
- No authentication in the demo, which runs on one machine. The pilot adds company sign-in and scope by region.

## Screens and endpoints

No HTTP API exists yet: `app/api.py` and `app/schemas.py` are not on disk. What does exist: Watch writes the issue file (`app/watch/issues.py`, ADR 0009), whose shape is that of `GET /brief` plus the alert detail fields; Ask answers through `Assistant.ask()` (`app/ask/assistant.py`). "Built" below means that code produces the fields, not that a route serves them.

The wireframes (`dashboard/wireframes_EN/`) show older illustrative data: outlet coverage, Cần Thơ, NPP-CT-01, five regions. Watch produces sales and net-price alerts only, so those examples cannot appear until a coverage metric is added. Read the wireframes for layout, not for content.

| Screen | Endpoint(s) | Elements and the fields that feed them | Status |
|---|---|---|---|
| 00 Navigation map | none | Links carry the alert `id` (brief to detail) and `log_id` (detail and Ask to audit log); `alert_id` of `AskRequest` carries an alert into Ask | Ids built; no endpoint |
| 01 Morning brief | `GET /brief?date=&region=`, `GET /status`, `POST /ask`, `GET /speech/{log_id}` | Title "N alerts": `run_date`, length of `alerts`. "Checked N metrics across N regions": `checked`. Card: `metric.label`, `scope`, `deviation_pct`, `baselines.agree` of `total`, `cause`, `action`. "View explanation": `alerts[].id` to `GET /alerts/{id}`. "Ask follow-up": `POST /ask` with `alert_id`. Source strip: `sources` (or `GET /status`). "N signals not strong enough": `weak_signals`. Listen: `speech.audio_url`. Quiet and data-error states: `state`, `data_error`, `data_notes` | Partly: the issue file has alerts, `lang`, `sources`, `data_notes`, `weak_signals`; no `state`, `checked`, `data_error`, `speech`, region filter or route |
| 02 Alert detail | `GET /alerts/{id}`, `GET /alerts/{id}/evidence.csv` | Header: AlertSummary. 12-week chart: `charts.trend`. "Three baselines" table: `baseline_items`. Waterfall: `charts.breakdown`. Source data table and Download CSV: `evidence`. Action box: `action`. Footer: `id` (log id) and `run_at` | Partly: `charts.trend`, `baseline_items`, `charts.breakdown` are in the issue file; `evidence`, `run_at` are not |
| 03 Ask | `POST /ask`, `POST /speech/transcribe`, `GET /speech/{log_id}` | "Understood" chips and Edit: `understood`, and `form` of the next request. Sentence: `text`; Listen: `speech.audio_url`. Chart or Table toggle: `chart`, `table`. Source and log id: `sources`, `log_id`. Follow-up: `conversation_id`, `understood.changed`. Chips under the answer: `suggestions`. Recording: `POST /speech/transcribe` | Partly: `Assistant.ask()` returns the answer; no route, no `form` or `alert_id` input, no transcribe |
| 04 Special states | `POST /ask`, `GET /brief` | Out of scope: `status: refused`, `refusal.reason`, `refusal.kind`, `refusal.message`, `refusal.suggestions`. Weak evidence: `status: insufficient_evidence` (not built yet) or `refusal.reason: weak_evidence`, with `table` for "View raw data". Data error: `state: data_error` and `data_error` (not built yet). No alerts: `state: quiet`, `checked` | Refusal built in Ask; the other three not built |
| 05 Report | `POST /reports` | Four tiles: `tiles[]` (`through` is each tile's date). Alerts this week: `alerts`. Weekly sales line and sales by channel: `charts` | Not built (nice to have, F11) |
| 06 Audit log | `GET /logs`, `GET /logs/{log_id}` | Filters: `type`, `date`, `region`. Columns: `time`, `type`, `content`, `params`, `result`, `passed_gate` | Records are written (`app/share/audit.py`); no route |
| 07 Phone | `GET /brief?region=`, `POST /ask`, `GET /speech/{log_id}` | Region header: the `region` parameter. Listen to the brief: `speech.audio_url`. Card: as screen 01. "Heard" chips: `understood`. Big number: `headline`. One sentence: `text`. Small chart: `chart`. Read aloud: `speech.audio_url` | Not built: `headline` and the region filter are new; the rest as screens 01 and 03 |

## Endpoints

| Method and path | Screen | Purpose | Built |
|---|---|---|---|
| `GET /status` | data status strip | Run date and how fresh each source is | No route; the `sources` of the brief carry the same facts |
| `GET /brief?date=&region=` | Morning brief | Alerts for one run date, or the quiet or data-error state. `region` is optional (decision 2, ADR 0010) | Issue file written; no route; no region filter |
| `GET /alerts/{id}` | Alert detail | Baselines, charts, source rows | Issue file holds each alert with its detail; no route; no source rows |
| `GET /alerts/{id}/evidence.csv` | Download button | Source rows as CSV | Not built |
| `POST /ask` | Ask | Answer a question, or refuse with a reason | Built 19/11/2026 (Bảo, `app/api.py`, branch `feat/voice`): `text` and `conversation_id`; `alert_id` and `form` not yet |
| `POST /speech/transcribe` | Ask bar, recording | Audio in, recognised text out | Built 19/11/2026 (Bảo, `app/api.py`, `app/share/speech.py`) |
| `GET /speech/{log_id}` | Listen buttons | Audio for the brief or answer with that log id | Built 19/11/2026 for Ask answers (Bảo). A brief can use it once its log record holds `result.speech` |
| `POST /reports` | Report (nice to have, F11) | One-page report for a region and week | Not built |
| `GET /logs` and `GET /logs/{log_id}` | Audit log | List and read log records | Records written; no route |

## Shapes

All examples use the demo scenario: run date 2026-11-16, data through Sunday 2026-11-15, compared week 09/11 to 15/11/2026 (2026-W46), six regions (HCMC, Southeast, Mekong, Central, Hanoi, North), four channels (TT, MT, eCommerce, OOH). The data is synthetic. The brief examples take their sentences and figures from the brief the code builds for that date (`build_brief`); other figures are illustrative.

### Status

`GET /status`

```json
{
  "run_date": "2026-11-16",
  "sources": [
    {"name": "sales_daily", "label": "Doanh số", "cadence": "daily", "through": "2026-11-15"},
    {"name": "sellin_daily", "label": "Nhập hàng NPP", "cadence": "daily", "through": "2026-11-15"},
    {"name": "penetration_monthly", "label": "Tỷ lệ hộ mua", "cadence": "monthly", "through": "2026-09"},
    {"name": "share_monthly", "label": "Thị phần", "cadence": "monthly", "through": "2026-09"}
  ]
}
```

| Field | Type | Meaning |
|---|---|---|
| `sources[].cadence` | string | `daily`, `weekly` or `monthly` |
| `sources[].through` | string | Last period loaded. Its format follows the cadence: a date, an ISO week or a month |

### Brief

`GET /brief?date=2026-11-16`. Optional `region` (a region name, as in `scope.region`): a filter only, for the phone, where an RSM or ASM sees their own region. It keeps the alerts and data notes of that region and changes no computation. Not built yet.

The JSON examples in this file are illustrative: they show the shape, and the figures in them are not guaranteed to match the current code or data. `skus` and `cause_split` (below) are left out of the brief examples for length; the alert detail example shows them.

```json
{
  "run_date": "2026-11-16",
  "lang": "vi",
  "state": "alerts",
  "checked": {"metrics": 2, "regions": 6},
  "alerts": [
    {
      "id": "W-20261116-0001",
      "metric": {"key": "sales", "label": "Doanh số"},
      "scope": {"region": "Đông Nam Bộ", "channel": "TT", "sku": null},
      "deviation_pct": -68.8,
      "baselines": {"agree": 3, "total": 3},
      "cause": "Nguyên nhân chưa đủ chắc để kết luận (số điểm bán có mua 100,2%, sản lượng mỗi điểm bán -0,5%, giá thuần 0,3%)",
      "action": null
    },
    {
      "id": "W-20261116-0002",
      "metric": {"key": "sales", "label": "Doanh số"},
      "scope": {"region": "TP.HCM", "channel": "MT", "sku": "RTD-CAN240"},
      "deviation_pct": 45.6,
      "baselines": {"agree": 2, "total": 3},
      "cause": "Nguyên nhân chưa đủ chắc để kết luận (số điểm bán có mua 5,2%, sản lượng mỗi điểm bán 175,3%, giá thuần -80,4%)",
      "action": null
    },
    {
      "id": "W-20261116-0003",
      "metric": {"key": "sales", "label": "Doanh số"},
      "scope": {"region": "Hà Nội", "channel": "MT", "sku": "PWD-BAG285"},
      "deviation_pct": -47.0,
      "baselines": {"agree": 3, "total": 3},
      "cause": "Chủ yếu do số điểm bán có mua giảm",
      "action": {"text": "Kiểm tra tồn kho và giao hàng tại đầu mối kênh", "recipient": "RSM/ASM vùng"}
    }
  ],
  "weak_signals": 74,
  "data_error": null,
  "data_notes": [
    "Số liệu đã loại NPP-HCMC-01 (TP.HCM, Kênh truyền thống) do thiếu dữ liệu bán ra ngày 14–15/11/2026.",
    "Số liệu đã loại NPP-HCMC-01 (TP.HCM) do thiếu dữ liệu nhập hàng ngày 14–15/11/2026.",
    "Ngoài ra 11 lỗi dữ liệu cũ hơn đã được loại khỏi phép tính."
  ],
  "sources": [
    {"name": "sales_daily", "label": "Doanh số", "through": "2026-11-15", "stale": false}
  ],
  "speech": {
    "text": "Sáng nay có ba sự cố. Doanh số kênh truyền thống ở Đông Nam Bộ giảm 68,8 phần trăm so với mức nền, nguyên nhân chưa đủ chắc để kết luận. Doanh số kênh hiện đại ở TP.HCM tăng 45,6 phần trăm, nguyên nhân chưa đủ chắc để kết luận. Doanh số kênh hiện đại ở Hà Nội giảm 47 phần trăm, chủ yếu do số điểm bán có mua giảm.",
    "audio_url": "/api/v1/speech/B-20261116-0078"
  },
  "log_id": "B-20261116-0078"
}
```

| Field | Type | Meaning |
|---|---|---|
| `lang` | string | `vi` or `en`: the language of every sentence of the brief (`Brief.lang`; also `params.lang` of the `B-` record). Optional for clients. There is no `lang` query parameter and no endpoint yet; the code takes it from the `lang` argument of `build_brief` or from `[language] default`, `vi` when unset. A `?lang=` parameter would be an additive change when the endpoint exists |
| `state` | string | `alerts`: at least one alert passed the gate. `quiet`: checked, nothing to report. `data_error`: no clean source is left, or the data could not be loaded; no alerts are produced |
| `checked` | object | How many metrics and regions were checked. Not built yet: the code has no source for it, and the example values are placeholders (open question 4) |
| `alerts` | list | AlertSummary items, at most 3 |
| `week_start`, `week_end` | string | Optional. First and last day of the week compared, `YYYY-MM-DD`. In the issue file; additive |
| `recorded` | list of strings | Optional. The "recorded, not alerted" lines: moves that match a promotion (`Brief.expected`). In the issue file; additive |
| `weak_signal_ids` | list of strings | Optional. The `W-` codes of the weak signals. Not in the issue file yet (it holds only the count, `weak_signals`); the `B-` record of the audit log has them. Additive |
| `weak_signals` | integer | Count of signals the gate held back (one baseline flagged, fewer than two agreed). The brief text prints one summary line: the total and the first 3 `W-` codes, then "… xem nhật ký". The full list is in the `B-` record of the audit log; each signal has its own `W-` record |
| `data_error` | object or null | Set only when `state` is `data_error` |
| `data_notes` | list of strings | Optional. One plain sentence for each source that failed the quality check and was excluded. A region and channel that cannot be assessed this week (a bad day, or an unknown SKU code) gets one more sentence, "<region> <channel>: chưa đánh giá được tuần này vì lỗi dữ liệu." Empty when all sources are clean. The other sources still ran, so `state` can be `alerts` or `quiet` with notes present |
| `sources` | list | What the brief read: `name`, `label`, `through` (last day loaded) and `stale` (ends before the day before the run date). Today only `sales_daily`, label "Doanh số". The brief text starts with "Nguồn: Doanh số đến 15/11" and, when a source is stale, a line "dữ liệu chưa cập nhật" and no "no incident" claim |
| `speech.audio_url` | string | Points to `GET /speech/{log_id}` for this brief |

Second example, a data error (the only source failed the quality check and no clean source is left, so nothing was checked). This case is made up; the demo data does not produce it:

```json
{
  "run_date": "2026-11-16",
  "state": "data_error",
  "checked": {"metrics": 0, "regions": 0},
  "alerts": [],
  "weak_signals": 0,
  "data_error": {"file": "sales_daily.csv", "error_type": "missing_day", "detail": "Thiếu ngày 15/11"},
  "data_notes": ["Nguồn doanh số bị loại: thiếu ngày 15/11."],
  "sources": [{"name": "sales_daily", "label": "Doanh số", "through": "2026-11-14", "stale": true}],
  "speech": {
    "text": "Dữ liệu doanh số bị thiếu ngày 15/11 nên hôm nay không có cảnh báo.",
    "audio_url": "/api/v1/speech/B-20261116-0001"
  },
  "log_id": "B-20261116-0001"
}
```

English example, the same run built with `lang="en"`, cut to one alert (the third of the first example). The sentences are the ones `build_brief` prints; `speech`, `checked` and `log_id` are left out. The text of the brief reads:

```text
Morning brief 16 Nov 2026 — week 9 Nov–15 Nov 2026
Source: Sales value through 15 Nov
...
3. Sales value Hanoi MT (PWD-BAG285), week 9 Nov–15 Nov, fell 47.0% vs baseline, mainly because outlet purchases fell, open since the week of 5 Oct. Suggested action: Check stock and delivery at the channel's focal point (send to Regional RSM/ASM).

Weak signals not alerted: 74, log IDs W-20261118-0004, W-20261118-0005, W-20261118-0006 … see log
```

```json
{
  "run_date": "2026-11-16",
  "lang": "en",
  "state": "alerts",
  "alerts": [
    {
      "id": "W-20261116-0003",
      "metric": {"key": "sales", "label": "Sales value"},
      "scope": {"region": "Hanoi", "channel": "MT", "sku": "PWD-BAG285"},
      "deviation_pct": -47.0,
      "baselines": {"agree": 3, "total": 3},
      "cause": "Mainly because outlet purchases fell",
      "action": {"text": "Check stock and delivery at the channel's focal point", "recipient": "Regional RSM/ASM"}
    }
  ],
  "weak_signals": 74,
  "data_notes": [
    "The figures leave out NPP-HCMC-01 (Ho Chi Minh City, Traditional trade) because its sell-out data is missing on 14–15 Nov 2026.",
    "The figures leave out NPP-HCMC-01 (Ho Chi Minh City) because its sell-in data is missing on 14–15 Nov 2026.",
    "Also, older data problems left out of the figures: 11."
  ],
  "sources": [
    {"name": "sales_daily", "label": "Sales value", "through": "2026-11-15", "stale": false}
  ]
}
```

Only the wording changes with `lang`; the figures are the same. The log ids in the text line come from the day the example was built, not from the run date.

### AlertSummary

The alerts in the brief above (at most 3) are AlertSummary objects. Each one is an incident: series of the same region, channel, metric and direction that start in the same week are grouped, so one alert can cover several SKUs.

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Alert id, used in `GET /alerts/{id}` |
| `metric` | object | `key` is the stable name from `metrics.yaml`; `label` is the name in the language of the brief (`lang`) |
| `scope` | object | Where the deviation is. A level that does not apply is `null`. `sku` is a string, or `null` when the alert covers several SKUs; `skus` (added 19/11/2026) is the list of every SKU of the alert, one or more |
| `deviation_pct` | number | Percent units, negative when below the baseline |
| `baselines` | object | How many of the baselines agree that the value is off, out of the total |
| `cause` | string or null | Cause found by the calculation, ready to display. When no factor is clear, the sentence "Nguyên nhân chưa đủ chắc để kết luận" followed by the share of each factor in percent. `null` for a price alert, or when the split cannot be computed. Unchanged in v1 |
| `cause_split` | object or null | Added 19/11/2026. The numbers behind `cause` (ADR 0006): `main` (`outlets`, `per_outlet`, `price` or `null`), `clear` (boolean), `outlets_share`, `per_outlet_share`, `price_share` (fractions of 1, not percent; they add up to 1). `null` when `cause` is `null` |
| `action` | object or null | Suggested next step and who should take it. `null` when the cause is not clear, because the brief prints no action then, and for price alerts in the issue file |

The issue file also holds, per alert, these fields (ADR 0009, ADR 0010); all are optional for clients:

| Field | Type | Meaning |
|---|---|---|
| `start_week` | string | Monday of the first week of the run of flagged weeks, for "open since" |
| `week_start` | string | Monday of the week the alert is about |
| `gap_vnd` | number | One week's gap in VND, summed over the SKUs; the money at stake, not multiplied by days open |
| `actual` | number | The week's value in VND, summed over the SKUs |
| `baseline` | number | Mean of the baselines that agreed, summed over the SKUs |
| `text` | string | The alert sentence as printed in the brief, in the brief's language |
| `baselines.agreed` | list of strings | Names of the baselines that agreed for at least one SKU (`yoy`, `l4w`, `seasonal`) |

### AlertDetail

`GET /alerts/W-20261116-0003`

AlertSummary plus the fields below. This example is the third alert of the brief above, cut to 7 of the 12 weeks of the trend. It is illustrative: the final week and the card figures come from the demo data and the code, the other weeks, the baseline values per week and the waterfall steps are made up, and `skus` and `cause_split` are shown here. `baseline_items` has three items (`yoy`, `l4w`, `seasonal`); one is shown in full, and the other two have the same shape.

```json
{
  "id": "W-20261116-0003",
  "metric": {"key": "sales", "label": "Doanh số"},
  "scope": {"region": "Hà Nội", "channel": "MT", "sku": "PWD-BAG285", "skus": ["PWD-BAG285"]},
  "deviation_pct": -47.0,
  "baselines": {"agree": 3, "total": 3},
  "cause": "Chủ yếu do số điểm bán có mua giảm",
  "cause_split": {"main": "outlets", "clear": true, "outlets_share": 0.9756, "per_outlet_share": 0.0234, "price_share": 0.0010},
  "action": {"text": "Kiểm tra tồn kho và giao hàng tại đầu mối kênh", "recipient": "RSM/ASM vùng"},
  "run_at": "2026-11-16T07:00:12+07:00",
  "baseline_items": [
    {"key": "yoy", "label": "Cùng kỳ năm trước", "expected": 3064603572, "actual": 1650732265, "deviation_pct": -46.1, "agrees": true}
  ],
  "charts": {
    "trend": {
      "type": "line",
      "title": "Doanh số, Hà Nội, kênh MT, PWD-BAG285",
      "unit": "VND",
      "categories": ["2026-W40", "2026-W41", "2026-W42", "2026-W43", "2026-W44", "2026-W45", "2026-W46"],
      "series": [
        {"name": "Thực tế", "values": [3432342517, 1604654442, 1714874800, 1674566926, 1984278338, 1627219916, 1650732265], "role": "actual"},
        {"name": "Mức nền", "values": [3280000000, 3190000000, 3150000000, 3120000000, 3100000000, 3110000000, 3115650327], "role": "baseline"}
      ]
    },
    "breakdown": {
      "type": "waterfall",
      "title": "Vì sao doanh số giảm",
      "unit": "VND",
      "categories": ["Mức nền 4 tuần", "NPP-HN-01", "NPP khác", "Thực tế"],
      "series": [
        {"name": "Tổng", "values": [2980000000, null, null, 1650732265], "role": "total"},
        {"name": "Thay đổi", "values": [null, -1100000000, -229267735, null], "role": "delta"}
      ]
    }
  },
  "evidence": {
    "columns": ["date", "region", "channel", "sku", "buying_outlets", "units", "net_value_vnd"],
    "rows": [
      ["2026-11-09", "Hanoi", "MT", "PWD-BAG285", 254, 3210, 167372271],
      ["2026-11-10", "Hanoi", "MT", "PWD-BAG285", 231, 3432, 177606574]
    ],
    "csv_url": "/api/v1/alerts/W-20261116-0003/evidence.csv"
  }
}
```

| Field | Type | Meaning |
|---|---|---|
| `run_at` | string | When the Watch run that produced the alert finished. Not in the issue file yet |
| `baseline_items[].key` | string | `yoy` (same period last year), `l4w` (last four weeks) or `seasonal` |
| `baseline_items[].expected` | number or null | That baseline's value for the alert week, summed over the alert's SKUs; `null` when any SKU lacks it |
| `baseline_items[].actual` | number | The alert's actual, the same in every item |
| `baseline_items[].deviation_pct` | number or null | Percent units; `null` when `expected` is `null` or 0 |
| `baseline_items[].agrees` | boolean | `true` only if this baseline flagged a deviation for every SKU of the alert. For an alert with several SKUs it can therefore show fewer agreeing items than `baselines.agree` of the card, which counts a baseline that agreed for at least one SKU |
| `charts.trend` | Chart | A `line`: 12 weeks ending at the alert week. Series `actual` and one `baseline`: for each week the mean of the baselines available that week, summed over the alert's SKUs (`null` where none is available). `categories` are ISO weeks, `YYYY-Www`; unit `VND`. On the last point the baseline equals the card's baseline only when every available baseline agreed |
| `charts.breakdown` | Chart or null | A `waterfall` of where the change comes from. The start bar is the clean 4-week level used by the cause split (label "Mức nền 4 tuần" / "4-week level"), not the card's baseline. One step for the top member: the distributor code, or the SKU code when the alert's rows have no distributor. One step "others" (omitted when there is no other member). The end bar is `actual`; the steps add up exactly. `null` for price alerts, or when the reference level is missing. Members are read with the same exclusions as the rest of Watch |
| `evidence.rows` | list | Source rows behind the alert, in the order of `columns`. Not built yet |

### Chart

A chart is data, not a picture. Python chooses the type by rule, and the interface only draws it:

- A time axis gives `line`.
- One category axis gives `bar_h`.
- A cause breakdown gives `waterfall`.
- A single figure gives `number`.

| Field | Type | Meaning |
|---|---|---|
| `type` | string | `line`, `bar_h`, `waterfall` or `number` |
| `title` | string | Ready to display |
| `unit` | string | Unit of the values |
| `categories` | list | Labels along the axis |
| `series` | list | Items of `name`, `values` and `role` (`actual`, `baseline`, `delta` or `total`). `values` lines up with `categories`; `null` means no value at that position |
| `value`, `deviation_pct` | number | Only for `number`, which has `unit` and no `series` |

Line example:

```json
{
  "type": "line",
  "title": "Doanh số, Hà Nội, kênh MT, PWD-BAG285",
  "unit": "VND",
  "categories": ["2026-W40", "2026-W41", "2026-W42", "2026-W43", "2026-W44", "2026-W45", "2026-W46"],
  "series": [
    {"name": "Thực tế", "values": [3432342517, 1604654442, 1714874800, 1674566926, 1984278338, 1627219916, 1650732265], "role": "actual"},
    {"name": "Mức nền", "values": [3280000000, 3190000000, 3150000000, 3120000000, 3100000000, 3110000000, 3115650327], "role": "baseline"}
  ]
}
```

Waterfall example (illustrative figures; the steps add up: 2 980 000 000 - 1 100 000 000 - 229 267 735 = 1 650 732 265). The `total` series holds the start and end bars; the `delta` series holds the steps between them.

```json
{
  "type": "waterfall",
  "title": "Vì sao doanh số giảm",
  "unit": "VND",
  "categories": ["Mức nền 4 tuần", "NPP-HN-01", "NPP khác", "Thực tế"],
  "series": [
    {"name": "Tổng", "values": [2980000000, null, null, 1650732265], "role": "total"},
    {"name": "Thay đổi", "values": [null, -1100000000, -229267735, null], "role": "delta"}
  ]
}
```

Number example (illustrative figures):

```json
{"type": "number", "title": "Doanh số miền Tây, tuần 46", "unit": "VND", "value": 1840000000, "deviation_pct": -8.0}
```

### AskRequest

`POST /ask`

```json
{"text": "Doanh số Milo miền Tây tuần này so với cùng kỳ năm trước thế nào?", "conversation_id": null}
```

| Field | Type | Meaning |
|---|---|---|
| `text` | string | The question |
| `conversation_id` | string or null | `null` starts a new conversation; reuse the value from the previous answer for a follow-up |
| `alert_id` | string, optional | Added 19/11/2026. The alert card the question was asked from ("Ask follow-up"); Ask reads the alert's metric, scope and week as the starting point. Not built yet |
| `form` | object, optional | Added 19/11/2026. The `understood` parameters after the user edited the chips ("Edit"), in the same shape as `understood`. When present, Ask uses them instead of reading them from `text` again. Not built yet (`Assistant.ask()` takes a `form` of its own, the model's filled form for tests, which is a different object) |

### Answer

The examples are illustrative. Fields marked "added 19/11/2026" are optional and additive (ADR 0010; ADR 0007 accepted in part, ADR 0008 accepted).

| Field | Type | Meaning |
|---|---|---|
| `lang` | string | Added 19/11/2026 (ADR 0008, accepted): `vi` or `en`, the language of `text`, `speech.text`, `refusal.message` and `suggestions`. Built |
| `status` | string | `answered`, `refused` or `insufficient_evidence`. `insufficient_evidence` is not built yet: today a weak-evidence case is a refusal with `refusal.reason` `weak_evidence` |
| `understood` | object or null | How the system read the question, so the user can check it. `null` when refused as out of scope |
| `understood.metric` | object | `key` is the stable name from `metrics.yaml`; `label` is the Vietnamese name, as in AlertSummary |
| `understood.period` | object | `from` and `to` dates and a display `label` |
| `understood.compare` | string | What the period is compared with, ready to display |
| `understood.filters` | object | Filters applied, for example `{"region": "Miền Tây"}` |
| `understood.changed` | list | The fields that differ from the previous turn of the same conversation, for example `["region"]` for a follow-up that only changes the region; empty for a first question |
| `text` | string | The answer or the refusal message, ready to display |
| `speech` | object | `text` is what is read aloud; `audio_url` points to `GET /speech/{log_id}` |
| `chart` | Chart or null | |
| `table` | object or null | `columns` and `rows` |
| `sources` | list | Items of `kind` (`data` or `doc`), `name` and `detail` |
| `headline` | object, optional | Added 19/11/2026. For the phone: the big number next to the small chart: `value`, `unit`, `deviation_pct` (percent units). Computed by code from the same figures as `chart`. Not built yet |
| `refusal` | object or null | Set when `status` is not `answered`. `reason` is `out_of_scope`, `unknown_metric`, `no_data`, `weak_evidence` or `service_unavailable`. `kind` (added 19/11/2026, ADR 0007 item 1, built) is the detailed value from `config/refusals.yaml`, for example `outside_project` or `forecast`; each kind maps to one `reason` |
| `clarify` | object, optional | Added 19/11/2026 (ADR 0007 item 7, built). Present when the answer is a question back, with `status: answered`, the question in `text` and the choices in `suggestions`: `{"ask_for": ["region", "sku"]}`. A client that ignores it still shows the question and the choices |
| `suggestions` | list | Follow-up questions the user can ask next |

Example (a), answered:

```json
{
  "conversation_id": "C-0031",
  "lang": "vi",
  "status": "answered",
  "understood": {
    "metric": {"key": "sales", "label": "Doanh số"},
    "period": {"from": "2026-11-09", "to": "2026-11-15", "label": "Tuần 46/2026"},
    "compare": "Tuần 46/2025",
    "filters": {"region": "Miền Tây"},
    "changed": []
  },
  "text": "Doanh số miền Tây tuần này thấp hơn cùng kỳ khoảng 8%.",
  "speech": {"text": "Doanh số miền Tây tuần này thấp hơn cùng kỳ khoảng 8 phần trăm.", "audio_url": "/api/v1/speech/A-20261116-0142"},
  "headline": {"value": 1840000000, "unit": "VND", "deviation_pct": -8.0},
  "chart": {"type": "number", "title": "Doanh số miền Tây, tuần 46", "unit": "VND", "value": 1840000000, "deviation_pct": -8.0},
  "table": null,
  "sources": [{"kind": "data", "name": "sales_daily", "detail": "09/11 đến 15/11/2026"}],
  "refusal": null,
  "suggestions": ["Doanh số miền Tây theo kênh", "Vì sao doanh số miền Tây giảm?"],
  "log_id": "A-20261116-0142"
}
```

Example (b), refused. Question: "Giá cổ phiếu Nestlé hôm nay bao nhiêu?"

```json
{
  "conversation_id": "C-0032",
  "lang": "vi",
  "status": "refused",
  "understood": null,
  "text": "Mình không trả lời được câu này vì nó nằm ngoài dữ liệu và tài liệu của dự án.",
  "speech": {"text": "Mình không trả lời được câu này vì nó nằm ngoài dữ liệu và tài liệu của dự án.", "audio_url": "/api/v1/speech/A-20261116-0143"},
  "chart": null,
  "table": null,
  "sources": [],
  "refusal": {
    "reason": "out_of_scope",
    "kind": "outside_project",
    "message": "Mình không trả lời được câu này vì nó nằm ngoài dữ liệu và tài liệu của dự án.",
    "suggestions": ["Doanh số", "Độ phủ", "Tỷ lệ hộ mua", "Thị phần", "Khuyến mãi"]
  },
  "suggestions": [],
  "log_id": "A-20261116-0143"
}
```

Example (c), insufficient evidence (not built yet: today the same case is a refusal with `reason: weak_evidence`), with a table and no chart. Question: "Vì sao thị phần Milo miền Tây tháng 9 giảm?" The table numbers are illustrative.

```json
{
  "conversation_id": "C-0033",
  "lang": "vi",
  "status": "insufficient_evidence",
  "understood": {
    "metric": {"key": "share", "label": "Thị phần"},
    "period": {"from": "2026-09-01", "to": "2026-09-30", "label": "Tháng 9/2026"},
    "compare": "Tháng 9/2025",
    "filters": {"region": "Miền Tây"},
    "changed": []
  },
  "text": "Chưa đủ bằng chứng để kết luận. Chỉ 1 trong 3 mức nền thấy lệch.",
  "speech": {"text": "Chưa đủ bằng chứng để kết luận. Chỉ 1 trong 3 mức nền thấy lệch.", "audio_url": "/api/v1/speech/A-20261116-0144"},
  "chart": null,
  "table": {
    "columns": ["Mức nền", "Kỳ vọng", "Thực tế", "Lệch (%)"],
    "rows": [
      ["Cùng kỳ năm trước", 21.4, 20.1, -6.1],
      ["4 tuần gần nhất", 20.2, 20.1, -0.5],
      ["Mùa vụ", 20.3, 20.1, -1.0]
    ]
  },
  "sources": [{"kind": "data", "name": "share_monthly", "detail": "Tháng 9/2026"}],
  "refusal": {
    "reason": "weak_evidence",
    "kind": "weak_evidence",
    "message": "Chưa đủ bằng chứng để kết luận. Chỉ 1 trong 3 mức nền thấy lệch.",
    "suggestions": ["Thị phần Milo miền Tây theo kênh"]
  },
  "suggestions": [],
  "log_id": "A-20261116-0144"
}
```

### Transcribe

`POST /speech/transcribe`. Multipart form with one field, `audio`.

```json
{"text": "Doanh số miền Tây tuần này thế nào", "duration_ms": 3200}
```

Built 19/11/2026. `audio` is 16-bit mono WAV (the voice page records it; other formats the model reads are accepted, with `duration_ms` `null`). `text` is `""` when the recording holds no speech: too short, too quiet, or flat like a tone or a hum, which is never sent to the model (it writes down a made-up question for a tone). 400 `invalid_request` for a broken WAV or one longer than 30 s; 503 `service_unavailable` when the model is down. The text is written exactly as said, never translated: Ask then tells the language from it. Also returns `contrast` (number or `null`, additive): the recording's speech contrast, so the threshold `speech_contrast` in `config/demo.toml` can be checked on real microphones.

### Speech

`GET /speech/{log_id}` returns `audio/mpeg`. It reads only text the system produced and logged; it does not accept free text. It returns 404 when that log record has no speech text.

Built 19/11/2026 for Ask: the spoken text is `result.speech` of the log record (`speech.text` of the Answer: 1 to 3 short sentences made from `text`, numbers only rounded, dates and units in words, data notes pointed to rather than read), read in the voice of `params.lang` (demo: edge-tts, `vi-VN-HoaiMyNeural` and `en-US-AvaNeural`). Audio is kept by voice and text, so the same answer is made once. For the brief to be read aloud, its log record needs `result.speech` too (Đức Anh).

### Report

`POST /reports`. Request:

```json
{"region": "Hà Nội", "week": "2026-W46"}
```

Response, with illustrative numbers:

```json
{
  "title": "Báo cáo Hà Nội, tuần 46/2026",
  "tiles": [
    {"metric": {"key": "sales", "label": "Doanh số"}, "value": 1840000000, "unit": "VND", "deviation_pct": -8.0, "through": "2026-11-15"},
    {"metric": {"key": "distribution", "label": "Độ phủ điểm bán"}, "value": 8120, "unit": "điểm bán", "deviation_pct": -4.5, "through": "2026-11-15"},
    {"metric": {"key": "penetration", "label": "Tỷ lệ hộ mua"}, "value": 31.2, "unit": "%", "deviation_pct": 0.6, "through": "2026-09"},
    {"metric": {"key": "share", "label": "Thị phần"}, "value": 20.1, "unit": "%", "deviation_pct": -6.1, "through": "2026-09"}
  ],
  "alerts": [
    {
      "id": "W-20261116-0003",
      "metric": {"key": "sales", "label": "Doanh số"},
      "scope": {"region": "Hà Nội", "channel": "MT", "sku": "PWD-BAG285"},
      "deviation_pct": -47.0,
      "baselines": {"agree": 3, "total": 3},
      "cause": "Chủ yếu do số điểm bán có mua giảm",
      "action": {"text": "Kiểm tra tồn kho và giao hàng tại đầu mối kênh", "recipient": "RSM/ASM vùng"}
    }
  ],
  "charts": [
    {
      "type": "bar_h",
      "title": "Doanh số theo kênh, Hà Nội, tuần 46",
      "unit": "VND",
      "categories": ["TT", "MT", "eCommerce", "OOH"],
      "series": [{"name": "Thực tế", "values": [610000000, 540000000, 690000000, 150000000], "role": "actual"}]
    }
  ]
}
```

| Field | Type | Meaning |
|---|---|---|
| `tiles` | list | Four items, one per metric |
| `tiles[].through` | string | Last period loaded for that metric, in the format of its cadence |

### Log list

`GET /logs?type=&date=&region=&limit=50`

| Query | Meaning |
|---|---|
| `type` | One of the record types below |
| `date` | `YYYY-MM-DD` |
| `region` | Region name |
| `limit` | Maximum items, default 50 |

```json
{
  "items": [
    {
      "log_id": "W-20261116-0003",
      "time": "2026-11-16T07:00:12+07:00",
      "type": "alert",
      "content": "Doanh số Hà Nội MT (PWD-BAG285) giảm 47,0%",
      "params": {"metric": "sales", "region": "Hà Nội", "channel": "MT", "sku": "PWD-BAG285"},
      "result": {"deviation_pct": -47.0, "baselines_agree": 3},
      "passed_gate": true
    },
    {
      "log_id": "A-20261116-0143",
      "time": "2026-11-16T09:14:40+07:00",
      "type": "refusal",
      "content": "Giá cổ phiếu Nestlé hôm nay bao nhiêu?",
      "params": {"reason": "out_of_scope"},
      "result": {"status": "refused"},
      "passed_gate": false
    }
  ]
}
```

| Field | Type | Meaning |
|---|---|---|
| `type` | string | `alert`, `weak_signal`, `brief`, `answer`, `refusal` or `data_error` |
| `content` | string | What was shown, or the question that was asked |
| `params` | object | What the record was computed from |
| `result` | object | What came out of the calculation |
| `passed_gate` | boolean | Whether the confidence gate let it through |

`GET /logs/{log_id}` returns one item of the same shape.

## Errors

```json
{"error": {"code": "not_found", "message": "Không tìm thấy cảnh báo W-20261116-0009", "log_id": "E-20261116-0003"}}
```

| Code | HTTP | When |
|---|---|---|
| `invalid_request` | 400 | Missing or malformed field |
| `not_found` | 404 | Unknown id, or no speech text for that log id |
| `service_unavailable` | 503 | Language model or speech service is down |
| `internal` | 500 | Anything else |

## Conversation context

`conversation_id` links follow-up questions. In the demo the context lives in process memory and is lost on restart (ADR 0004).

## Open questions

Questions 1 to 3 are closed (19/11/2026); question 4 stays open.

1. Closed. `cause` stays a string and may be `null`; the structured form is the additive `cause_split` (ADR 0009, ADR 0010). The brief prints no action when the cause is not clear, so `action` is `null` then.
2. Closed. One alert can group several SKUs; `scope.sku` is the single SKU or `null`, and `scope.skus` lists them all (ADR 0009, ADR 0010).
3. Closed. The "recorded, not alerted" lines are `recorded` and "open since week X" is `start_week` in the issue file (ADR 0009, ADR 0010).
4. Open. `checked` has no source in the brief code yet; the example values are placeholders. It stays in the contract, marked not built.

## Changing this contract

1. Additive change: update `app/schemas.py`, add a sample to `tests/`, add a line to the change log below.
2. Breaking change: write an ADR, add `/api/v2`, keep `/api/v1` until the interface has moved.

## Change log

- 14/11/2026: first proposal.
- 14/11/2026: accepted; week labels and `understood` shape corrected.
- 17/11/2026: additive: `data_notes`; `data_error` now only when no clean source remains.
- 18/11/2026: examples moved to the current data set (run date 2026-11-16, week 2026-W46, six regions, no province level, no `distribution_weekly` source); up to 3 alerts; `cause` for an unclear cause and `action` null noted as open questions. No field added, renamed or removed.
- 18/11/2026: additive: brief `sources`. Ids follow `audit.py` (`<A|W|B|E>-YYYYMMDD-NNNN`); `log_id` removed from the read-only examples (status, transcription, report) because the code never writes such a record; `brief` added to the log types; `action.text` names the distributor (TT) or says "tại đầu mối kênh"; `weak_signals` now comes from the brief code (the example shows the real 74).
- 18/11/2026: additive: brief `lang` (`vi` or `en`); the rule on language of user text corrected (it was "Vietnamese"): the response language, Ask by the question (ADR 0008, proposed), the brief by `lang` or `[language] default`. English brief example added; there is no `?lang=` parameter yet.
- 18/11/2026: additive wording: a week holding a day with an unknown SKU code makes that region and channel (every SKU and distributor) "chưa đánh giá được" in `data_notes` and out of the baseline history; no field added. Ask is unchanged.
- 19/11/2026: additive, ADR 0010 (every change is optional for clients; nothing renamed or removed): new section "Screens and endpoints" and a "Built" column per endpoint; AlertSummary `scope.skus` (list) and `cause_split` (object or null); `GET /brief` optional `region` filter; brief `week_start`, `week_end`, `recorded`, `weak_signal_ids`; alert `start_week`, `week_start`, `gap_vnd`, `actual`, `baseline`, `text`, `baselines.agreed`; AskRequest `alert_id` and `form`; Answer `headline`, `lang` (ADR 0008 accepted), `refusal.kind` and `clarify` (ADR 0007 accepted in part: items 1 and 7); AlertDetail `baseline_items` fields and `charts.trend` and `charts.breakdown` defined (12 weeks, 4-week-level waterfall by distributor or SKU); `checked` and `insufficient_evidence` marked not built; open questions 1 to 3 closed.
