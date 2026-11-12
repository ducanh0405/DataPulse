# app/

Demo application code. Empty for now; nothing here is final until the tech stack is chosen.

Planned files (names may change):

| File | Purpose |
|---|---|
| `app.py` | User interface: morning brief, chat, microphone, charts |
| `assistant.py` | Lets the AI pick tools and keeps the conversation context |
| `tools.py` | The four tools: `query_metric`, `explain_change`, `search_docs`, `make_report` |
| `watch.py` | Daily run: baseline comparison, anomaly rules, confidence gate, morning brief |
| `charts.py` | Rules that pick the chart type, and the drawing code |
| `llm.py` | Language model calls (the only file to change when switching provider) |
| `speech.py` | Speech to text and text to speech (the only file to change when switching provider) |
| `metrics.yaml` | Metric dictionary: names, definitions, allowed filters |
