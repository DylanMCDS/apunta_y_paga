# Brief · Apunta y Cobra · landing

The same for every variant: content comes from here, only the design changes. A beat marked MISSING is not
written on the page and not made up; the human fills IDEA.md and a new round picks it up.

- **The one line (§1):** For **small on-site businesses (fonda, taquería, barbería, taller, bar)**, who **lose minutes of staff time per table to the card terminal, split bill and change, and pay card commissions** (idea §1; no measured number: [To validate]), **Apunta y Cobra** lets them **point their phone at a table and send a CoDi push charge that arrives in the customer's bank app, confirmed live by webhook**, unlike **QR-to-pay table apps (sunday, Qlub, SumUp Table Pay, Toast Pay) that are card-centric, customer-initiated and need an existing POS** (idea §2).
- **Proof number, with its source (§10):** Rules version 4 nov 2026; official Periodo de Construcción began 2026-11-14 (source: https://hackatonmexico.com/reglas)
- **The wow (§4):** the owner points the phone at a table and a real CoDi charge lands in the customer's bank app, then flips to "pagado" live by webhook
- **How it works, steps (§4):**
  1. Waiter confirms the order from the touch catalog (seeded menu) -> Customer page shows the live bill ($184.00, frozen prices)
  2. Customer asks for the bill in WhatsApp ("la cuenta") or taps "Pedir la cuenta" on the web page (split + tip) -> Table 4 blinks yellow on the map: "pidió la cuenta · $184 · dividida 2"
  3. **Wow:** owner opens Cobrar and points the phone camera at the table sign -> Camera detects the ArUco marker, overlay box "Mesa 4" and the charge card (Ana $101.20 / Luis $101.20)
  4. Owner taps "Cobrar a todos" -> Customer's bank app shows the CoDi request (real charge through pey); fallback CoDi QR / payment link on the table page
  5. Customer authorizes in the bank app -> Owner map: Ana "✅ pagado (CoDi)" driven by the pey webhook; table "liquidada"; customer sees the ticket in WhatsApp and on the web page
- **Who it is for (§2):** Don Memo, owner of Taquería "El Fogón" (idea §6 example persona): Charge a table without terminal or walking over; Paco, waiter (same example): Capture the order fast (touch catalog; voice is P1); Ana (and Luis), customers at table 4: Scan once, see live bill, accept in bank app, no app install
- **The ask (`Ask:` line in IDEA.md):** MISSING (not in IDEA.md)

## Brand colors (from the project)
The project already has these colors (SVG fills). The color gene starts from them: use them as the palette's anchors, not a new palette.

- #863BFF (SVG fills)
- #EDE6FF (SVG fills)
- #7E14FF (SVG fills)
- #47BFFF (SVG fills)

## Material the project has

- illustration: web/public/favicon.svg
- product screenshot: web/ (the running app)

## Subject world
The agent building each variant lists 3-5 concrete things from this project's domain (its objects, instruments, units,
local vernacular) at the top of index.html in a comment, and uses at least one as a visual element (a shape, an
icon, a unit on a number, a word on a label). Not decoration from the genre: things the people in IDEA.md touch.
