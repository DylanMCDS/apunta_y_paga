# IDEA · Apunta y Cobra

> Challenge: Hackatón México 2026, cobros CoDi con la API de pey (no challenge number given) · Event: Hackatón México 2026 (pey · AI Builders México · SpaceXAI), team start 2026-12-06, team deadline 2026-12-12 12:00 America/Mexico_City. Tags: **[Decided]** · **[Recommended]** · **[To validate]**.
> Every pitch number comes from §10 with a source. §4 → vertical tasks · §6 → contract · §7 → spikes · §8 → acceptance.
> Sources: team idea doc `/workspace/apunta_y_paga-idea.md` (v5, Spanish; cited below as "idea §N") and `.uak/PROJECT.md`. Anything else is [To validate].

## 0. Name and brand (fixed at T0)
- Name: **Apunta y Cobra** [Decided: working name in idea doc and PROJECT.md] · repo: github.com/DylanMCDS/apunta_y_paga (public) · domain: [To validate] · tagline: "Apunta tu celular a la mesa. Cobra." [Recommended; 7 words, derived from idea §19].
- Hackathon rule: the project name must not contain "pey" or "CoDi" (rules §4–§7). "Apunta y Cobra" complies. Keep "pey"/"CoDi" out of the product name, repo display name and Portal entry.
- Renaming after T−50% needs a human `uak decision`.
- Look: the idea doc gives no visual references or brand color → [To validate: Dylan]. The design lock picks the direction from screenshots.

## 1. One line
For **small on-site businesses (fonda, taquería, barbería, taller, bar)**, who **lose minutes of staff time per table to the card terminal, split bill and change, and pay card commissions** (idea §1; no measured number: [To validate]), **Apunta y Cobra** lets them **point their phone at a table and send a CoDi push charge that arrives in the customer's bank app, confirmed live by webhook**, unlike **QR-to-pay table apps (sunday, Qlub, SumUp Table Pay, Toast Pay) that are card-centric, customer-initiated and need an existing POS** (idea §2).
Edge over other teams: [To validate: public hackathon repos/demos not reviewed]. Own differentiators from idea §2.3: business-initiated charge by physical gesture, CoDi/A2A first with card only as fallback, zero extra hardware, no customer app, light POS built in, number already verified and bound to the table.

## 2. Users
| Persona | Moment | Need | Flow step |
|---|---|---|---|
| Don Memo, owner of Taquería "El Fogón" (idea §6 example persona) | At the register, table asks for the bill | Charge a table without terminal or walking over | 4, 5 |
| Paco, waiter (same example) | Takes the order at table 4 | Capture the order fast (touch catalog; voice is P1) | 2 |
| Ana (and Luis), customers at table 4 | Sit down, want to see the bill and pay from their bank | Scan once, see live bill, accept in bank app, no app install | 1, 3, 5, 6 |

Personas are the idea doc's illustrative example, not interviewed users [To validate].

## 3. Demo case
Idea §6 walks one guide case: Taquería "El Fogón", 6 tables, owner Don Memo, waiter Paco, customers Ana and Luis at table 4, order of 4 al pastor + 2 suadero + 1 horchata grande + 1 Jarrito = $184.00, 10% tip → $202.40 split $101.20 each. This is an **illustrative scenario, not a real published case with a known outcome** → seeded as `demo_data: true`; a real business/case for the video is [To validate: Dylan]. Why this one: it exercises the whole chain (scan QR → WhatsApp join → live bill → request bill → point → CoDi charge → webhook → ticket) with a menu the team already specified.

## 4. Demo flow (6 steps or fewer, 3 min or less; each step = one vertical task)
| # | User does | Sees on screen | API | Prio |
|---|---|---|---|---|
| 1 | Customer scans the table 4 QR, which opens `wa.me/<number>?text=<pre-written message with the table/session code>` and links them to the session; the web page `/l/<token>` stays for live bill, split, pay and menu | WhatsApp: "Estás en la Mesa 4 de El Fogón" + link to the live bill; on the owner's map table 4 turns green "1 persona · Ana" (WebSocket). Without Meta credentials, the Fake WhatsApp adapter and/or simulated OTP on `/l/<token>` (see §7) | `POST /webhooks/whatsapp` (signed inbound; GET is Meta's verify handshake), `GET /l/{qr_token}`, `POST /auth/otp/verificar` (web fallback, OTP simulated), WS `/ws/negocio` | P0 |
| 2 | Waiter confirms the order from the touch catalog (seeded menu) | Customer page shows the live bill ($184.00, frozen prices) | `POST /sesiones/{id}/cargos`, WS `/ws/sesion/{id}` | P0 |
| 3 | Customer asks for the bill in WhatsApp ("la cuenta") or taps "Pedir la cuenta" on the web page (split + tip) | Table 4 blinks yellow on the map: "pidió la cuenta · $184 · dividida 2" | WhatsApp inbound or `POST /sesiones/{id}/pedir-cuenta` | P0 |
| 4 | **Wow:** owner opens Cobrar and points the phone camera at the table sign | Camera detects the ArUco marker, overlay box "Mesa 4" and the charge card (Ana $101.20 / Luis $101.20) | `GET /negocio/mapa` (marker_id → lugar), local ArUco detection | P0 |
| 5 | Owner taps "Cobrar a todos" | Customer's bank app shows the CoDi request (real charge through pey); fallback CoDi QR / payment link on the table page | `POST /sesiones/{id}/cobrar` → pey API CoDi push/QR/link | P0 |
| 6 | Customer authorizes in the bank app | Owner map: Ana "✅ pagado (CoDi)" driven by the pey webhook; table "liquidada"; customer sees the ticket in WhatsApp and on the web page | `POST /webhooks/pey/{negocio_id}`, WhatsApp send via the Cloud API (or Fake) port, WS events | P0 |

- Wow in one sentence: the owner points the phone at a table and a real CoDi charge lands in the customer's bank app, then flips to "pagado" live by webhook · seconds until the wow: ≤45 (step 4 reached from a pre-seeded open session).
- Hackathon rule (PROJECT.md "Sponsor requirements", "Pitch and video limits"): the video (≤3 min, whole CoDi flow from the Mensaje de Cobro to the project reacting to the result) must show a **real** CoDi Mensaje de Cobro (QR, push or link) created through the pey API and the app reacting to its status webhook. Decorative or simulated integration does not qualify. Steps 5–6 are that proof; they must be recorded with real pey calls.
- Plan B for steps that need network, camera or phone: step 4 falls back to tapping the table on the map (idea §17, N1/touch selection); step 5 to CoDi QR or payment link if the push does not arrive; a recorded video of the full flow is the final fallback (PROJECT.md "Plan B"), but it must still contain a real charge.
- Priorities, realistic for 4 humans / 5 agents / ~5.8 days:
  - **P0**: steps 1–6 above, the ledger/idempotent webhook handler, Nivel 2 (camera + ArUco marker) as the pointing method (idea §7.2 recommends it as base), seeded catalog, owner map, live bill, sign PDF with QR + marker, payment ladder CoDi push → CoDi QR/link.
  - **P1**: WhatsApp Cloud API connection (webhook verify + signed inbound + send, Fake adapter for tests/demo without credentials; idea §10, §12), voice order capture (idea §8.2; touch catalog is enough for the flow), "Pagar mi parte" self-pay, WhatsApp/web ticket, Nivel 1 compass pointing as fallback, menu scan with mandatory owner review (idea §8.1).
  - **P2**: Nivel 3 AR (stretch: native Unity app, Cloud Anchors, high effort, idea §7.3), WhatsApp virtual waiter (LLM mesero virtual on the Cloud API port), budget suggestions ("traigo $200") with optimizer and popularity engine (idea §8.3–8.5), CFDI invoice, loyalty, NL reports, other giros/counter mode.
  - Why the AI features are not P0: the demo flow does not need them; the charge is the scored core (C1 = 30). They only come in as P1/P2 if P0 is green. Each adds an external key, cost and failure mode.

## 5. Technical core
- Method: business-initiated charge. Marker detection (ArUco, js-aruco2 or OpenCV.js in a Web Worker, idea §7.2) resolves `marker_id → lugar_id`; backend computes split and tip (leftover cents to the host), creates one `cobro` per verified participant, calls the pey API, and advances state only from signed, idempotent pey webhooks plus a reconciliation job (idea §6.7, §9.3). Money state machines: idea §14. The LLM does **not** produce the key number: any LLM (voice order, menu scan, WhatsApp mesero virtual) only maps to catalog `producto_id`s; prices, totals, splits and budget combinations are deterministic code validated in the backend (idea §8 intro, §8.4).
- Anti-abuse rule (idea §16.1): a charge can only go to a number that is verified by the customer and is an active participant of an open session of that business today.
- Honest validation: real CoDi charge and webhook round-trip recorded; N2 detection range (idea's 7–10 m is a theoretical estimate) measured on the team's own devices and reported as measured, not as the estimate [To validate]. If menu scan ships: measured % of correct products on real menus (idea §18 proposes 15–20 menus) [To validate]. No public dataset applies.

## 6. Data (contract in `app/schemas/`)
| Entity | Key fields | Source (license) |
|---|---|---|
| negocio | id, nombre, giro, config_json, pey key (encrypted, server-only), webhook secret (encrypted) | seeded `demo_data` |
| lugar / letrero | lugar(id, nombre, plano_x, plano_y); letrero(qr_token, marker_id, revocado_en) | generated |
| cliente / participante | telefono_e164 (verified), nombre_opcional; participante(sesion_id, estado) | user-provided, consent required |
| sesion | id, lugar_id, estado (ABIERTA→CUENTA_PEDIDA→COBRANDO→PARCIAL→PAGADA→CERRADA), modo_division, propina_pct | app-generated |
| producto | id, nombre, tipo, precio_base, alias[], disponible | seeded menu `demo_data` (menu scan output if built) |
| cargo | sesion_id, producto_id, cantidad, precio_unitario_congelado, asignado_a[] | app-generated |
| cobro | sesion_id, participante_id, monto, propina, metodo (codi_push\|codi_qr\|link\|efectivo), estado (CREADO→ENVIADO→PAGADO\|RECHAZADO\|EXPIRADO\|ERROR\|CANCELADO), pey_referencia, idempotency_key | app + pey API |
| evento_pey | pey_event_id UNIQUE, tipo, payload_json, firma_valida | pey webhook |
| movimiento | cobro_id, tipo, monto, actor (append-only ledger) | app-generated |

Full model in idea §13; only the rows above are needed for P0. Exact pey field names: [To validate] against docs.pey.mx (idea §9.1).

## 7. AI and external APIs (each = a 30-min spike + a recorded fallback)
| Use | Model/API [To validate] | Key owner | Fallback |
|---|---|---|---|
| CoDi charge (push / QR / payment link), webhooks | pey API (docs.pey.mx, Bearer API key) [To validate: endpoints, fields, sandbox, push validity, payer data in webhook, refunds] | [To validate] | Same API, CoDi QR or payment link if push does not arrive (idea §9.2); recorded video must still show a real charge |
| **Risk:** pey production access | Must run in pey's production env; requires an integrator that is persona moral or persona física con actividad empresarial with its own CLABE, validated by pey, no guarantee before the close (PROJECT.md, rules §6.2, §6.3, §8.2). Idea §9.1 notes sandbox may be "próximamente" (unverified) | [To validate: who on the team has the entity and CLABE] | None in the rules: decorative/simulated integration does not qualify. Start the pey onboarding at T0; keep the rest of the app on a fake pey adapter for tests only |
| Customer number verification | WhatsApp Cloud API sender (join via `wa.me` + signed webhook; idea §6.1, §10) or OTP by WhatsApp/SMS for the web-only fallback [To validate] | Dylan (Meta credentials entered by him when the connection task is done) | Fake WhatsApp adapter and/or OTP simulated with `demo_data: true` and a remembered cookie (idea §6.1) for the demo; declare it |
| Pointing (N2) | In-browser ArUco: js-aruco2 or OpenCV.js (open-source libs, license [To validate]), `getUserMedia` | n/a (no key) | Tap table on the map; N1 compass (idea §7.1) is P1 |
| Voice order (P1) | STT Whisper-class + LLM with structured output against the catalog (idea §8.2) [To validate] | [To validate] | Touch catalog (idea §8.2) |
| Menu scan (P1/P2) | Multimodal LLM with structured output, mandatory owner review (idea §8.1) [To validate] | [To validate] | Seeded catalog / manual entry |
| WhatsApp Cloud API connection (P1) | Meta WhatsApp Cloud API: `GET`/`POST /webhooks/whatsapp` (GET is the verify handshake; POST is signed with the app secret, `X-Hub-Signature-256`). Port with a Fake adapter and a Cloud API adapter that reads only `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET` (idea §10, §12) | Dylan (he enters the credentials when this task is done; never commit them) | Fake adapter for tests and a demo without credentials; web table page still works for bill/split/pay and menu |
| Virtual waiter + budget optimizer (P2) | Cheap fast LLM with function calling on the WhatsApp port; OR-Tools or greedy knapsack (idea §8.3–8.4) [To validate] | [To validate] | Browsable digital menu with buttons on the web page (idea §17); Fake WhatsApp adapter |
| AR (P2 stretch) | Unity AR Foundation + ARCore Cloud Anchors (idea §7.3) | [To validate] | Auto-degrade to N2 camera mode (idea §7.3) |
| Ticket by WhatsApp, CFDI via PAC (P1/P2) | WhatsApp Cloud API send via the same port, PAC [To validate] | Dylan (same Meta credentials) | Ticket on the web page |

Secrets: pey credentials only in `.env`/secret manager, server-side; never in the public repo or client code (rules §8.6, §9.4).

## 8. Rubric → evidence
| Official criterion | Weight | Step/artifact that proves it |
|---|---|---|
| C1 Uso de CoDi y del API de pey | 30 | Steps 5–6: real CoDi Mensaje de Cobro created via pey API (push, with QR/link fallback) and the app reacting to the webhook result; idempotent signed webhook handler + reconciliation; video shows the charge from the Mensaje de Cobro to "pagado". Shows no-commission/instant/push as the business benefit |
| C2 Impacto y relevancia | 25 | §1 problem and users (fonda/barbería/taller without POS, idea §2.3 gaps); step 3→6 shows time saved at the bill; the numbers in the pitch only from §10; pilot or user evidence [To validate] |
| C3 Ejecución técnica | 15 | Money logic in deterministic code (split, tip, frozen prices, state machines idea §14), idempotency + locks, secrets server-side, anti-abuse rule §5, tests that grow, CI Verify green, test instructions ≤1000 words |
| C4 Experiencia y diseño | 15 | Step 1 (no app, one scan), step 4 (camera overlay), step 5 customer's payment moment, step 6 live confirmation; `.uak-shots/` + design-critic SHIP, Spanish es-MX UI, mobile-first |
| C5 Originalidad | 15 | Step 4 wow: business points the phone to charge a table; CoDi-first A2A flow with no POS and no hardware, versus card-centric QR table apps (idea §2.3); declared prior/third-party components |

## 9. Scope
Out: native AR app (Nivel 3) unless P0/P1 are done; Wi-Fi sensing/ESP32 hardware (discarded in v1); multi-business platform model B with fund dispersal (idea §9.4: start with model A, one business with its own pey account); CFDI invoicing, loyalty, other giros and counter mode, nightly reconciliation sweep, refunds (unless pey supports them); in-app (web) chat for the virtual waiter (the mesero virtual is WhatsApp-only) · Simulated with `demo_data: true`: the business, menu, tables, customers Ana/Luis, OTP / Fake WhatsApp verification, sales history; **not** the pey charge (must be real) · UI language: Spanish es-MX (keep product terms: Cobrar, Pedir la cuenta, Mesa, Apunta y Cobra); docs/specs in English · Ethics/data: verified number only used for charges and tickets of that business, explicit privacy notice and consent (idea §6.1, §16.4); no location tracking, no cameras on people, camera only reads markers on-device and stores no images; no recordings kept; do not store data the pey docs mark as non-storable (rules §8.6, §9.4); pey credentials never client-side; no fake data or multiple accounts presented as real (disqualifier, rules §7); the LLM never sets prices or moves money; allergen answers only from owner-declared data plus "confirm with staff" (idea §16.3); declare prior code and AI use in the Entrega.

## 10. Citable facts (verified on 2026-12-06 for hackathon pages; idea-file sources not re-verified)
| Fact | Source URL |
|---|---|
| Rules version 4 nov 2026; official Periodo de Construcción began 2026-11-14 | https://hackatonmexico.com/reglas |
| Postulación closes 2026-12-10 23:59 and Entregas close 2026-12-12 23:59 Hora Oficial (CDMX), Portal timestamp, no late entries | https://hackatonmexico.com/reglas |
| Rubric: C1 CoDi/pey 30, C2 impact 25, C3 technical 15, C4 UX/design 15, C5 originality 15; scored 1–10, weighted; tie-break C1 then C2 | https://hackatonmexico.com/reglas |
| Demo video ≤3 min showing the whole CoDi charge flow; description ≤500 words incl. pey API use; test instructions ≤1000 words | https://hackatonmexico.com/reglas |
| Project must generate at least one real CoDi Mensaje de Cobro through pey and react to its result; simulated integration does not qualify | https://hackatonmexico.com/reglas |
| Production use requires persona moral or persona física con actividad empresarial with own CLABE, validated by pey | https://hackatonmexico.com/reglas |
| Project name must not include "pey" or "CoDi"; team max 5; Demo Pública without invitation; pey credentials never in public repos or client code | https://hackatonmexico.com/reglas |
| Event overview (Hackatón México 2026, pey · AI Builders México · SpaceXAI; SEDECO CDMX aliado), portal | https://hackatonmexico.com/ and https://pey.build |
| ~21 M validated CoDi users (jun 2025) but low real use (cited by idea §18; not re-verified) | https://marketing4ecommerce.mx/pagos-digitales-codi-usuarios-en-mexico/ |
| CoDi failed to scale (idea §18; not re-verified) | https://dplnews.com/por-que-fracaso-codi-pagos-qr-mexico/ |
| Banxico pushing CoDi and DiMo, Mar 2026 (idea §18; not re-verified) | https://elceo.com/negocios/banxico-va-por-mas-pagos-digitales-impulsara-uso-codi-y-dimo-en-apps-de-bancos/ |
| pey official docs and OpenAPI spec (idea §9.1; endpoints not verified) | https://docs.pey.mx · https://docs.pey.mx/openapi.json |
| sunday: QR → web app, split, tips, reviews, POS integration, ~10–15 min saved per table (idea §2.1; not re-verified) | https://sundayapp.com/?p=34106 |
| SumUp Table Pay; Toast + sunday; Qlub (idea §2.1; not re-verified) | https://magicpay.sumup.com · https://pos.toasttab.com/partners/directory/sunday · https://stripe.com/mx/customers/qlub |
| ARCore persistent Cloud Anchors 1–365 days (P2 stretch; not re-verified) | https://codelabs.developers.google.com/codelabs/arcore-cloud-anchors |
