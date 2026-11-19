# API contract, version 1

Status: accepted, 14/11/2026. This file is the design until `app/schemas.py` exists. After that, the pydantic models and the OpenAPI document FastAPI generates from them are the source of truth, and this file keeps only the rules and examples.

## Rules

- Base path `/api/v1`. JSON, UTF-8.
- Within version 1 the contract only grows: new endpoints and new optional fields. Renaming or removing a field, or changing its meaning, needs `/api/v2` and an ADR.
- Clients ignore fields they do not know.
- Every response that logs a decision (an answer, a refusal, a brief, an alert, an error) carries `log_id`, which finds the record in the audit log. The id is `<A|W|B|E>-YYYYMMDD-NNNN`: A answer or refusal, W alert or weak signal, B brief, E data error; `NNNN` is four digits, the record's number in that day's log (`app/share/audit.py`). Read-only responses (status, transcription, report) have no `log_id`.
- Dates are `YYYY-MM-DD`. Timestamps are ISO 8601 with offset `+07:00`. Numbers are raw; the interface formats them. `deviation_pct` is in percent units, for example `-35.0`.
- Text meant for the user comes ready to display, in the language of the response (`lang`: `vi` or `en`). An Ask answer follows the language of the question (ADR 0008, proposed). The brief follows the `lang` argument of `build_brief`, or else `[language] default` in `config/demo.toml`, `vi` when unset. Most examples below are Vietnamese.
- A week is Monday to Sunday (ISO). `this week` means a different thing in each mode: in Ask it is the week to date (Monday to today), compared with the same number of days, same weekdays, in the comparison period; Watch compares the latest complete week before the run date.
- A refusal is a normal answer, HTTP 200 with a `status`. HTTP errors are for broken requests and broken services only.
- No authentication in the demo, which runs on one machine. The pilot adds company sign-in and scope by region.

## Endpoints

| Method and path | Screen | Purpose |
|---|---|---|
| `GET /status` | data status strip | Run date and how fresh each source is |
| `GET /brief?date=` | Morning brief | Alerts for one run date, or the quiet or data-error state |
| `GET /alerts/{id}` | Alert detail | Baselines, charts, source rows |
| `GET /alerts/{id}/evidence.csv` | Download button | Source rows as CSV |
| `POST /ask` | Ask | Answer a question, or refuse with a reason |
| `POST /speech/transcribe` | Ask bar, recording | Audio in, recognised text out |
| `GET /speech/{log_id}` | Listen buttons | Audio for the brief or answer with that log id |
| `POST /reports` | Report (nice to have, F11) | One-page report for a region and week |
| `GET /logs` and `GET /logs/{log_id}` | Audit log | List and read log records |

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

`GET /brief?date=2026-11-16`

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
| `checked` | object | How many metrics and regions were checked |
| `alerts` | list | AlertSummary items, at most 3 |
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
| `scope` | object | Where the deviation is. A level that does not apply is `null` |
| `deviation_pct` | number | Percent units, negative when below the baseline |
| `baselines` | object | How many of the baselines agree that the value is off, out of the total |
| `cause` | string | Cause found by the calculation, ready to display. When no factor is clear, the sentence "Nguyên nhân chưa đủ chắc để kết luận" followed by the share of each factor in percent |
| `action` | object or null | Suggested next step and who should take it. In the examples it is `null` when the cause is not clear, because the brief prints no action then (see Open questions) |

### AlertDetail

`GET /alerts/W-20261116-0003`

AlertSummary plus the fields below. This example is the third alert of the brief above. The weekly figures, the baseline and the split of the change come from the demo data and the code; the `yoy` item is the same week of 2025 added up by hand, so treat it as illustrative. `baseline_items` has three items (`yoy`, `l4w`, `seasonal`); one is shown in full, and the other two have the same shape.

```json
{
  "id": "W-20261116-0003",
  "metric": {"key": "sales", "label": "Doanh số"},
  "scope": {"region": "Hà Nội", "channel": "MT", "sku": "PWD-BAG285"},
  "deviation_pct": -47.0,
  "baselines": {"agree": 3, "total": 3},
  "cause": "Chủ yếu do số điểm bán có mua giảm",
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
        {"name": "Mức nền", "values": [null, null, null, null, null, null, 3115650327], "role": "baseline"}
      ]
    },
    "breakdown": {
      "type": "waterfall",
      "title": "Vì sao doanh số giảm",
      "unit": "VND",
      "categories": ["Mức nền", "Số điểm bán có mua", "Sản lượng mỗi điểm bán", "Giá bán thuần", "Thực tế"],
      "series": [
        {"name": "Tổng", "values": [3115650327, null, null, null, 1650732265], "role": "total"},
        {"name": "Thay đổi", "values": [null, -1429241152, -34275406, -1401504, null], "role": "delta"}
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
| `run_at` | string | When the Watch run that produced the alert finished |
| `baseline_items[].key` | string | `yoy` (same period last year), `l4w` (last four weeks) or `seasonal` |
| `baseline_items[].agrees` | boolean | Whether this baseline sees a deviation large enough to flag |
| `evidence.rows` | list | Source rows behind the alert, in the order of `columns` |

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
    {"name": "Mức nền", "values": [null, null, null, null, null, null, 3115650327], "role": "baseline"}
  ]
}
```

Waterfall example. The `total` series holds the start and end bars; the `delta` series holds the steps between them.

```json
{
  "type": "waterfall",
  "title": "Vì sao doanh số giảm",
  "unit": "VND",
  "categories": ["Mức nền", "Số điểm bán có mua", "Sản lượng mỗi điểm bán", "Giá bán thuần", "Thực tế"],
  "series": [
    {"name": "Tổng", "values": [3115650327, null, null, null, 1650732265], "role": "total"},
    {"name": "Thay đổi", "values": [null, -1429241152, -34275406, -1401504, null], "role": "delta"}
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
| `conversation_id` | string or null | `null` starts a new conversation; reuse the value from the previous answer for a follow-up |

### Answer

| Field | Type | Meaning |
|---|---|---|
| `status` | string | `answered`, `refused` or `insufficient_evidence` |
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
| `refusal` | object or null | Set when `status` is not `answered`. `reason` is `out_of_scope`, `unknown_metric`, `no_data`, `weak_evidence` or `service_unavailable` |
| `suggestions` | list | Follow-up questions the user can ask next |

Example (a), answered:

```json
{
  "conversation_id": "C-0031",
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
  "status": "refused",
  "understood": null,
  "text": "Mình không trả lời được câu này vì nó nằm ngoài dữ liệu và tài liệu của dự án.",
  "speech": {"text": "Mình không trả lời được câu này vì nó nằm ngoài dữ liệu và tài liệu của dự án.", "audio_url": "/api/v1/speech/A-20261116-0143"},
  "chart": null,
  "table": null,
  "sources": [],
  "refusal": {
    "reason": "out_of_scope",
    "message": "Mình không trả lời được câu này vì nó nằm ngoài dữ liệu và tài liệu của dự án.",
    "suggestions": ["Doanh số", "Độ phủ", "Tỷ lệ hộ mua", "Thị phần", "Khuyến mãi"]
  },
  "suggestions": [],
  "log_id": "A-20261116-0143"
}
```

Example (c), insufficient evidence, with a table and no chart. Question: "Vì sao thị phần Milo miền Tây tháng 9 giảm?" The table numbers are illustrative.

```json
{
  "conversation_id": "C-0033",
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

### Speech

`GET /speech/{log_id}` returns `audio/mpeg`. It reads only text the system produced and logged; it does not accept free text. It returns 404 when that log record has no speech text.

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

For the project owner to decide. None of these changes a field yet; the examples above show the current output of the brief code (`app/watch/brief.py`) as closely as the contract allows.

- `cause` is a string. When no factor is clear, the string holds the sentence "Nguyên nhân chưa đủ chắc để kết luận" and the share of each factor in percent, and the brief prints no action. The examples send `action: null` then. Decide whether `null` is allowed, or whether a structured `cause` (main factor and three shares) is needed, which would be an additive field.
- One alert can group several SKUs (the Southeast TT alert covers three). `scope` has one `sku`; the example sends `null`. Decide whether to add a list of SKUs.
- The brief also prints "Đã ghi nhận, không cảnh báo" lines (moves that match a promotion, for example eCommerce in HCMC, Hanoi and Mekong, up 21,8%, 25,9% and 25,5%) and "đang mở từ tuần ..." for each incident. Neither has a field in the brief yet.
- `checked` has no source in the brief code yet; the example values are placeholders.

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
