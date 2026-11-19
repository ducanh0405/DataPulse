# dashboard/

The user interface. The technology for the full dashboard is not chosen (web, Flutter or Rust). Whatever is chosen will call the API in [`../app/`](../app/README.md) and hold no calculation logic.

`voice/` (19/11/2026) is a plain HTML page for asking by voice (ADR 0005's approach, for voice only): hold to talk, see what was heard and understood, hear the answer. Served by the API at `/voice/`; run `uv run uvicorn app.api:create_app --factory` and open http://localhost:8000/.

## wireframes_EN/ and wireframes_VI/

Low-fidelity wireframes of the web app, exported as images, in English (`wireframes_EN/`) and Vietnamese (`wireframes_VI/`). The visual design language is not decided, so they are grayscale. Numbers in them are illustrative. These images are the only copy. The annotated HTML source was removed on 14/11/2026 and can be recovered from git history: `git show 26b3fe0:docs/project-description/wireframe-web.html`.

| English file | Vietnamese file | Screen |
|---|---|---|
| `00-navigation-map.png` | `00-so-do-dieu-huong.png` | Navigation map |
| `01-morning-brief.png` | `01-ban-tin-sang.png` | Morning brief (home) |
| `02-alert-detail.png` | `02-chi-tiet-canh-bao.png` | Alert detail: chart, baselines, cause breakdown, source rows |
| `03-ask.png` | `03-hoi-dap.png` | Ask: conversation, understood-question echo, ask bar states |
| `04-special-states.png` | `04-trang-thai-dac-biet.png` | Refusal, weak evidence, data error, no alerts |
| `05-report.png` | `05-bao-cao.png` | On-demand report |
| `06-audit-log.png` | `06-nhat-ky.png` | Audit log |
| `07-phone.png` | `07-dien-thoai.png` | Phone screens for field sales |
