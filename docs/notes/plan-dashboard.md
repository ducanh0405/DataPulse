# Plan: finish the DataPulse dashboard

Approved in part on 2026-11-21 by the user. Coding has not started. Nothing is committed.

## Goal

Every wireframe screen (00–07, English and Vietnamese) works on synthetic sample data, in English and Vietnamese, dark and light, at laptop width 1440 px. Phone (390 px) is deferred for now: skip the phone wireframe 07 and all 390 px checks. Moving to the real API later changes one address.

## Decisions

- Contract beats wireframe for data. No invented metrics or endpoints. Remove the outlet-coverage tile from the sample data (docs/api-docs/api-contract.md:21 and PRODUCT.md:75 say the core does not produce it).
- EN/VI changes interface text only. Alert details and answers stay in the language the API sends (Vietnamese in the samples).
- Report (screen 05) is in scope.
- Ask conversation lives in the page and is lost on reload (no conversation state in the API yet).
- Voice: mic records and sends audio for transcription; sample mode returns the fixed text in dashboard/dashboard/public/mock/api/v1/speech/transcribe.json. Listen must work for the demo: OPEN, see below.
- AGENTS.md is kept on disk and ignored by git. The "agentRules" setting does not exist in the repo.
- The app already exists: dashboard/dashboard/ is Next.js 16, React 19, TypeScript (ADR 0005, accepted 2026-11-21). Build on the existing routes /alert, /ask, /log, /report and the existing components, dictionaries and mock data.
- Nothing is committed until the user asks.

## Steps

0. Preparation (one coder). Brief fixes: source names in English mode; the "−47%" label overlapping its line; show the data notes; fill the empty action slot. Split the dictionaries (src/i18n/vi.ts, en.ts) and the stylesheet (src/app/globals.css) per screen. Add one chart component drawing line, horizontal bar, waterfall and single number. Add one table component with sortable headers and fixed columns. Add the log-ID link component. Change the test script in dashboard/dashboard/package.json so new test files are picked up by pattern. Add dashboard/dashboard/AGENTS.md to the root .gitignore.
1. Alert detail /alert (wireframe 02): header (metric, scope, deviation, run time); 12-week chart with baseline band and circled week; three-baselines table (expected, actual, deviation, agrees); "where the drop comes from" waterfall; source rows from the contract columns with Download CSV (use the sample evidence CSVs); recommended action and recipient; log ID; Ask follow-up.
2. Ask /ask (wireframes 03, 04): conversation; "Understood" chips with Edit; one-sentence answer with Listen; Chart/Table switch; sources with log ID; follow-up chips; mic states idle / recording / transcribing; refusal with reason and suggested topics; "not enough evidence" with raw data; clarifying question.
3. Audit log /log (wireframe 06): filters for type, date and region; columns time, type, content, parameters, result, passed gate; refused rows stay visible; log-ID link opens its record (GET /logs/{log_id} in the contract).
4. Report /report (wireframe 05): region and week; 4 tiles (value, vs baseline, through-date); "alerts this week"; weekly sales line; sales by channel bars; Download as print / save to PDF (browser print stylesheet, no endpoint).

Each screen: loading, empty and error states (error shows the log ID when there is one). No sideways scrolling is not required yet (phone deferred).

Steps 1–4 run in parallel after step 0, one coder each, no shared files. Coders run typecheck and tests only; the runner runs the static build once per step, so builds do not collide.

5. Join and check (one coder, after 1–4): every navigation link works (brief → alert → ask → log; brief → ask). Screenshots of every screen, dark and light, EN and VI, at 1440 px. The user reviews them; the coder fixes findings in one batch.
6. Finish: run the impeccable detector once, then a fresh-eyes review. Write DESIGN.md (colours, font, components). Docs: remove the "UI not chosen" lines in README.md, docs/project-description/datapulse.md, kien-truc-va-quy-trinh.md and demo-tro-ly-giong-noi.md. Add a dated note to ADR 0001 and ADR 0003 pointing to ADR 0005 (do not rewrite them). Fix PRODUCT.md wording. Mark Report as in scope. Run one graph update (/graphify . --update) at the end. Files with uncommitted changes from before this session are edited only where step 6 needs it.

## Checks for every step

Typecheck, tests for the logic (chart geometry, sorting, filters), static build; independent re-run by the runner; the user looks at the screenshots.

## Open question

OPEN: the source of Listen audio for the demo (e.g. pre-generated audio files for the sample answers, served from the mock folder). Needs the user's yes on the tool before step 2 builds it.
