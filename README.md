<!-- docfiel:begin cover -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/cover-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/images/cover-light.svg">
  <img src="docs/images/cover-light.svg" alt="Apunta y Cobra: a phone points at a table's sign and the bill arrives split in two paid charges" width="100%">
</picture>
<!-- docfiel:end cover -->

# Apunta y Cobra

Point your phone at a table and charge it. A CoDi request lands in the customer's bank app and the table flips to "pagado" live, confirmed by the pey webhook. Built for Hackatón México 2026.

> **Status: draft.** A real CoDi charge through pey production is recorded in `docs/evidence/codi-charge.md`. Screenshots are PENDING.

## Screenshots

PENDING: to be added under `docs/screenshots/` once the UI screens are locked.

<!-- docfiel:begin screenshots -->
![The Cobrar screen: the camera frames the marker of Mesa 4, next to a charge card for $202.40 split between Ana and Luis](web/public/landing/cobrar-mesa4-1024.png)

The Cobrar screen with demo data, as shown on the landing page. The interface is in Spanish.
<!-- docfiel:end screenshots -->

## How it works

Customer scans the table QR and joins through WhatsApp (Cloud API). The waiter captures the order, the customer asks for the bill, and the owner aims the camera at the table's ArUco marker and taps "Cobrar a todos". The backend creates one pey CoDi charge per verified participant (CoDi push, then CoDi QR) and advances state only from signed, idempotent pey webhooks.

<!-- docfiel:begin flow -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/flow-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/images/flow-light.svg">
  <img src="docs/images/flow-light.svg" alt="The bill of one table in four steps: scan, order, point and paid" width="100%">
</picture>
<!-- docfiel:end flow -->

Details for judges: `docs/submission/`.

<!-- docfiel:begin architecture -->
## How it fits together

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/images/architecture-light.svg">
  <img src="docs/images/architecture-light.svg" alt="Architecture: web/ sends orders to app/ and receives events; app/ keeps records in the database, sends charges to pey and gets payments back, exchanges messages with WhatsApp, and sends menus to Claude" width="100%">
</picture>

- `web/` calls the FastAPI server in `app/` under `/api`, and receives live changes over WebSockets.
- `app/` stores tables, orders and charges in a database. The default is a SQLite file.
- `app/` creates charges in the pey API. pey reports payments to `/webhooks/pey/{negocio_id}`.
- WhatsApp sends customer messages to `/webhooks/whatsapp`, and `app/` replies through the WhatsApp Cloud API.
- `app/` calls the Claude API to read photographed menus and voice orders. The prices of an order always come from the database.

The [architecture guide](docs/architecture.md) follows a charge step by step, including what happens when it is not paid.
<!-- docfiel:end architecture -->

<!-- docfiel:begin components -->
## Components

| Folder | Role | Built with |
|---|---|---|
| `app/` | API, webhooks, scheduled jobs and the server for the built web client | Python, FastAPI |
| `web/` | Screens for the owner, the waiter and the customer | TypeScript, React, Vite |
| `mobile/ar/` | App that anchors each table to its place in the room with ARCore | C#, Unity |

`mobile/ar/` is built separately: see its [guide, in Spanish](mobile/ar/README.md). It registers anchors at `/negocio/anclas`, a route that `app/` does not have yet.
<!-- docfiel:end components -->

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

<!-- docfiel:begin install -->
### Before you start

Install these first:

- Python 3.12, the version in `.python-version`.
- `uv`, which installs the Python dependencies.
- Node.js with npm. The `Dockerfile` builds the web client with Node 22; the repo declares no other version.

### Try it without accounts

Set `DEMO_MODE=1` and `SEED_DEMO=1` in `.env` before you start the server. If the database is empty, the server creates the demo business El Fogón and opens a bill at Mesa 4.

The server listens on `http://127.0.0.1:8000`. Open `/negocio` for the map of tables and `/cobrar` for the camera.

A demo charge stays unpaid, because the Fake pey never sends the payment webhook. The [charge evidence](docs/evidence/codi-charge.md) explains, in Spanish, how to send a signed one.

The [configuration guide](docs/configuration.md) lists every variable and what stops working without it.
<!-- docfiel:end install -->

<!-- docfiel:begin run-one -->
### Work on the web client

Use two terminals. Keep the server running in the first one, and start Vite in the second:

```bash
cd web
npm run dev
```

Vite prints the address to open. It sends `/api` requests to `http://127.0.0.1:8000`.
<!-- docfiel:end run-one -->

<!-- docfiel:begin tests -->
### Checks

The server tests are the last command of the setup. These are the ones for the web client, from `web/`:

```bash
npm run test
```

```bash
npm run lint
```

The Unity app has .NET tests in `mobile/ar/Logic.Tests/`.
<!-- docfiel:end tests -->

<!-- docfiel:begin deployment -->
## Deployment

The repo has a `Dockerfile` and a Render blueprint, `render.yaml`. The [deployment guide](docs/deployment.md) covers both.
<!-- docfiel:end deployment -->

## Demo data

The business, menu, tables and customers are invented (`demo_data: true`). See `docs/submission/declaracion.md`.
