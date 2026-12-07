# TASKS · stateless backlog

State lives on the `claims` branch (`uak status`); this file holds only tasks. IDs are `APY-NNN`.
Priority is `P0/P1/P2`. Type is `setup/contract/spike/feature/bug/integration/demo/docs`. Check the graph with `uak graph`.
Source: `IDEA.md` (§4 flow steps, §6 contract, §7 spikes, §8 rubric). `Suggested agent` is a hint for `uak next`, not a reservation. On 2026-12-06 Dylan reassigned APY-002, APY-003, APY-005 and APY-009 to his agents (teammates had not started; they keep their later-wave tasks).
P1 items of IDEA.md §4 (WhatsApp Cloud API connection, voice order, "Pagar mi parte", WhatsApp ticket, N1 compass, menu scan) go in a later wave with `uak plan` only once every P0 is INTEGRATED, except APY-023 (WhatsApp Cloud API connection): published now so an idle Dylan agent can claim it. The mesero virtual is a WhatsApp bot, not an in-app chat (idea v6).

## APY-001 · Walking skeleton: FastAPI + Vite app, every dependency, deploy files

- **Type:** setup
- **Priority:** P0
- **Rubric / Spec:** C3 · `.uak/stacks/fastapi-react/STACK.md`
- **Suggested agent:** Dylan-cc
- **Estimate:** 90 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** pyproject.toml, uv.lock, app/__init__.py, app/main.py, app/config.py, app/routers/__init__.py, app/services/__init__.py, app/tests/__init__.py, app/tests/test_health.py, web/package.json, web/package-lock.json, web/index.html, web/vite.config.ts, web/tsconfig.json, web/tsconfig.app.json, web/tsconfig.node.json, web/eslint.config.js, web/src/main.tsx, web/src/App.tsx, web/src/index.css, web/src/lib/api.ts, web/src/lib/api.test.ts, web/src/lib/realtime.ts, web/src/test/, .env.example, Dockerfile, .dockerignore, render.yaml, .github/workflows/, .uak/bin/smoke-project, .gitignore
- **Freeze-Allowed:** no
- **Acceptance:**
  - Recipe: detail · Hero: the placeholder home page showing the `/api/health` status (APY-003 restyles it).
  - Backend per STACK.md: `app/main.py` auto-discovers `app/routers/*.py` and serves `web/dist`; `GET /api/health` returns `{"status":"ok"}`; `app/config.py` reads `PEY_API_KEY`, `PEY_WEBHOOK_SECRET`, `PEY_BASE_URL`, `DATABASE_URL`, `DEMO_MODE` from the environment only.
  - Every foreseeable dependency added once: fastapi, uvicorn, sqlmodel, httpx, pydantic-settings, qrcode, reportlab (sign PDF), opencv-contrib-python-headless (ArUco marker images), pytest, ruff; web: react, vite, tailwind v4, motion, vitest, @testing-library/react, jsdom, and the ArUco detector lib (js-aruco2 unless APY-005 says otherwise).
  - `web/package.json` has `"test": "vitest run"`; `web/src/lib/realtime.ts` exports a JSON WebSocket hook; `web/src/App.tsx` and `web/src/index.css` are the STACK.md placeholders that APY-003 restyles.
  - `.env.example` lists variable NAMES only (no values); `.env` stays git-ignored; no pey credential reaches `web/` (rules §8.6, §9.4).
  - `bash .uak/bin/uak deploy --write` created `Dockerfile`, `.dockerignore` and `render.yaml`; `uak init-smoke` set up the product smoke from STACK.md; CI runs it.
  - `bash .uak/bin/smoke` exits 0.
- **Tests:** health_returns_ok, config_never_exposes_pey_key_to_client
- **Verify:** `uv run pytest -q app/tests/test_health.py && npm --prefix web ci && npm --prefix web test && npm --prefix web run build && test -s render.yaml && test -s Dockerfile`
- **Next step:** follow STACK.md "Backend setup" then "Frontend setup", then run `bash .uak/bin/uak deploy --write` and `uak init-smoke` with the STACK.md command.

## APY-002 · Contract: schemas, tables, fixtures, realtime hub and pey port with a Fake

- **Type:** contract
- **Priority:** P0
- **Rubric / Spec:** C3 · `IDEA.md` §6
- **Suggested agent:** Dylan-cc
- **Estimate:** 90 min
- **Depends on:** APY-001
- **Uses contract:** APY-004
- **Paths:** app/schemas/, app/db.py, app/fixtures/, app/services/realtime.py, app/services/pey/__init__.py, app/services/pey/port.py, app/services/pey/fake.py, app/tests/test_contract.py
- **Freeze-Allowed:** no
- **Acceptance:**
  - Pydantic schemas and SQLModel tables for every IDEA.md §6 row: negocio, lugar, letrero, cliente, participante, sesion, producto, cargo, cobro, evento_pey (`pey_event_id` UNIQUE), movimiento (append-only); state enums for sesion and cobro exactly as IDEA.md §6.
  - `app/fixtures/` holds JSON for every API response in IDEA.md §4 (mapa, mesa, cuenta, cobro, webhook event, WS events), each with `"demo_data": true`; frontend tasks copy these shapes into their own mocks.
  - `app/services/realtime.py`: in-process pub/sub `publish(topic, event)` / `subscribe(topic)` for `negocio:{id}` and `sesion:{id}`.
  - `app/services/pey/port.py`: `PeyPort` protocol (create_charge, get_charge, verify_signature); `fake.py` is a Fake used only by tests and never wired by `app/config.py`.
  - Money is integer cents everywhere; no float.
- **Tests:** fixtures_validate_against_schemas, cobro_states_match_idea_contract, fake_pey_records_each_charge_once_per_idempotency_key
- **Verify:** `uv run pytest -q app/tests/test_contract.py`
- **Next step:** write `app/tests/test_contract.py` with the 3 names, then `app/schemas/__init__.py` from IDEA.md §6, then `uak red APY-002`.

## APY-003 · Design lock: direction, tokens, UI kit, shell and 3 locked screens

- **Type:** setup
- **Priority:** P0
- **Rubric / Spec:** C4 · `IDEA.md` §0, §8 (run with `/uak-design-lock`)
- **Suggested agent:** Dylan-cc4
- **Estimate:** 45 min
- **Depends on:** None
- **Uses contract:** APY-001
- **Paths:** web/DESIGN.md, web/src/index.css, web/src/lib/ui/, web/src/App.tsx, web/public/design-lock/
- **Freeze-Allowed:** no
- **Acceptance:**
  - Dylan picks one of 3 directions from screenshots; `web/DESIGN.md` records it with a recipe row per screen: owner map, Cobrar camera, customer table page, waiter catalog, payment/ticket, landing.
  - Tokens in `web/src/index.css`; AppShell + NavBar in `web/src/lib/ui/`; `web/src/App.tsx` wraps the auto-discovered features in the shell and routes by path (`/l/:token`, `/negocio`, `/cobrar`, `/`).
  - Locked screens at 1280 and 390 wide in `web/public/design-lock/screens/`: owner map, Cobrar camera overlay, customer table page. Spanish es-MX copy.
- **Test-First:** no (visual direction picked by a human from screenshots; nothing to assert first)
- **Verify:** `test -s web/DESIGN.md && ls web/public/design-lock/screens/*-1280.png && bash .uak/bin/uak lint`
- **Next step:** run `/uak-design-lock` and send Dylan the 3 direction screenshots.

## APY-004 · Spike: pey API CoDi charge and webhook round-trip

- **Type:** spike
- **Priority:** P0
- **Rubric / Spec:** C1 · `IDEA.md` §7 row 1, §9.1 of the idea doc
- **Suggested agent:** Dylan-cx
- **Estimate:** 60 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** spikes/pey/, docs/spikes/pey-codi.md
- **Freeze-Allowed:** no
- **Acceptance:**
  - `docs/spikes/pey-codi.md` records from https://docs.pey.mx/openapi.json the exact endpoints and fields for CoDi push, CoDi QR and payment link, the charge states, push validity, the webhook payload, its signature scheme and retries, sandbox availability, refunds, and which payer data must not be stored.
  - If credentials exist (in `.env` only), `spikes/pey/probe.py` (stdlib only, reads env vars) creates one real Mensaje de Cobro and receives its webhook; the redacted request/response pair goes to `spikes/pey/recorded/` with `"demo_data": true` as the Fake's source. Without credentials it says "not run: waiting for APY-006" and lists what is unverified.
  - No key, token or CLABE in any committed file.
- **Test-First:** no (spike: the output is a findings doc and recorded responses, not product code)
- **Verify:** `test -s docs/spikes/pey-codi.md`
- **Next step:** read the OpenAPI spec and fill the endpoint/field table in `docs/spikes/pey-codi.md`.

## APY-005 · Spike: ArUco marker detection in the phone browser

- **Type:** spike
- **Priority:** P0
- **Rubric / Spec:** C5 · `IDEA.md` §4 step 4, §7 row "Pointing (N2)"
- **Suggested agent:** Dylan-cx
- **Estimate:** 45 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** spikes/aruco/, docs/spikes/aruco.md
- **Freeze-Allowed:** no
- **Acceptance:**
  - `spikes/aruco/index.html` opens the rear camera (`getUserMedia`), detects markers in a Web Worker and draws a box with the marker id.
  - `docs/spikes/aruco.md` picks js-aruco2 or OpenCV.js with its license, the marker dictionary, the printed marker size, and the detection distance and fps MEASURED on the team's own phones (reported as measured, never the idea doc's 7–10 m estimate).
  - Camera frames are never stored or sent anywhere.
- **Test-First:** no (spike: measures a library on real devices)
- **Verify:** `test -s docs/spikes/aruco.md && test -s spikes/aruco/index.html`
- **Next step:** build `spikes/aruco/index.html` with js-aruco2 and test it on a phone over HTTPS or localhost.

## APY-006 · pey production-access onboarding checklist

- **Type:** docs
- **Priority:** P0
- **Rubric / Spec:** C1 · `.uak/PROJECT.md` Event rules (sponsor requirements, rules §6.2, §6.3, §8.2)
- **Suggested agent:** Dylan-cc
- **Estimate:** 45 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** docs/pey-onboarding.md
- **Freeze-Allowed:** no
- **Acceptance:**
  - Human-assisted: Dylan names the integrator (persona moral or persona física con actividad empresarial), confirms the integrator has their own CLABE, and records the pey validation status and date. The doc records whether each item is done, not the CLABE or any key.
  - Checklist covers: account on https://pey.build, production validation request, API key creation, webhook URL registration (`/webhooks/pey/{negocio_id}` on the deployed URL), webhook secret, key rotation, and the 24 h compromise report to pey.
  - Secrets rule written out: keys only in `.env` and the host's secret settings, never committed, never client-side.
  - A dated fallback if validation is still pending at T−50%, recorded with `uak decision`.
- **Test-First:** no (documentation and a human checklist; nothing to execute)
- **Verify:** `test -s docs/pey-onboarding.md && ! grep -niE "bearer [a-z0-9_-]{16,}|clabe[^a-z]*[0-9]{18}" docs/pey-onboarding.md`
- **Next step:** ask Dylan who the integrator is and start the pey production validation on pey.build today.

## APY-007 · Portal postulación: team registered and linked by 2026-12-10 23:59

- **Type:** docs
- **Priority:** P0
- **Rubric / Spec:** C2 · `.uak/PROJECT.md` Event rules (rules §4–§7, §10): postulación closes 2026-12-10 23:59 America/Mexico_City
- **Suggested agent:** Dylan-cx
- **Estimate:** 30 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** docs/submission/postulacion.md
- **Freeze-Allowed:** yes
- **Acceptance:**
  - Human-assisted (Dylan): the project is registered on https://pey.build before 2026-12-10 23:59 America/Mexico_City; real deadline, not the freeze.
  - All four members (Dylan, Fernando, David, Sebastian) registered and linked to the team; the doc records each one's status and the date.
  - Project name "Apunta y Cobra" contains neither "pey" nor "CoDi"; team size 4 ≤ 5.
  - The confirmation/receipt is saved and referenced in the doc.
- **Test-First:** no (submission paperwork done by a human on the Portal)
- **Verify:** `test -s docs/submission/postulacion.md`
- **Next step:** Dylan registers the team on pey.build and invites the 3 others; write the status table.

## APY-008 · Demo-data seed: Taquería El Fogón

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C2 · `IDEA.md` §3
- **Suggested agent:** Dylan-cx
- **Estimate:** 90 min
- **Depends on:** APY-001, APY-002
- **Uses contract:** None
- **Paths:** app/seed/, app/services/seed.py, app/tests/test_seed.py
- **Freeze-Allowed:** no
- **Acceptance:**
  - `uv run python -m app.services.seed` creates El Fogón: 6 tables with plano x/y, one letrero each (qr_token, marker_id), and the menu with al pastor, suadero, horchata grande and Jarrito priced so the IDEA.md §3 order totals $184.00.
  - `--demo-session` opens table 4 with Ana and Luis verified and the §3 order loaded, so the wow is reachable in ≤45 s.
  - Every seeded row has `demo_data = true`; the UI can show the label.
  - Running it twice changes nothing.
- **Tests:** seed_creates_el_fogon_with_6_tables_and_markers, seed_menu_prices_make_demo_order_184, every_seeded_row_is_demo_data, seed_is_idempotent
- **Verify:** `uv run pytest -q app/tests/test_seed.py`
- **Next step:** write `app/seed/fogon.json` from IDEA.md §3, then the 4 tests.

## APY-009 · Money core: split, tip, frozen prices and state machines

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C3 · `IDEA.md` §5 (money state machines, idea doc §14)
- **Suggested agent:** Dylan-cc2
- **Estimate:** 2 h
- **Depends on:** APY-001
- **Uses contract:** APY-002
- **Paths:** app/services/money.py, app/services/states.py, app/tests/test_money.py
- **Freeze-Allowed:** no
- **Acceptance:**
  - Pure functions on integer cents: `split(total, tip_pct, participants, host)` → IDEA.md §3 case gives 10120 + 10120; leftover cents go to the host.
  - `states.py` allows only the transitions in IDEA.md §6 for sesion and cobro and raises on any other.
  - No LLM and no float anywhere in money code.
- **Tests:** splits_184_plus_10pct_tip_into_two_of_101_20, leftover_cent_goes_to_host, rejects_cobro_transition_from_pagado_to_enviado, sesion_reaches_pagada_only_after_cobrando
- **Verify:** `uv run pytest -q app/tests/test_money.py`
- **Next step:** write the 4 tests with the §3 numbers, stub `split`, `uak red APY-009`.

## APY-010 · Step 1: customer scans the table QR and joins (simulated OTP)

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C4 · `IDEA.md` §4 step 1
- **Suggested agent:** Sebastian
- **Estimate:** 3 h
- **Depends on:** APY-001, APY-002, APY-003
- **Uses contract:** APY-008, APY-011, APY-012, APY-023
- **Paths:** app/routers/mesa.py, app/services/mesa.py, app/tests/test_mesa.py, web/src/features/mesa/
- **Freeze-Allowed:** no
- **Acceptance:**
  - Recipe: detail · Hero: "Estás en la Mesa 4 de El Fogón" header with the live bill below (web page: live bill, split, pay and menu browsing; no in-app chat — the mesero virtual is WhatsApp, APY-023).
  - `GET /l/{qr_token}` returns negocio + lugar; a revoked or unknown token returns 404. This page stays the customer web surface even when the printed QR opens `wa.me`.
  - `POST /auth/otp/verificar` with the simulated code marks the number verified (`demo_data: true`, shown on screen), sets a remembered cookie, and makes the customer an active participant; publishes `participante_unido` on `negocio:{id}`. This web/OTP join is the fallback and the demo path without Meta credentials.
  - When the APY-023 WhatsApp port is present, an inbound WhatsApp message that contains the table/session code also links the sender's number (already verified by Meta) as an active participant and publishes the same `participante_unido` event. Do not reimplement the Cloud API here; use the port.
  - Privacy notice and consent shown before the number is used; the live bill (from `sesion:{id}`) renders with empty, loading, error and sample states.
- **Tests:** opens_mesa_4_for_valid_token, rejects_revoked_letrero_token, simulated_otp_verifies_number_and_flags_demo_data, joining_publishes_participante_unido
- **Verify:** `uv run pytest -q app/tests/test_mesa.py && npm --prefix web test -- src/features/mesa && npm --prefix web run build`
- **Next step:** write `app/tests/test_mesa.py` against the APY-002 fixtures, then the router.

## APY-011 · Owner live map of tables (WebSocket)

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C4 · `IDEA.md` §4 steps 1, 3, 6
- **Suggested agent:** David
- **Estimate:** 3 h
- **Depends on:** APY-001, APY-002, APY-003
- **Uses contract:** APY-008
- **Paths:** app/routers/negocio.py, app/routers/ws.py, app/services/mapa.py, app/tests/test_mapa.py, web/src/features/mapa/
- **Freeze-Allowed:** no
- **Acceptance:**
  - Recipe: map + panel · Hero: the floor plan with 6 tables colored by state.
  - `GET /negocio/mapa` returns each lugar with position, marker_id, session state, participants and paid/unpaid per person.
  - `WS /ws/negocio` and `WS /ws/sesion/{id}` relay the APY-002 realtime hub; table 4 turns green on `participante_unido`, blinks yellow on `cuenta_pedida`, shows "✅ pagado (CoDi)" per person and "liquidada" on `cobro_pagado`.
  - Tapping a table opens its charge card (plan B for step 4).
- **Tests:** mapa_lists_6_tables_with_marker_ids, table_state_follows_session_events, ws_negocio_relays_cobro_pagado
- **Verify:** `uv run pytest -q app/tests/test_mapa.py && npm --prefix web test -- src/features/mapa && npm --prefix web run build`
- **Next step:** write `app/tests/test_mapa.py`, then `GET /negocio/mapa` from the seed shape.

## APY-012 · Step 2: waiter touch catalog and live bill with frozen prices

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C4 · `IDEA.md` §4 step 2
- **Suggested agent:** Fernando
- **Estimate:** 3 h
- **Depends on:** APY-001, APY-002, APY-003
- **Uses contract:** APY-008, APY-011
- **Paths:** app/routers/cargos.py, app/services/cargos.py, app/tests/test_cargos.py, web/src/features/catalogo/
- **Freeze-Allowed:** no
- **Acceptance:**
  - Recipe: list · Hero: the seeded menu grid with quantity steppers and the running total.
  - `POST /sesiones/{id}/cargos` stores each line with `precio_unitario_congelado`; a later price change does not alter it; the §3 order totals $184.00.
  - Each confirmed order publishes `cuenta_actualizada` on `sesion:{id}`; the customer page updates without reload.
  - Refused on a session that is not ABIERTA.
- **Tests:** adds_cargo_with_frozen_unit_price, demo_order_totals_184, price_change_does_not_alter_frozen_cargo, rejects_cargo_on_closed_session
- **Verify:** `uv run pytest -q app/tests/test_cargos.py && npm --prefix web test -- src/features/catalogo && npm --prefix web run build`
- **Next step:** write `app/tests/test_cargos.py` with the §3 order, then the service.

## APY-013 · Step 3: customer asks for the bill (split and tip)

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C4 · `IDEA.md` §4 step 3
- **Suggested agent:** David
- **Estimate:** 2 h
- **Depends on:** APY-001, APY-002, APY-003, APY-009
- **Uses contract:** APY-011
- **Paths:** app/routers/cuenta.py, app/services/cuenta.py, app/tests/test_cuenta.py, web/src/features/cuenta/
- **Freeze-Allowed:** no
- **Acceptance:**
  - Recipe: flow · Hero: the split choice (igual / por consumo) with the tip selector and each person's amount. This web flow stays; the customer can also ask for the bill in WhatsApp ("la cuenta") once the APY-023 port and the mesero virtual exist. This task does not build the bot.
  - `POST /sesiones/{id}/pedir-cuenta` moves ABIERTA → CUENTA_PEDIDA using APY-009 `split`; the §3 case gives $101.20 each; publishes `cuenta_pedida` on `negocio:{id}`.
  - A second request on the same session is refused (409).
- **Tests:** pedir_cuenta_moves_session_to_cuenta_pedida, split_two_with_10pct_tip_gives_101_20_each, second_request_is_refused
- **Verify:** `uv run pytest -q app/tests/test_cuenta.py && npm --prefix web test -- src/features/cuenta && npm --prefix web run build`
- **Next step:** write `app/tests/test_cuenta.py`, then the service calling `split`.

## APY-014 · Step 4 (wow): Cobrar by pointing the camera at the table sign

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C5 · `IDEA.md` §4 step 4
- **Suggested agent:** Sebastian
- **Estimate:** 4 h
- **Depends on:** APY-001, APY-003, APY-005
- **Uses contract:** APY-002, APY-011, APY-015
- **Paths:** web/src/features/cobrar/
- **Freeze-Allowed:** no
- **Acceptance:**
  - Recipe: map + panel · Hero: the live camera view with the "Mesa 4" overlay box and the charge card (Ana $101.20 / Luis $101.20).
  - Detection runs in a Web Worker with the APY-005 library; `marker_id → lugar` comes from `GET /negocio/mapa`; an unknown marker shows nothing.
  - "Cobrar a todos" calls `POST /sesiones/{id}/cobrar` once (button disabled while pending).
  - Camera denied or no detection in 5 s → tap-the-table fallback; no frame is stored or uploaded; reduced motion respected.
- **Tests:** resolves_marker_to_mesa_4_overlay, ignores_marker_not_in_business_map, shows_tap_fallback_when_camera_denied, cobrar_a_todos_posts_once
- **Verify:** `npm --prefix web test -- src/features/cobrar && npm --prefix web run build`
- **Next step:** port the APY-005 worker into `web/src/features/cobrar/`, mock `/negocio/mapa` from the APY-002 fixture.

## APY-015 · Step 5: real CoDi charge through the pey API

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C1 · `IDEA.md` §4 step 5, §5 anti-abuse rule
- **Suggested agent:** Dylan-cx
- **Estimate:** 4 h
- **Depends on:** APY-001, APY-002, APY-009
- **Uses contract:** APY-004, APY-006
- **Paths:** app/routers/cobros.py, app/services/cobros.py, app/services/pey/client.py, app/tests/test_cobros.py, docs/evidence/codi-charge.md
- **Freeze-Allowed:** no
- **Acceptance:**
  - `POST /sesiones/{id}/cobrar` creates one `cobro` per verified active participant (CUENTA_PEDIDA → COBRANDO), each with a unique idempotency key, and calls pey through `app/services/pey/client.py` (httpx, Bearer key from `.env`, server-side only).
  - Anti-abuse: refuses a number that is not verified, not an active participant, or not in an open session of this business today.
  - Payment ladder: CoDi push → CoDi QR / payment link if push fails; the cobro stores `metodo` and `pey_referencia`.
  - The Fake adapter is used only in tests; with no `PEY_API_KEY` the endpoint answers 503 "pey no configurado", never a fake success.
  - `docs/evidence/codi-charge.md`: one REAL CoDi Mensaje de Cobro created in pey production with real credentials (date, amount, method, redacted reference, screenshot path). Required by the rules; simulated does not qualify.
- **Tests:** creates_one_cobro_per_verified_participant, refuses_charge_to_unverified_number, same_idempotency_key_does_not_call_pey_twice, falls_back_to_qr_link_when_push_fails
- **Verify:** `uv run pytest -q app/tests/test_cobros.py && test -s docs/evidence/codi-charge.md`
- **Next step:** write `app/tests/test_cobros.py` with the APY-002 Fake, then `client.py` from `docs/spikes/pey-codi.md` (or the OpenAPI spec if the spike is pending).

## APY-016 · Step 6: signed, idempotent pey webhook and ledger

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C1 · `IDEA.md` §4 step 6, §5
- **Suggested agent:** Dylan-cc
- **Estimate:** 3 h
- **Depends on:** APY-001, APY-002, APY-009
- **Uses contract:** APY-004, APY-015
- **Paths:** app/routers/webhooks.py, app/services/pey/webhook.py, app/services/ledger.py, app/tests/test_webhooks.py
- **Freeze-Allowed:** no
- **Acceptance:**
  - `POST /webhooks/pey/{negocio_id}` verifies the signature with the webhook secret from `.env` (scheme from APY-004); an invalid signature answers 401 and changes nothing.
  - Each event is stored once in `evento_pey` (`pey_event_id` UNIQUE); a duplicate answers 200 and changes nothing.
  - A paid event moves the cobro ENVIADO → PAGADO via APY-009, appends a `movimiento`, publishes `cobro_pagado`; when all cobros are paid the session becomes PAGADA.
  - Only fields the pey docs allow are stored.
- **Tests:** valid_signed_webhook_marks_cobro_pagado, invalid_signature_returns_401_without_state_change, duplicate_event_is_ignored, session_becomes_pagada_when_all_cobros_paid
- **Verify:** `uv run pytest -q app/tests/test_webhooks.py`
- **Next step:** write `app/tests/test_webhooks.py` with a signed fixture event from APY-002, then the router.

## APY-017 · Reconciliation of charges stuck without a webhook

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C1 · `IDEA.md` §5 (reconciliation job, idea doc §9.3)
- **Suggested agent:** Dylan-cc
- **Estimate:** 2 h
- **Depends on:** APY-001, APY-015, APY-016
- **Uses contract:** None
- **Paths:** app/routers/reconcile.py, app/services/reconcile.py, app/tests/test_reconcile.py
- **Freeze-Allowed:** no
- **Acceptance:**
  - A periodic job (router lifespan) and `POST /internal/reconciliar` ask pey for every cobro ENVIADO for more than N seconds and apply the result through the APY-016 ledger path, so state is identical to a webhook.
  - A cobro still pending at pey stays ENVIADO; an expired one moves to EXPIRADO and the table shows it.
- **Tests:** reconciles_enviado_cobro_paid_at_pey_without_webhook, leaves_pending_cobro_unchanged, expired_cobro_moves_to_expirado
- **Verify:** `uv run pytest -q app/tests/test_reconcile.py`
- **Next step:** write `app/tests/test_reconcile.py` with the Fake's `get_charge`, then the service.

## APY-018 · Customer payment moment, CoDi QR/link fallback and ticket

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C4 · `IDEA.md` §4 steps 5–6
- **Suggested agent:** Fernando
- **Estimate:** 3 h
- **Depends on:** APY-001, APY-002, APY-003
- **Uses contract:** APY-015, APY-016, APY-023
- **Paths:** app/routers/ticket.py, app/services/ticket.py, app/tests/test_ticket.py, web/src/features/pago/
- **Freeze-Allowed:** no
- **Acceptance:**
  - Recipe: flow · Hero: "Revisa tu app del banco: cobro de $101.20 de El Fogón", turning into the ticket when paid. The ticket is also sent on WhatsApp through the APY-023 port when it is configured; this task still implements the web ticket page, which remains the fallback.
  - Shows the CoDi QR / payment link fallback when the cobro method is QR/link or the push was not received.
  - `GET /sesiones/{id}/ticket` returns frozen items, tip, total and CoDi reference only after PAGADO (403 before).
  - Live update from `sesion:{id}` events; empty, loading, error and sample states.
- **Tests:** ticket_lists_frozen_items_tip_and_reference, ticket_refused_before_pagado, shows_qr_link_fallback_for_qr_method
- **Verify:** `uv run pytest -q app/tests/test_ticket.py && npm --prefix web test -- src/features/pago && npm --prefix web run build`
- **Next step:** write `app/tests/test_ticket.py`, then the page against the APY-002 cobro fixture.

## APY-019 · Printable table signs: PDF with QR and ArUco marker

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C5 · `IDEA.md` §4 P0 list ("sign PDF with QR + marker")
- **Suggested agent:** Dylan-cc2
- **Estimate:** 2 h
- **Depends on:** APY-001, APY-002, APY-005
- **Uses contract:** APY-008, APY-023
- **Paths:** app/routers/letreros.py, app/services/letreros.py, app/tests/test_letreros.py
- **Freeze-Allowed:** no
- **Acceptance:**
  - `GET /negocio/letreros.pdf` returns one sign per active table: table name, a QR that opens `wa.me/<number>?text=<pre-written message with the table/session code>` when WhatsApp is configured (APY-023; display number from the port), the public web URL `/l/{qr_token}` always printed on the sign (and used as the QR target when WhatsApp is not configured), and the ArUco marker (APY-005 dictionary and size) for its `marker_id`.
  - A revoked letrero is left out.
- **Tests:** pdf_has_one_sign_per_active_table, qr_encodes_whatsapp_or_table_link, marker_matches_lugar_mapping, revoked_letrero_is_excluded
- **Verify:** `uv run pytest -q app/tests/test_letreros.py`
- **Next step:** write `app/tests/test_letreros.py`, then generate one marker with OpenCV ArUco and lay out the PDF.

## APY-020 · End-to-end demo path test on the Fake pey

- **Type:** integration
- **Priority:** P0
- **Rubric / Spec:** C3 · `IDEA.md` §4 steps 1–6
- **Suggested agent:** Fernando
- **Estimate:** 2 h
- **Depends on:** APY-001, APY-010, APY-012, APY-013, APY-015, APY-016
- **Uses contract:** APY-008
- **Paths:** app/tests/test_demo_path.py
- **Freeze-Allowed:** no
- **Acceptance:**
  - One pytest walks scan → join → order $184 → pedir cuenta → cobrar → signed webhook → PAGADA on the real DB engine, with the Fake pey (tests only).
  - It also proves a duplicate webhook does not double-pay and an unverified number cannot be charged.
- **Tests:** demo_path_from_scan_to_pagado, duplicate_webhook_does_not_double_pay, unverified_number_cannot_be_charged
- **Verify:** `uv run pytest -q app/tests/test_demo_path.py`
- **Next step:** write the test from the seed's demo session and run it.

## APY-021 · Landing page the jury opens first

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C2 · `IDEA.md` §1, §4 wow, §10 (skill `landing-story`)
- **Suggested agent:** David
- **Estimate:** 3 h
- **Depends on:** APY-001, APY-003, APY-014
- **Uses contract:** APY-015
- **Paths:** web/src/features/landing/, web/public/landing/
- **Freeze-Allowed:** yes
- **Acceptance:**
  - Recipe: landing · Hero: a real screenshot of the Cobrar camera with "Mesa 4" and the charge card.
  - The one line from IDEA.md §1, the tagline, three steps (scan, point, cobra), every number with its §10 source, and the ask (try the demo). Spanish es-MX.
  - Screenshots at 1280×720 and 390×844 in `.uak-shots/APY-021/`.
- **Test-First:** no (static story page; judged by screenshots and the design critic)
- **Verify:** `npm --prefix web run build && bash .uak/bin/design-lint`
- **Next step:** run the skill `landing-story` with IDEA.md and the APY-014 screenshot.

## APY-022 · Submission package: description, test instructions, declaration, video, members

- **Type:** demo
- **Priority:** P0
- **Rubric / Spec:** C1 · `.uak/PROJECT.md` Event rules (rules §9, §10), `IDEA.md` §8
- **Suggested agent:** Dylan-cx
- **Estimate:** 3 h
- **Depends on:** APY-015, APY-016
- **Uses contract:** APY-021
- **Paths:** docs/submission/descripcion.md, docs/submission/instrucciones.md, docs/submission/declaracion.md, docs/submission/video.md, docs/submission/miembros.md, README.md
- **Freeze-Allowed:** yes
- **Acceptance:**
  - `descripcion.md` ≤ 500 words, says how the pey API is used (CoDi push/QR/link, webhooks, reconciliation).
  - `instrucciones.md` ≤ 1000 words, with the public demo URL (reachable without invitation, test credentials if any) and the steps a judge follows.
  - `declaracion.md`: prior and third-party components (libraries with licenses, ArUco lib, AI tools), what was built after 2026-11-14, and what is `demo_data` (business, menu, OTP).
  - `video.md`: link to the ≤ 3 min video showing a REAL CoDi charge from the Mensaje de Cobro to "pagado" by webhook; plan-B video link.
  - `miembros.md`: final member list matching the Portal; README in English with screenshots and setup.
  - Human-assisted: Dylan submits on https://pey.build before 2026-12-12 11:00 and saves the receipt.
- **Test-First:** no (submission documents and a video; checked by word counts and a human)
- **Verify:** `test -s docs/submission/descripcion.md && test -s docs/submission/instrucciones.md && test -s docs/submission/declaracion.md && test -s docs/submission/video.md && test -s docs/submission/miembros.md && test "$(wc -w < docs/submission/descripcion.md)" -le 500 && test "$(wc -w < docs/submission/instrucciones.md)" -le 1000`
- **Next step:** draft `descripcion.md` from IDEA.md §1 and §8, then record the video once APY-015 has a real charge.

## APY-023 · WhatsApp Cloud API connection: webhook verify + signed inbound + send via Cloud API, Fake adapter for tests

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** C4 · `IDEA.md` §4 step 1, §7 "WhatsApp Cloud API connection"; idea doc §6.1, §10, §12
- **Suggested agent:** Dylan-cc5
- **Estimate:** 3 h
- **Depends on:** APY-001, APY-002
- **Uses contract:** None
- **Paths:** app/services/whatsapp/, app/routers/whatsapp.py, app/tests/test_whatsapp.py
- **Freeze-Allowed:** no
- **Acceptance:**
  - `app/services/whatsapp/port.py` defines a `WhatsAppPort` protocol (verify_webhook, verify_signature, handle_inbound, send_message, wa_me_link). `app/services/whatsapp/fake.py` is a Fake used by tests and by the demo when credentials are absent; it never calls Meta. `app/services/whatsapp/cloud.py` is the Cloud API adapter: it reads only `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET` from settings (already listed in read `.env.example` and read `app/config.py`) and sends via Graph API `/{phone_number_id}/messages`.
  - The Cloud adapter is wired only when those env vars are set; with them empty the app uses the Fake and never pretends a real send succeeded.
  - `GET /webhooks/whatsapp` implements Meta's verify handshake: when `hub.mode=subscribe` and `hub.verify_token` matches `WHATSAPP_VERIFY_TOKEN`, return `hub.challenge` as plain text; otherwise 403.
  - `POST /webhooks/whatsapp` verifies `X-Hub-Signature-256` (HMAC-SHA256 of the raw body with `WHATSAPP_APP_SECRET`); an invalid or missing signature returns 401 and changes nothing. A valid inbound message that contains a table/session code links that WhatsApp sender's number as a verified participant of the matching open session (creates the session if needed) and can send a reply through the port (welcome + link to `/l/{qr_token}`).
  - No real token, app secret or phone number in any committed file. Dylan enters the Meta credentials himself once this task is done; the real adapter must then work with only those four env vars.
- **Tests:** get_webhook_verify_returns_challenge_when_token_matches, get_webhook_verify_rejects_wrong_token, post_inbound_with_valid_x_hub_signature_is_accepted, post_inbound_with_invalid_signature_returns_401_without_state_change, fake_adapter_records_and_sends_without_credentials, cloud_adapter_is_not_wired_when_env_vars_are_empty
- **Verify:** `uv run pytest -q app/tests/test_whatsapp.py`
- **Next step:** write `app/tests/test_whatsapp.py` with the 6 names, then the port and Fake, then the router; keep Cloud API calls behind the adapter.
