# dashboard/

The user interface. No code yet: the technology is not chosen (web, Flutter or Rust). Whatever is chosen will call the API in [`../app/`](../app/README.md) and hold no calculation logic.

## wireframes/

Low-fidelity wireframes of the web app, exported as images. The visual design language is not decided, so they are grayscale. Numbers in them are illustrative. These images are the only copy. The annotated HTML source was removed on 14/11/2026 and can be recovered from git history: `git show 26b3fe0:docs/project-description/wireframe-web.html`.

| File | Screen |
|---|---|
| `00-so-do-dieu-huong.png` | Navigation map |
| `01-ban-tin-sang.png` | Morning brief (home) |
| `02-chi-tiet-canh-bao.png` | Alert detail: chart, baselines, cause breakdown, source rows |
| `03-hoi-dap.png` | Ask: conversation, understood-question echo, ask bar states |
| `04-trang-thai-dac-biet.png` | Refusal, weak evidence, data error, no alerts |
| `05-bao-cao.png` | On-demand report |
| `06-nhat-ky.png` | Audit log |
| `07-dien-thoai.png` | Phone screens for field sales |
