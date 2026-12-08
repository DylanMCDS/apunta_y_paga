# Test instructions for judges

**Status: DRAFT.** Items marked PENDING need Dylan before submission.

## Access

- Public demo URL: **https://apunta-y-paga.onrender.com** (opens without an invitation; free hosting sleeps when idle, so the first load can take up to a minute).
- Test credentials: none needed. The demo opens on the seeded business "El Fogón" (demo data).
- Use a phone with a camera and a modern browser (Chrome or Safari). Allow camera access when asked.
- Interface language: Spanish (es-MX).

## Steps (about 3 minutes)

1. **Open the demo URL** on your phone. You see the owner map of El Fogón with 6 tables.
2. **Join table 4 as a customer.** Open the table's `/l/<token>` page or scan the printed sign (`/negocio/letreros.pdf`). With Meta credentials set, you send the pre-written WhatsApp message. Without them, the demo uses a simulated one-time code (declared as demo data in `declaracion.md`). Table 4 turns green on the map.
3. **Order.** As the waiter, add the demo order from the catalog (4 al pastor, 2 suadero, 1 horchata, 1 Jarrito). The customer page shows the live bill, $184.00.
4. **Ask for the bill.** On the customer page tap "Pedir la cuenta", split between 2 with a 10% tip: $202.40, $101.20 each. Table 4 blinks yellow on the map.
5. **Point.** As owner open "Cobrar" and aim the camera at the table sign. A box "Mesa 4" and the charge card appear. If the camera or marker fails, tap table 4 on the map instead.
6. **Charge.** Tap "Cobrar a todos". Each verified participant receives a real CoDi request through pey. If the push cannot be created, the app falls back to a CoDi QR, shown on the table page.
7. **Pay.** Authorize in your bank app. The map shows the participant as "pagado (CoDi)" within seconds, driven by the pey webhook. When all have paid the table is "liquidada" and the ticket appears on the web page and in WhatsApp.

## Notes for judges

- A real CoDi charge moves real money. Use a small amount and your own account. **PENDING (Dylan): state here the amount limit the demo enforces, once decided.**
- Charges only go to numbers verified in an open session of that day. A table with no verified participants cannot be charged.
- Video of the full real flow: see `video.md`.

## Run locally (optional)

```
uv sync
cd web && npm install && npm run build && cd ..
cp .env.example .env   # fill PEY_API_KEY and PEY_WEBHOOK_SECRET locally; never commit
uv run uvicorn app.main:app
uv run pytest -q
```

Without `PEY_API_KEY`, `DEMO_MODE=1` runs a demo pey adapter whose charges are flagged `demo_data: true`. It does not count as a real charge.
