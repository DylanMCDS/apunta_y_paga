# Architecture

<!-- docfiel:begin overview -->
Apunta y Cobra runs as one process. The FastAPI server in `app/` answers the API, receives the webhooks, runs the scheduled jobs and serves the built web client from `web/dist`.

```mermaid
flowchart LR
  web["web/ (browser)"] -->|"/api"| app["app/ (FastAPI)"]
  app -->|"/api/ws"| web
  app <--> db[("Database")]
  app -->|charges| pey["pey API"]
  pey -->|"/webhooks/pey/{negocio_id}"| app
  wa["WhatsApp Cloud API"] -->|"/webhooks/whatsapp"| app
  app -->|replies| wa
  app -->|"menus, voice orders"| claude["Claude API"]
  app -.->|"locks, events"| redis[("Redis, optional")]
```

Each outside service has a port with a real adapter and a fake one, in `app/services/pey/`, `app/services/whatsapp/` and `app/services/ai/`. The settings decide which one is used: see the [configuration guide](configuration.md).
<!-- docfiel:end overview -->

<!-- docfiel:begin code-map -->
## Where the code lives

| Path | What it holds |
|---|---|
| `app/main.py` | The application, the staff access check and the web client mount |
| `app/routers/` | One module per topic. `app/main.py` finds and registers every `router` by itself |
| `app/services/` | The rules: charges, money, states, participants and outside services |
| `app/db.py` | The database tables |
| `web/src/features/` | One folder per screen. `web/src/App.tsx` finds each `route.tsx` by itself |
| `web/src/lib/ui/` | Shared components and the map of tables |
<!-- docfiel:end code-map -->

<!-- docfiel:begin charge -->
## How a charge travels

1. The camera reads the ArUco marker of the table sign in a browser worker. `web/src/features/cobrar/detection.ts` matches its number with a table.
2. The web client calls `/sesiones/{sesion_id}/cobrar` for the open session of that table.
3. `app/services/cobros.py` checks that the customer asked for the bill and that the session was opened today. It charges only active participants with a verified phone.
4. The server locks the table, so two people cannot charge it at once, and splits the bill in whole cents.
5. For each person it asks pey for a CoDi push, a payment request that reaches their bank app. If pey refuses it, the server asks for a CoDi QR.
6. pey calls the webhook when someone pays. The server checks the signature on the raw body and ignores an event it already stored.
7. The payment changes the charge and the session, and the change goes to the open screens over WebSockets.

If pey does not answer in time, the server stops and does not try another method. The first request may have gone through, and a second one could charge the person twice.
<!-- docfiel:end charge -->

<!-- docfiel:begin states -->
## States

`app/services/states.py` holds the allowed changes and rejects any other.

```mermaid
stateDiagram-v2
  direction LR
  [*] --> ABIERTA
  ABIERTA --> CUENTA_PEDIDA: bill requested
  CUENTA_PEDIDA --> COBRANDO: charge sent
  COBRANDO --> PARCIAL: some paid
  COBRANDO --> PAGADA: all paid
  PARCIAL --> PAGADA: all paid
  PAGADA --> CERRADA
```

A charge goes from `CREADO` to `ENVIADO`. From there it ends as `PAGADO`, `RECHAZADO`, `EXPIRADO`, `ERROR` or `CANCELADO`.
<!-- docfiel:end states -->

<!-- docfiel:begin unpaid -->
## When a payment does not arrive

| Situation | What happens | Code |
|---|---|---|
| The customer did not get the push | They can ask for a QR once the push can no longer be paid | `app/services/cobros.py` |
| pey reports the push as expired or cancelled | A job that runs every 30 seconds replaces it with a pey payment link. It sends the link by WhatsApp to customers who accepted messages | `app/services/escalera.py` |
| The webhook was lost | A job that runs every 60 seconds asks pey about charges sent more than 2 minutes ago | `app/services/reconcile.py` |
| Something is still open at night | From 3:00, Mexico City time, a daily job compares the day's charges with pey | `app/services/barrido.py` |
| The customer pays in cash or with a card terminal | A signed-in member of staff marks the charge as paid | `app/services/pago_manual.py` |

The jobs run inside the server process. Two copies of the server run them twice.
<!-- docfiel:end unpaid -->

<!-- docfiel:begin live-updates -->
## Live updates

`/api/ws/negocio` sends the changes of the first business in the database, and `/api/ws/sesion/{sesion_id}` those of one table. Events travel inside the process, through `app/services/realtime.py`.

With `REDIS_URL` set, charge locks are shared between copies of the server and events are also published to Redis. No code in the server listens to those events yet, so a screen gets only the changes made by the copy it is connected to.
<!-- docfiel:end live-updates -->
