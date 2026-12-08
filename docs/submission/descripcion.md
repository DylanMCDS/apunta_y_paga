# Apunta y Cobra: project description

**Status: DRAFT.** A real CoDi charge through pey production is recorded (APY-015, integrated: `docs/evidence/codi-charge.md`, 0.10 MXN, 2026-12-06). Steps 1-4 below describe screens still in progress; rewrite anything that does not ship.

Small on-site businesses (fondas, taquerías, barbershops, workshops, bars) lose staff minutes at every table to the card terminal, split bills and change. Apunta y Cobra lets the owner point a phone at a table and charge it with a CoDi request that lands in the customer's bank app, confirmed live.

## How it works

1. **Join.** Each table has a printed sign with a QR and an ArUco marker. The customer scans the QR, which opens a pre-written WhatsApp message to the business. The signed WhatsApp Cloud API webhook links their verified number to the table's open session. No app install.
2. **Order and bill.** The waiter adds items from a touch catalog. The customer sees the live bill with frozen prices and can split it and add a tip.
3. **Point.** The owner opens Cobrar and aims the camera at the sign. The marker is detected on-device (no images stored) and the table is selected.
4. **Charge.** "Cobrar a todos" creates one charge per verified participant through the pey API.
5. **Confirm.** pey calls our webhook; the table flips to "pagado" live and the customer gets the ticket.

## How the pey API is used

- **CoDi push** (`POST /codi/pn`): the Mensaje de Cobro goes to the participant's verified phone number, with the amount and a concept for the table.
- **CoDi QR** (`POST /codi/qr`): fallback when the push cannot be created. The QR is shown on the table page.
- **Payment link:** link creation is simulated by the demo pey adapter, which returns a placeholder URL. The webhook handler accepts `payment_link.status_updated` when pey reports `paid` and sends a `paymentLinkId`, used as the payment reference.
- **Webhooks:** `codi.pn.payment_received` and `codi.qr.payment_received` arrive at `POST /webhooks/pey/{negocio_id}`. We verify the Standard Webhooks signature over the raw body before parsing, deduplicate by event id, and only then move the charge to PAID. Nothing marks a charge as paid from the client.
- **Reconciliation:** every 60 s a job checks charges still waiting (ENVIADO) after 2 minutes and can mark them PAID or EXPIRED. The production lookup is not wired yet, so today only webhooks confirm payments. Unique transaction ids book a repeated payment once.
- **Money logic** is deterministic code: split with leftover cents to the host, tip, frozen prices, an append-only ledger and state machines. No LLM touches an amount.
- **Safety rule:** a charge only goes to a number verified by the customer who is an active participant of a session opened today at that business.

The pey key lives only in the server environment, never in the repo or the client.

## Data and honesty

The business (Taquería "El Fogón"), menu, tables and customers Ana and Luis are demo data (`demo_data: true`). The pey charge is not simulated. See `declaracion.md`.
