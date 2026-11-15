# Draft: message from Bảo to Đức Anh (16 Nov)

Drafted for Bảo to read, change and send. Nothing in Đức Anh's files was edited.

---

Hi Đức Anh,

Ask (the questions half) now works end to end on the synthetic data, on branch `feat/ask-core`: https://github.com/ducanh0405/DataPulse/compare/main...feat/ask-core . Before I open a pull request, a few things need your answer, because they touch your files.

1. **ADR 0006, one cause split for Watch and Ask** (`docs/adr/0006-shared-cause-split.md`). Ask's "why" answers (work item C2) wait for it. Proposal: one `explain_change` in `tools.py`, used by `watch.py` and the assistant, so the brief and an answer never give two causes for the same number.
2. **ADR 0007, small additions to the Answer shape** (`docs/adr/0007-answer-contract-additions.md`), items 1 to 8. All optional fields, so the contract only grows. New since you last saw it:
   - item 7: an ask-back is an `answered` answer with `clarify: {"ask_for": [...]}`;
   - item 8: numbers in `table` and `chart` come already rounded the way the sentence writes them, and every change is worked out from those figures, so the user's own division matches the sentence. Please have the screen write them without rounding again.
3. **"tuần này".** The contract reads "this week" as the latest complete week. Ask reads "tuần này" as this week so far (Monday to the latest day, compared like for like) and "tuần rồi / tuần trước" as the latest complete week. Noted in `app/metrics.yaml`. OK to change the contract's line?
4. **ADR 0005, the web screen, due 17/11.** I built a prototype of the Ask screen as plain HTML/JS in `dashboard/ask/`, following your wireframes 03 and 07, without a server: it shows saved real answers. It needs `POST /api/v1/ask` to go live. Who writes `app/api.py` (FastAPI is not installed yet)? I can, if you prefer to keep hosting.
5. **`app/README.md`** still says "No code yet". It is your file, so I left it: `app/` now has `periods.py`, `store.py`, `tools.py`, `answer.py`, `charts.py`, `assistant.py`, `understand.py`, `llm.py`, `audit.py`, `settings.py`.
6. **The work split** (trackboard, D6): you have not confirmed it yet. Watch (part B) is yours; I have not touched it.

Thanks!
