# Apunta y Cobra

Point your phone at a table and charge it. A CoDi request lands in the customer's bank app and the table flips to "pagado" live, confirmed by the pey webhook. Built for Hackatón México 2026.

> **Status: draft.** A real CoDi charge through pey production is recorded in `docs/evidence/codi-charge.md`. Screenshots are PENDING.

## Screenshots

PENDING: to be added under `docs/screenshots/` once the UI screens are locked.

## How it works

Customer scans the table QR and joins through WhatsApp (Cloud API). The waiter captures the order, the customer asks for the bill, and the owner aims the camera at the table's ArUco marker and taps "Cobrar a todos". The backend creates one pey CoDi charge per verified participant (CoDi push, then CoDi QR) and advances state only from signed, idempotent pey webhooks.

Details for judges: `docs/submission/`.

## Stack

FastAPI + SQLModel (Python 3.12, `uv`), React + Vite + Tailwind (`web/`), js-aruco2 for in-browser marker detection.

## Setup

```
uv sync
cd web && npm install && npm run build && cd ..
cp .env.example .env     # names only in the example; fill values locally, never commit
uv run uvicorn app.main:app
uv run pytest -q
```

Environment variables: `PEY_API_KEY`, `PEY_WEBHOOK_SECRET`, `PEY_BASE_URL`, `DATABASE_URL`, `DEMO_MODE`, `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET`. With empty pey credentials the charges endpoints answer 503 unless you set `DEMO_MODE=1` in `.env`: then the app uses the Fake pey (responses flagged `demo_data: true`; development only, a fake charge is not a real one). With `PEY_API_KEY` set, the real client is used even in `DEMO_MODE`.

## Demo data

The business, menu, tables and customers are invented (`demo_data: true`). See `docs/submission/declaracion.md`.
