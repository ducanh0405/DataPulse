# API contract, version 1

Status: accepted, 14/11/2026. This file is the design until `app/schemas.py` exists. After that, the pydantic models and the OpenAPI document FastAPI generates from them are the source of truth, and this file keeps only the rules and examples.

## Rules

- Base path `/api/v1`. JSON, UTF-8.
- Within version 1 the contract only grows: new endpoints and new optional fields. Renaming or removing a field, or changing its meaning, needs `/api/v2` and an ADR.
- Clients ignore fields they do not know.
- Every response carries `log_id`, which finds the record in the audit log.
- Dates are `YYYY-MM-DD`. Timestamps are ISO 8601 with offset `+07:00`. Numbers are raw; the interface formats them. `deviation_pct` is in percent units, for example `-35.0`.
- Text meant for the user is Vietnamese and comes ready to display.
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

All examples use the demo scenario: run date 2026-11-11, with the two planted alerts for Cần Thơ and TP.HCM.

### Status

`GET /status`

```json
{
  "run_date": "2026-11-11",
  "sources": [
    {"name": "sales_daily", "label": "Doanh số", "cadence": "daily", "through": "2026-11-10"},
    {"name": "distribution_weekly", "label": "Độ phủ", "cadence": "weekly", "through": "2026-W45"},
    {"name": "penetration_monthly", "label": "Tỷ lệ hộ mua", "cadence": "monthly", "through": "2026-10"},
    {"name": "share_monthly", "label": "Thị phần", "cadence": "monthly", "through": "2026-10"}
  ],
  "log_id": "S-20261111-01"
}
```

| Field | Type | Meaning |
|---|---|---|
| `sources[].cadence` | string | `daily`, `weekly` or `monthly` |
| `sources[].through` | string | Last period loaded. Its format follows the cadence: a date, an ISO week or a month |

### Brief

`GET /brief?date=2026-11-11`

```json
{
  "run_date": "2026-11-11",
  "state": "alerts",
  "checked": {"metrics": 4, "regions": 5},
  "alerts": [
    {
      "id": "W-20261111-01",
      "metric": {"key": "distribution", "label": "Độ phủ điểm bán"},
      "scope": {"region": "Miền Tây", "province": "Cần Thơ", "channel": "GT", "sku": "UHT180-4"},
      "deviation_pct": -35.0,
      "baselines": {"agree": 3, "total": 3},
      "cause": "Nhà phân phối NPP-CT-01 hết hàng",
      "action": {"text": "Báo RSM Cần Thơ kiểm tra tồn kho NPP-CT-01", "recipient": "RSM miền Tây"}
    },
    {
      "id": "W-20261111-02",
      "metric": {"key": "sales", "label": "Doanh số"},
      "scope": {"region": "TP.HCM", "province": null, "channel": "MT", "sku": null},
      "deviation_pct": -18.0,
      "baselines": {"agree": 2, "total": 3},
      "cause": "Sản lượng mỗi điểm bán giảm, số điểm bán giữ nguyên",
      "action": {"text": "Kiểm tra khuyến mãi đối thủ và giá bán tại điểm bán", "recipient": "ASM, brand team"}
    }
  ],
  "weak_signals": 1,
  "data_error": null,
  "data_notes": [],
  "speech": {
    "text": "Sáng nay có hai cảnh báo. Độ phủ điểm bán ở Cần Thơ giảm 35 phần trăm. Doanh số kênh siêu thị ở TP.HCM giảm 18 phần trăm.",
    "audio_url": "/api/v1/speech/B-20261111-01"
  },
  "log_id": "B-20261111-01"
}
```

| Field | Type | Meaning |
|---|---|---|
| `state` | string | `alerts`: at least one alert passed the gate. `quiet`: checked, nothing to report. `data_error`: no clean source is left, or the data could not be loaded; no alerts are produced |
| `checked` | object | How many metrics and regions were checked |
| `alerts` | list | AlertSummary items, at most 3 |
| `weak_signals` | integer | Count of signals held back by the gate. They appear only in the audit log |
| `data_error` | object or null | Set only when `state` is `data_error` |
| `data_notes` | list of strings | Optional. One plain sentence for each source that failed the quality check and was excluded. Empty when all sources are clean. The other sources still ran, so `state` can be `alerts` or `quiet` with notes present |
| `speech.audio_url` | string | Points to `GET /speech/{log_id}` for this brief |

Second example, a data error (the only source failed the quality check and no clean source is left, so nothing was checked):

```json
{
  "run_date": "2026-11-11",
  "state": "data_error",
  "checked": {"metrics": 0, "regions": 0},
  "alerts": [],
  "weak_signals": 0,
  "data_error": {"file": "sales_daily.csv", "error_type": "missing_day", "detail": "Thiếu ngày 09/11"},
  "data_notes": ["Nguồn doanh số bị loại: thiếu ngày 09/11."],
  "speech": {
    "text": "Dữ liệu doanh số bị thiếu ngày 09/11 nên hôm nay không có cảnh báo.",
    "audio_url": "/api/v1/speech/B-20261111-02"
  },
  "log_id": "B-20261111-02"
}
```

### AlertSummary

The two alerts in the brief above are AlertSummary objects.

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Alert id, used in `GET /alerts/{id}` |
| `metric` | object | `key` is the stable name from `metrics.yaml`; `label` is the Vietnamese name |
| `scope` | object | Where the deviation is. A level that does not apply is `null` |
| `deviation_pct` | number | Percent units, negative when below the baseline |
| `baselines` | object | How many of the baselines agree that the value is off, out of the total |
| `cause` | string | Cause found by the calculation, ready to display |
| `action` | object | Suggested next step and who should take it |

### AlertDetail

`GET /alerts/W-20261111-01`

AlertSummary plus the fields below. The numbers in this example are illustrative. `baseline_items` has three items (`yoy`, `l4w`, `seasonal`); one is shown in full, and the other two have the same shape.

```json
{
  "id": "W-20261111-01",
  "metric": {"key": "distribution", "label": "Độ phủ điểm bán"},
  "scope": {"region": "Miền Tây", "province": "Cần Thơ", "channel": "GT", "sku": "UHT180-4"},
  "deviation_pct": -35.0,
  "baselines": {"agree": 3, "total": 3},
  "cause": "Nhà phân phối NPP-CT-01 hết hàng",
  "action": {"text": "Báo RSM Cần Thơ kiểm tra tồn kho NPP-CT-01", "recipient": "RSM miền Tây"},
  "run_at": "2026-11-11T07:00:12+07:00",
  "baseline_items": [
    {"key": "yoy", "label": "Cùng kỳ năm trước", "expected": 98, "actual": 65, "deviation_pct": -33.7, "agrees": true}
  ],
  "charts": {
    "trend": {
      "type": "line",
      "title": "Độ phủ điểm bán, Cần Thơ, kênh GT",
      "unit": "điểm bán",
      "categories": ["2026-W40", "2026-W41", "2026-W42", "2026-W43", "2026-W44", "2026-W45"],
      "series": [
        {"name": "Thực tế", "values": [101, 99, 100, 100, 98, 65], "role": "actual"},
        {"name": "Mức nền", "values": [99, 100, 100, 100, 100, 100], "role": "baseline"}
      ]
    },
    "breakdown": {
      "type": "waterfall",
      "title": "Vì sao độ phủ giảm",
      "unit": "điểm bán",
      "categories": ["Mức nền", "NPP-CT-01", "NPP khác", "SKU khác", "Thực tế"],
      "series": [
        {"name": "Tổng", "values": [100, null, null, null, 65], "role": "total"},
        {"name": "Thay đổi", "values": [null, -30, -3, -2, null], "role": "delta"}
      ]
    }
  },
  "evidence": {
    "columns": ["week_start", "province", "distributor_id", "sku", "active_outlets", "universe_outlets"],
    "rows": [
      ["2026-11-02", "Cần Thơ", "NPP-CT-01", "UHT180-4", 65, 100]
    ],
    "csv_url": "/api/v1/alerts/W-20261111-01/evidence.csv"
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
  "title": "Độ phủ điểm bán, Cần Thơ, kênh GT",
  "unit": "điểm bán",
  "categories": ["2026-W40", "2026-W41", "2026-W42", "2026-W43", "2026-W44", "2026-W45"],
  "series": [
    {"name": "Thực tế", "values": [101, 99, 100, 100, 98, 65], "role": "actual"},
    {"name": "Mức nền", "values": [99, 100, 100, 100, 100, 100], "role": "baseline"}
  ]
}
```

Waterfall example. The `total` series holds the start and end bars; the `delta` series holds the steps between them.

```json
{
  "type": "waterfall",
  "title": "Vì sao độ phủ giảm",
  "unit": "điểm bán",
  "categories": ["Mức nền", "NPP-CT-01", "NPP khác", "SKU khác", "Thực tế"],
  "series": [
    {"name": "Tổng", "values": [100, null, null, null, 65], "role": "total"},
    {"name": "Thay đổi", "values": [null, -30, -3, -2, null], "role": "delta"}
  ]
}
```

Number example:

```json
{"type": "number", "title": "Doanh số miền Tây, tuần 45", "unit": "VND", "value": 1840000000, "deviation_pct": -8.0}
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
    "period": {"from": "2026-11-02", "to": "2026-11-08", "label": "Tuần 45/2026"},
    "compare": "Tuần 45/2025",
    "filters": {"region": "Miền Tây"},
    "changed": []
  },
  "text": "Doanh số miền Tây tuần này thấp hơn cùng kỳ khoảng 8%.",
  "speech": {"text": "Doanh số miền Tây tuần này thấp hơn cùng kỳ khoảng 8 phần trăm.", "audio_url": "/api/v1/speech/A-0142"},
  "chart": {"type": "number", "title": "Doanh số miền Tây, tuần 45", "unit": "VND", "value": 1840000000, "deviation_pct": -8.0},
  "table": null,
  "sources": [{"kind": "data", "name": "sales_daily", "detail": "02/11 đến 08/11/2026"}],
  "refusal": null,
  "suggestions": ["Doanh số miền Tây theo kênh", "Vì sao doanh số miền Tây giảm?"],
  "log_id": "A-0142"
}
```

Example (b), refused. Question: "Giá cổ phiếu Nestlé hôm nay bao nhiêu?"

```json
{
  "conversation_id": "C-0032",
  "status": "refused",
  "understood": null,
  "text": "Mình không trả lời được câu này vì nó nằm ngoài dữ liệu và tài liệu của dự án.",
  "speech": {"text": "Mình không trả lời được câu này vì nó nằm ngoài dữ liệu và tài liệu của dự án.", "audio_url": "/api/v1/speech/A-0143"},
  "chart": null,
  "table": null,
  "sources": [],
  "refusal": {
    "reason": "out_of_scope",
    "message": "Mình không trả lời được câu này vì nó nằm ngoài dữ liệu và tài liệu của dự án.",
    "suggestions": ["Doanh số", "Độ phủ", "Tỷ lệ hộ mua", "Thị phần", "Khuyến mãi"]
  },
  "suggestions": [],
  "log_id": "A-0143"
}
```

Example (c), insufficient evidence, with a table and no chart. Question: "Vì sao thị phần Milo miền Tây tháng 10 giảm?" The table numbers are illustrative.

```json
{
  "conversation_id": "C-0033",
  "status": "insufficient_evidence",
  "understood": {
    "metric": {"key": "share", "label": "Thị phần"},
    "period": {"from": "2026-10-01", "to": "2026-10-31", "label": "Tháng 10/2026"},
    "compare": "Tháng 10/2025",
    "filters": {"region": "Miền Tây"},
    "changed": []
  },
  "text": "Chưa đủ bằng chứng để kết luận. Chỉ 1 trong 3 mức nền thấy lệch.",
  "speech": {"text": "Chưa đủ bằng chứng để kết luận. Chỉ 1 trong 3 mức nền thấy lệch.", "audio_url": "/api/v1/speech/A-0144"},
  "chart": null,
  "table": {
    "columns": ["Mức nền", "Kỳ vọng", "Thực tế", "Lệch (%)"],
    "rows": [
      ["Cùng kỳ năm trước", 21.4, 20.1, -6.1],
      ["4 tuần gần nhất", 20.2, 20.1, -0.5],
      ["Mùa vụ", 20.3, 20.1, -1.0]
    ]
  },
  "sources": [{"kind": "data", "name": "share_monthly", "detail": "Tháng 10/2026"}],
  "refusal": {
    "reason": "weak_evidence",
    "message": "Chưa đủ bằng chứng để kết luận. Chỉ 1 trong 3 mức nền thấy lệch.",
    "suggestions": ["Thị phần Milo miền Tây theo kênh"]
  },
  "suggestions": [],
  "log_id": "A-0144"
}
```

### Transcribe

`POST /speech/transcribe`. Multipart form with one field, `audio`.

```json
{"text": "Doanh số miền Tây tuần này thế nào", "duration_ms": 3200, "log_id": "T-0142"}
```

### Speech

`GET /speech/{log_id}` returns `audio/mpeg`. It reads only text the system produced and logged; it does not accept free text. It returns 404 when that log record has no speech text.

### Report

`POST /reports`. Request:

```json
{"region": "Miền Tây", "week": "2026-W45"}
```

Response, with illustrative numbers:

```json
{
  "title": "Báo cáo Miền Tây, tuần 45/2026",
  "tiles": [
    {"metric": {"key": "sales", "label": "Doanh số"}, "value": 1840000000, "unit": "VND", "deviation_pct": -8.0, "through": "2026-11-10"},
    {"metric": {"key": "distribution", "label": "Độ phủ điểm bán"}, "value": 8120, "unit": "điểm bán", "deviation_pct": -4.5, "through": "2026-W45"},
    {"metric": {"key": "penetration", "label": "Tỷ lệ hộ mua"}, "value": 31.2, "unit": "%", "deviation_pct": 0.6, "through": "2026-10"},
    {"metric": {"key": "share", "label": "Thị phần"}, "value": 20.1, "unit": "%", "deviation_pct": -6.1, "through": "2026-10"}
  ],
  "alerts": [
    {
      "id": "W-20261111-01",
      "metric": {"key": "distribution", "label": "Độ phủ điểm bán"},
      "scope": {"region": "Miền Tây", "province": "Cần Thơ", "channel": "GT", "sku": "UHT180-4"},
      "deviation_pct": -35.0,
      "baselines": {"agree": 3, "total": 3},
      "cause": "Nhà phân phối NPP-CT-01 hết hàng",
      "action": {"text": "Báo RSM Cần Thơ kiểm tra tồn kho NPP-CT-01", "recipient": "RSM miền Tây"}
    }
  ],
  "charts": [
    {
      "type": "bar_h",
      "title": "Doanh số theo tỉnh, tuần 45",
      "unit": "VND",
      "categories": ["Cần Thơ", "Vĩnh Long", "Cà Mau"],
      "series": [{"name": "Thực tế", "values": [610000000, 540000000, 690000000], "role": "actual"}]
    }
  ],
  "log_id": "R-0007"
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
      "log_id": "W-20261111-01",
      "time": "2026-11-11T07:00:12+07:00",
      "type": "alert",
      "content": "Độ phủ điểm bán Cần Thơ giảm 35%",
      "params": {"metric": "distribution", "region": "Miền Tây", "province": "Cần Thơ"},
      "result": {"deviation_pct": -35.0, "baselines_agree": 3},
      "passed_gate": true
    },
    {
      "log_id": "A-0143",
      "time": "2026-11-11T09:14:40+07:00",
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
| `type` | string | `alert`, `weak_signal`, `answer`, `refusal` or `data_error` |
| `content` | string | What was shown, or the question that was asked |
| `params` | object | What the record was computed from |
| `result` | object | What came out of the calculation |
| `passed_gate` | boolean | Whether the confidence gate let it through |

`GET /logs/{log_id}` returns one item of the same shape.

## Errors

```json
{"error": {"code": "not_found", "message": "Không tìm thấy cảnh báo W-20261111-09", "log_id": "E-0003"}}
```

| Code | HTTP | When |
|---|---|---|
| `invalid_request` | 400 | Missing or malformed field |
| `not_found` | 404 | Unknown id, or no speech text for that log id |
| `service_unavailable` | 503 | Language model or speech service is down |
| `internal` | 500 | Anything else |

## Conversation context

`conversation_id` links follow-up questions. In the demo the context lives in process memory and is lost on restart (ADR 0004).

## Changing this contract

1. Additive change: update `app/schemas.py`, add a sample to `tests/`, add a line to the change log below.
2. Breaking change: write an ADR, add `/api/v2`, keep `/api/v1` until the interface has moved.

## Change log

- 14/11/2026: first proposal.
- 14/11/2026: accepted; week labels and `understood` shape corrected.
- 17/11/2026: additive: `data_notes`; `data_error` now only when no clean source remains.
