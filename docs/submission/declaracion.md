# Declaration of prior and third-party components

**Status: DRAFT.** Licenses below were read from the installed package metadata on 2026-12-07.

## Built during the Periodo de Construcción (from 2026-11-14)

All application code in this repository (`app/`, `web/`, `docs/`) was written by the team after 2026-11-14, with the AI coding assistants listed below. No code was reused from a prior project. **Dylan to confirm this sentence before submitting.**

## AI tools used

- Claude (Anthropic) via Claude Code: coding agents that wrote and reviewed code under human direction.
- OpenAI Codex agents: same role.
- At runtime no LLM sets prices, totals or splits, or moves money. The WhatsApp virtual waiter, voice order and menu scan are not part of the P0 flow; if one ships, it is declared here.

## Third-party libraries

| Component | Use | License |
|---|---|---|
| FastAPI, Uvicorn | HTTP API and server | MIT / BSD-3-Clause |
| SQLModel, pydantic-settings | Data and settings | MIT |
| httpx | Calls to the pey and WhatsApp APIs | BSD-3-Clause |
| qrcode, reportlab | Table signs (PDF with QR and ArUco marker) | BSD |
| opencv-contrib-python-headless | ArUco marker generation | Apache-2.0 |
| js-aruco2 | In-browser ArUco detection | MIT |
| React, Vite, Tailwind CSS, Motion, Phosphor Icons | Web UI | MIT |
| pytest, Playwright, Vitest, ruff, oxlint | Tests and lint | dev only (MIT; Playwright Apache-2.0) |

External services: pey API (CoDi charges and webhooks) and the Meta WhatsApp Cloud API (number verification and messages; a Fake adapter is used when credentials are absent).

## What is `demo_data`

- The business "Taquería El Fogón", its 6 tables, the menu and prices, and customers Ana and Luis are invented (`demo_data: true`).
- Number verification: without Meta credentials, a simulated one-time code and a Fake WhatsApp adapter are used. They do not send real messages.
- The real CoDi charge is **not** demo data: it is a real Mensaje de Cobro created through the pey API. Recorded on 2026-12-06 (0.10 MXN, `codi_push`), evidence in `docs/evidence/codi-charge.md` (the demo video is still PENDING).

## Not claimed

No measured user numbers and no pilot are claimed. ArUco detection figures are only those measured in `docs/spikes/aruco.md`.
