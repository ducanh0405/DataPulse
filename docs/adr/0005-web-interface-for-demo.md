# 0005. Plain web interface for the demo

Status: proposed, 14/11/2026. The user will decide later; the deadline is the end of 17/11.

## Context
The interface must be chosen by the end of 17/11, because the video is recorded on 20/11. Users are a brand team on laptops and field sales on phones. The pilot may deliver through Teams.

## Decision (proposed)
- Static HTML, CSS and JavaScript in `dashboard/`, served by the API.
- It follows the wireframes in `dashboard/wireframes/`.
- No calculation logic in it.
- The microphone is used through the browser.

## Alternatives considered
- Flutter: best on phones, but a new toolchain inside the build week. Revisit for the pilot.
- Rust desktop app: needs installation on managed devices.

## Consequences
- Nothing to install; works on phone and laptop.
- The browser allows the microphone only on localhost or HTTPS.
- Replacing it later costs only the interface, because all logic is behind the API.
