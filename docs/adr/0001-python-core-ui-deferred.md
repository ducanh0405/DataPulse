# 0001. Python core, user interface deferred

Status: accepted, 14/11/2026

## Context
The demo is due on 19/11 and the application on 22/11. Earlier drafts assumed Streamlit for both logic and interface. The core has to run without an interface, because Watch mode runs on a schedule and the pilot may deliver through Teams.

## Decision
- Processing code is Python in `app/`, exposed over an HTTP API (FastAPI).
- The interface lives in `dashboard/`. Its technology is not chosen (web, Flutter or Rust). It calls the API and holds no calculation logic.
- Tooling: uv, ruff, pytest, pre-commit, GitHub Actions. One dependency file, `pyproject.toml`.
- Charts: Python picks the chart type and returns a description; the interface draws it.

## Alternatives considered
- Streamlit for everything: fastest to build, but ties the logic to the interface.
- Rust desktop app (Tauri): needs installation on managed company devices and is weak on phones.
- Flutter: strong on phones, but a new toolchain inside a five-day build.

## Consequences
- The API contract must be fixed before interface work starts (roadmap step 5).
- The interface must be chosen by the end of 17/11, because the video on 20/11 needs a screen to record.
