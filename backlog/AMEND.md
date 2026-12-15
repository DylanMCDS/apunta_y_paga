# Amended tasks (uak plan --amend)

Append-only; the last section of an ID replaces its section in the backlog. Why: Paths can grow before review.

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
- **Acceptance:** Recipe: detail · Hero: "Estás en la Mesa 4 de El Fogón" header with the live bill below (web page: live bill, split, pay and menu browsing; no in-app chat — the mesero virtual is WhatsApp, APY-023)., `GET /l/{qr_token}` returns negocio + lugar; a revoked or unknown token returns 404. This page stays the customer web surface even when the printed QR opens `wa.me`., `POST /auth/otp/verificar` with the simulated code marks the number verified (`demo_data: true`, shown on screen), sets a remembered cookie, and makes the customer an active participant; publishes `participante_unido` on `negocio:{id}`. This web/OTP join is the fallback and the demo path without Meta credentials., When the APY-023 WhatsApp port is present, an inbound WhatsApp message that contains the table/session code also links the sender's number (already verified by Meta) as an active participant and publishes the same `participante_unido` event. Do not reimplement the Cloud API here; use the port., Privacy notice and consent shown before the number is used; the live bill (from `sesion:{id}`) renders with empty, loading, error and sample states.
- **Tests:** opens_mesa_4_for_valid_token, rejects_revoked_letrero_token, simulated_otp_verifies_number_and_flags_demo_data, joining_publishes_participante_unido
- **Verify:** `uv run pytest -q app/tests/test_mesa.py && npm --prefix web test -- src/features/mesa && npm --prefix web run build`
- **Next step:** write `app/tests/test_mesa.py` against the APY-002 fixtures, then the router.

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
- **Acceptance:** Recipe: flow · Hero: the split choice (igual / por consumo) with the tip selector and each person's amount. This web flow stays; the customer can also ask for the bill in WhatsApp ("la cuenta") once the APY-023 port and the mesero virtual exist. This task does not build the bot., `POST /sesiones/{id}/pedir-cuenta` moves ABIERTA → CUENTA_PEDIDA using APY-009 `split`; the §3 case gives $101.20 each; publishes `cuenta_pedida` on `negocio:{id}`., A second request on the same session is refused (409).
- **Tests:** pedir_cuenta_moves_session_to_cuenta_pedida, split_two_with_10pct_tip_gives_101_20_each, second_request_is_refused
- **Verify:** `uv run pytest -q app/tests/test_cuenta.py && npm --prefix web test -- src/features/cuenta && npm --prefix web run build`
- **Next step:** write `app/tests/test_cuenta.py`, then the service calling `split`.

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
- **Acceptance:** Recipe: flow · Hero: "Revisa tu app del banco: cobro de $101.20 de El Fogón", turning into the ticket when paid. The ticket is also sent on WhatsApp through the APY-023 port when it is configured; this task still implements the web ticket page, which remains the fallback., Shows the CoDi QR / payment link fallback when the cobro method is QR/link or the push was not received., `GET /sesiones/{id}/ticket` returns frozen items, tip, total and CoDi reference only after PAGADO (403 before)., Live update from `sesion:{id}` events; empty, loading, error and sample states.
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
- **Acceptance:** `GET /negocio/letreros.pdf` returns one sign per active table: table name, a QR that opens `wa.me/<number>?text=<pre-written message with the table/session code>` when WhatsApp is configured (APY-023; display number from the port), the public web URL `/l/{qr_token}` always printed on the sign (and used as the QR target when WhatsApp is not configured), and the ArUco marker (APY-005 dictionary and size) for its `marker_id`., A revoked letrero is left out.
- **Tests:** pdf_has_one_sign_per_active_table, qr_encodes_whatsapp_or_table_link, marker_matches_lugar_mapping, revoked_letrero_is_excluded
- **Verify:** `uv run pytest -q app/tests/test_letreros.py`
- **Next step:** write `app/tests/test_letreros.py`, then generate one marker with OpenCV ArUco and lay out the PDF.
## APY-030 · Arreglar build de Render: el Dockerfile no copia app/fixtures

- **Type:** bug
- **Priority:** P0
- **Rubric / Spec:** C4 · production incident: every Render deploy since 14:22 CDMX (5140f86 APY-014 … ed7b230) fails at build; live site stuck on 13417c5
- **Suggested agent:** Dylan-cc5
- **Estimate:** 0.5 h
- **Depends on:** APY-014
- **Paths:** Dockerfile
- **Reads:** web/src/features/cobrar/businessMap.ts, app/fixtures/cuenta.json, app/fixtures/mapa.json
- **Freeze-Allowed:** yes
- **Acceptance:** Root cause: the Dockerfile `web` stage does `WORKDIR /src/web` and `COPY web/ ./`, so `/src/app/fixtures/` is missing; `web/src/features/cobrar/businessMap.ts` imports `../../../../app/fixtures/cuenta.json` and `mapa.json`, so `RUN npm run build` (`tsc -b && vite build`) fails with TS2307 (+ two TS7006). Local builds pass because they see the whole repo., Fix with the smallest change: in the `web` stage, after `COPY web/ ./`, add `COPY app/fixtures /src/app/fixtures`. Do not change the imports, Render settings or env vars., After merge to main, Render auto-deploys: confirm the deploy is live and `GET https://apunta-y-paga.onrender.com/api/health` returns 200 (free instance may take ~30 s to wake). Report the deploy result in the evidence.
- **Tests:** none
- **Verify:** `rg -q '^COPY app/fixtures /src/app/fixtures' Dockerfile && npm --prefix web run build`
- **Next step:** add the COPY line, run Verify, open the PR, `uak done`. Codex reviews (cross-review).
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
- **Acceptance:** Recipe: flow · Hero: "Revisa tu app del banco: cobro de $101.20 de El Fogón", turning into the ticket when paid. The ticket is also sent on WhatsApp through the APY-023 port when it is configured; this task still implements the web ticket page, which remains the fallback., Shows the CoDi QR / payment link fallback when the cobro method is QR/link. When a CoDi push was not received («No me llegó»), shows instructions to ask the waiter to resend the charge and a Reintentar that rechecks the cobro (no QR: a push charge has no QR; re-issuing it as QR is APY-032)., `GET /sesiones/{id}/ticket` returns frozen items, tip, total and CoDi reference only after PAGADO (403 before)., Live update from `sesion:{id}` events; empty, loading, error and sample states.
- **Tests:** ticket_lists_frozen_items_tip_and_reference, ticket_refused_before_pagado, shows_qr_link_fallback_for_qr_method
- **Verify:** `uv run pytest -q app/tests/test_ticket.py && npm --prefix web test -- src/features/pago && npm --prefix web run build`
- **Next step:** write `app/tests/test_ticket.py`, then the page against the APY-002 cobro fixture.


## APY-036 · "No me llegó" calls the reissue endpoint and shows the CoDi QR

- **Type:** bug
- **Priority:** P1
- **Rubric / Spec:** C1 · Wave 1 · known gap: the button only flips local state; APY-032 built `POST /sesiones/{id}/cobros/{participante_id}/qr` but nothing calls it; idea §9.2 ladder step 2
- **Suggested agent:** Dylan-cx2
- **Estimate:** 1 h
- **Depends on:** APY-018, APY-032
- **Uses contract:** None
- **Paths:** web/src/features/pago/Pago.tsx, web/src/features/pago/Reissue.test.tsx, app/routers/cobros.py
- **Reads:** app/routers/cobros.py, web/src/lib/api.ts
- **Freeze-Allowed:** yes
- **Acceptance:** Recipe: flow · Hero: the CoDi QR that replaces "Revisa tu app del banco" after "No me llegó". Tapping "No me llegó" POSTs once to `/sesiones/{sesion}/cobros/{participante_id}/qr` (button disabled while pending), renders the returned QR payload as a scannable QR and the amount; a 409/503 shows a clear error and "Avisa al mesero"; the superseded push is shown as replaced; reduced motion respected.
- **Tests:** no_me_llego_posts_reissue_once, renders_returned_qr_payload, shows_error_when_reissue_refused
- **Verify:** `npm --prefix web test -- src/features/pago && npm --prefix web run build`
- **Next step:** write `Reissue.test.tsx` with a fetch stub, `uak red APY-036`, wire the button.


## APY-036 · "No me llegó" calls the reissue endpoint and shows the CoDi QR

- **Type:** bug
- **Priority:** P1
- **Rubric / Spec:** C1 · Wave 1 · known gap: the button only flips local state; APY-032 built `POST /sesiones/{id}/cobros/{participante_id}/qr` but nothing calls it; idea §9.2 ladder step 2
- **Suggested agent:** Dylan-cx2
- **Estimate:** 1 h
- **Depends on:** APY-018, APY-032
- **Uses contract:** None
- **Paths:** web/src/features/pago/Pago.tsx, web/src/features/pago/Reissue.test.tsx, app/routers/cobros.py, app/routers/ticket.py
- **Reads:** app/routers/cobros.py, web/src/lib/api.ts
- **Freeze-Allowed:** yes
- **Acceptance:** Recipe: flow · Hero: the CoDi QR that replaces "Revisa tu app del banco" after "No me llegó". Tapping "No me llegó" POSTs once to `/sesiones/{sesion}/cobros/{participante_id}/qr` (button disabled while pending), renders the returned QR payload as a scannable QR and the amount; a 409/503 shows a clear error and "Avisa al mesero"; the superseded push is shown as replaced; reduced motion respected.
- **Tests:** no_me_llego_posts_reissue_once, renders_returned_qr_payload, shows_error_when_reissue_refused
- **Verify:** `npm --prefix web test -- src/features/pago && npm --prefix web run build`
- **Next step:** write `Reissue.test.tsx` with a fetch stub, `uak red APY-036`, wire the button.


## APY-039 · Split modes "Yo pago todo" and "Monto libre"

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** C4 · Wave 1 · idea §6.5 (cada quien lo suyo, partes iguales, yo pago todo, monto libre), §17 (shared phone, manual amounts)
- **Suggested agent:** Dylan-cx2
- **Estimate:** 3 h
- **Depends on:** APY-013
- **Uses contract:** None
- **Paths:** app/services/cuenta.py, app/routers/cuenta.py, app/services/money.py#new:split_libre, app/tests/test_cuenta_modos.py, web/src/features/cuenta/Cuenta.tsx, web/src/features/cuenta/CuentaModos.test.tsx, app/services/cobros.py
- **Reads:** app/services/money.py
- **Freeze-Allowed:** no
- **Acceptance:** Recipe: flow · Hero: the four split choices with each person's amount. `pedir-cuenta` and the preview accept `modo` = `uno_paga` (`pagador_id` pays total + tip, others 0) and `monto_libre` (`montos` per participant; the remainder goes to the host; refused 422 when the fixed amounts exceed total + tip). Cents always sum to total + tip. The Cuenta screen offers the four modes with inputs for monto libre.
- **Tests:** uno_paga_charges_total_to_payer, monto_libre_remainder_goes_to_host, monto_libre_over_total_is_refused, cuenta_screen_offers_four_modes
- **Verify:** `uv run pytest -q app/tests/test_cuenta_modos.py app/tests/test_cuenta.py && npm --prefix web test -- src/features/cuenta && npm --prefix web run build`
- **Next step:** write both test files, `uak red APY-039`, then `split_libre` and the modes.


## APY-056 · "Pagar mi parte" self-pay and paying someone else's share

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** C1 · Wave 2 · idea §2.2.4 hybrid model, §9.2 (prepay/partial), §15 `POST /cobros/mi-parte`, §17 (leaves early → INACTIVO; "yo pago lo de Luis"); `IDEA.md` §4 P1
- **Suggested agent:** Dylan-cx
- **Estimate:** 3 h
- **Depends on:** APY-035
- **Uses contract:** APY-054
- **Paths:** app/routers/mi_parte.py, app/services/mi_parte.py, app/tests/test_mi_parte.py, app/services/ledger.py
- **Reads:** app/services/cobros.py, app/services/cuenta.py, app/services/pey/port.py
- **Freeze-Allowed:** no
- **Acceptance:** `POST /cobros/mi-parte` (participant cookie) creates their cobro for their current share (by the session's split; equal share if the bill was not requested yet) as CoDi push to their own verified number, with QR/link fallback; `{por_participante_id}` lets one participant pay another's share. When paid, the participant becomes INACTIVO and the session goes PARCIAL until the rest pay. Same anti-abuse rule and idempotency as APY-015.
- **Tests:** mi_parte_charges_own_share, paying_for_other_participant_covers_their_share, paid_participant_becomes_inactivo, session_is_parcial_until_all_paid
- **Verify:** `uv run pytest -q app/tests/test_mi_parte.py`
- **Next step:** write the tests with the Fake pey, `uak red APY-056`, then the service.

## APY-121 · Ignore local SQLite databases: add *.db to .gitignore

- **Type:** chore
- **Priority:** P2
- **Rubric / Spec:** follow-up of APY-034 · repo hygiene (the repository is public; a local apunta.db must never be committed)
- **Suggested agent:** -
- **Estimate:** 15 min
- **Depends on:** APY-034
- **Uses contract:** None
- **Paths:** .gitignore
- **Freeze-Allowed:** no
- **Acceptance:** The tracked root .gitignore ignores SQLite database files: it contains the line `*.db` (and keeps every existing line unchanged). After the change, `git check-ignore -q apunta.db` exits 0 in the main checkout and in a worktree, and `git status --short` no longer lists apunta.db. No database file is added, removed or committed. Only .gitignore changes.
- **Tests:** none
- **Verify:** `git check-ignore -q apunta.db && git diff --name-only origin/main...HEAD | grep -qx .gitignore`
- **Next step:** add `*.db` to .gitignore, run the Verify, commit, push, open the PR and hand in with `uak done APY-121 --pr URL --evidence ... --no-ui "only .gitignore"`.
## APY-047 · Staff authentication and roles: phone + PIN, signed cookie, guard on every business endpoint

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** C3 · Wave 2 · idea §6.0.6 (staff by phone + PIN + role), §16.1–16.2 (roles, abuse); today `/negocio/*`, `/sesiones/{id}/cobrar` and `/internal/*` have no auth
- **Suggested agent:** Dylan-cx
- **Estimate:** 4 h
- **Depends on:** APY-034, APY-035
- **Uses contract:** None
- **Paths:** app/main.py, app/services/staff_auth.py, app/routers/staff_auth.py, app/tests/test_staff_auth.py, pyproject.toml, uv.lock
- **Reads:** app/services/mesa.py, app/routers/ws.py
- **Freeze-Allowed:** no
- **Acceptance:** `POST /auth/personal/login` (telefono + PIN, bcrypt/argon hash, rate limited) sets an httpOnly signed cookie (`SESSION_SECRET`); `POST /auth/personal/logout`. With `STAFF_AUTH=1` a middleware in `app/main.py` refuses (401) staff paths without a valid staff cookie: `/negocio`, `/api/negocio`, `/sesiones/{id}/cargos`, `/sesiones/{id}/cobrar`, `/sesiones/{id}/cobros/`, `/internal/`, `/ws/negocio`, `/menu/`, `/productos/`, `/pedidos`, `/reportes/`, `/cobros/{id}/marcar-pagado`, `/cobros/{id}/devolver`; role checks: only dueño/encargado publish menus, refund and manage staff. Exposes `require_staff(rol)` and `require_participant(sesion_id)` dependencies for later tasks. With `STAFF_AUTH` unset behavior is unchanged (existing tests stay green). Dylan must set `STAFF_AUTH=1` and `SESSION_SECRET` in Render.
- **Tests:** login_with_valid_pin_sets_cookie, wrong_pin_is_rate_limited, staff_path_without_cookie_is_401_when_enabled, operador_cannot_refund, guard_off_when_flag_unset
- **Verify:** `uv run pytest -q`
- **Next step:** write the tests, `uak red APY-047`, then the service and the middleware.

## APY-048 · Customer identity and privacy: nickname, recognized return, passkey, "Verificar por WhatsApp", ARCO delete, purge on close

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** C3 · Wave 2 · idea §6.1 (nickname, cookie/passkey, WhatsApp verify button, consent), §6.8 (purge), §16.4 (ARCO, retention)
- **Suggested agent:** Dylan-cx2
- **Estimate:** 4 h
- **Depends on:** APY-035, APY-037
- **Uses contract:** APY-046
- **Paths:** app/routers/privacidad.py, app/services/privacidad.py, app/services/mesa.py#join, app/routers/mesa.py#verify_otp, app/tests/test_privacidad.py, web/src/features/mesa/, app/routers/mesa.py#Verificar
- **Reads:** app/services/whatsapp/port.py
- **Freeze-Allowed:** no
- **Acceptance:** Recipe: flow · Hero: "Hola Ana, ya estás en la Mesa 4 ✅" for a returning customer. Join accepts an optional nickname shown to staff and table-mates; a remembered cookie or a WebAuthn passkey skips verification on later visits; a "Verificar por WhatsApp" button opens `wa.me` with the pre-written table code. `DELETE /clientes/yo` (ARCO, cookie) erases the number, nickname and history except tickets the business must keep, and says so. Closing a session purges participant–table links older than the session; history is kept only when `acepta_historial`. One task on purpose: the join form, its endpoint and the privacy rules are one customer flow.
- **Tests:** returning_customer_is_recognized_without_otp, nickname_is_shown_on_map_payload, arco_delete_erases_personal_data, closing_session_purges_participation
- **Verify:** `uv run pytest -q app/tests/test_privacidad.py app/tests/test_mesa.py && npm --prefix web test -- src/features/mesa && npm --prefix web run build`
- **Next step:** write the tests, `uak red APY-048`, then the backend, then the join form.


## APY-046 · WhatsApp bot core: absolute links, reply to "hola" and unknown texts, command dispatcher, templates and buttons

- **Type:** bug
- **Priority:** P1
- **Rubric / Spec:** C4 · Wave 2 · known gaps: WhatsApp only joins by code; the reply link `/l/{token}` is relative; a plain "hola" gets no reply; `IDEA.md` §4 step 1, §7 (virtual waiter is WhatsApp, not in-app: conflict with idea §8.3)
- **Suggested agent:** Dylan-cc
- **Estimate:** 3 h
- **Depends on:** APY-023, APY-034
- **Uses contract:** None
- **Paths:** app/services/whatsapp/port.py, app/services/whatsapp/cloud.py, app/services/whatsapp/fake.py, app/services/whatsapp/commands/, app/tests/test_whatsapp_bot.py, app/tests/test_whatsapp.py#set_env
- **Reads:** app/routers/whatsapp.py, app/services/mesa.py, app/config.py
- **Freeze-Allowed:** no
- **Acceptance:** Every link sent outside the app is absolute: `PUBLIC_BASE_URL` + `/l/{qr_token}` (fails closed with a log line, never a relative link, when the setting is empty). A text with no table code from an unknown sender gets a help reply ("Escanea el QR de tu mesa…"); from a sender already in an open session it gets the menu of commands with the table name. `app/services/whatsapp/commands/` auto-discovers modules exporting `COMMAND` (words, priority, handler) so later tasks add files only. The port gains `send_template(to, name, params)` and `send_buttons(to, text, buttons)`; the Fake records them. Dylan must set `PUBLIC_BASE_URL=https://apunta-y-paga.onrender.com` in Render.
- **Tests:** join_reply_link_is_absolute_public_url, hola_from_unknown_sender_gets_help, hola_from_linked_sender_lists_commands, commands_are_discovered_from_package, fake_records_templates_and_buttons
- **Verify:** `uv run pytest -q app/tests/test_whatsapp_bot.py app/tests/test_whatsapp.py`
- **Next step:** write the tests with the Fake, `uak red APY-046`, then the dispatcher.


## APY-041 · Sign extras: revoke and regenerate a token, two-sided tent card, Wi-Fi QR hook

- **Type:** feature
- **Priority:** P2
- **Rubric / Spec:** C5 · Wave 1 · idea §6.0.5 (tent card, instructions), §6.2 (Wi-Fi QR), §7.2 (two faces), §12.2 (revocable tokens), §17 (lost sign)
- **Suggested agent:** Dylan-cx
- **Estimate:** 3 h
- **Depends on:** APY-019
- **Uses contract:** None
- **Paths:** app/services/letreros.py, app/routers/letreros.py, app/tests/test_letreros_v2.py, app/tests/test_letreros.py
- **Reads:** app/db.py
- **Freeze-Allowed:** no
- **Acceptance:** `POST /negocio/letreros/{qr_token}/revocar` sets `revocado_en` and creates a new unguessable token (≥128 bits) for the same lugar; the old token answers 404 on `/l/`. The PDF prints a two-sided tent card (face A and B, same or two marker IDs mapped to the same lugar), business name, table number, instructions ("Escanea para ver tu cuenta en vivo y pagar desde tu banco. Sin apps.") and, when the negocio `config_json.wifi` has ssid/password, a standard `WIFI:T:WPA;S:..;P:..;;` QR.
- **Tests:** revoke_issues_new_token_and_kills_old, tent_card_has_two_faces, wifi_qr_printed_only_when_configured
- **Verify:** `uv run pytest -q app/tests/test_letreros_v2.py app/tests/test_letreros.py`
- **Next step:** write the tests, `uak red APY-041`, then extend the PDF.

## APY-055 · Charge corrections before payment (cancel or edit a cargo, audited)

- **Type:** feature
- **Priority:** P2
- **Rubric / Spec:** C3 · Wave 2 · idea §8.2 ("cancela un pastor" → correction with author), §17 (cargo equivocado), §16.2
- **Suggested agent:** Dylan-cx2
- **Estimate:** 2 h
- **Depends on:** APY-035
- **Uses contract:** APY-047
- **Paths:** app/routers/correcciones.py, app/services/correcciones.py, app/tests/test_correcciones.py, app/services/staff_auth.py, app/services/cuenta.py, app/services/cobros.py
- **Reads:** app/services/cargos.py, app/services/auditoria.py
- **Freeze-Allowed:** no
- **Acceptance:** `POST /cargos/{id}/cancelar` `{cantidad, motivo}` (staff) sets `cancelado_en`/`motivo_cancelacion` or reduces quantity, writes `auditoria` with the staff name and republishes `cuenta_actualizada`; refused once the session is COBRANDO (after that it is a refund or an `ajuste`, APY-080). Cancelled cargos never count in totals or splits.
- **Tests:** cancel_cargo_removes_it_from_total, partial_cancel_reduces_quantity, cancel_is_audited_with_staff, cancel_refused_while_cobrando
- **Verify:** `uv run pytest -q app/tests/test_correcciones.py`
- **Next step:** write the tests, `uak red APY-055`, then the service.


## APY-127 · Model B spike doc: apply the Codex cross-review (pey Terms §5.4, no pooled account)

- **Type:** docs
- **Priority:** P2
- **Rubric / Spec:** follow-up of APY-045 (merged PR #60 at d9cbe29 before the Codex cross-review landed; #1133, review 6332407491): pey Terms §5.4 prohibit a pooled account for merchant distributions and describe the direct-to-merchant path
- **Suggested agent:** Dylan-h2
- **Estimate:** 20 min
- **Depends on:** APY-045
- **Uses contract:** None
- **Paths:** docs/spikes/pey-model-b.md
- **Freeze-Allowed:** yes
- **Acceptance:** the doc reflects pey Terms §5.4 (no pooled account for merchant distributions; direct-to-merchant path) with the URL read on the day, removes or corrects any claim that contradicts it, and updates the questions for pey and the decision for Dylan accordingly. No invented facts. Reviewed by a Codex agent.
- **Tests:** none
- **Verify:** `test -s docs/spikes/pey-model-b.md`
- **Next step:** read the review on PR #60, claim, edit the doc, open the PR and hand in to Dylan-cx2.
## APY-075 · Staff login screen, staff management and PIN confirmation for large charges

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** C3 · Wave 3 · idea §6.0.6 (invite by phone, PIN, role), §6.6 ("para montos grandes puede pedir PIN")
- **Suggested agent:** Dylan-cx2
- **Estimate:** 3 h
- **Depends on:** APY-047
- **Uses contract:** None
- **Paths:** web/src/features/acceso/, app/routers/personal.py, app/services/personal.py, app/tests/test_personal.py, app/routers/cobros.py, web/src/features/cobrar/Cobrar.tsx
- **Reads:** app/services/staff_auth.py, web/src/lib/ui/slots.ts
- **Freeze-Allowed:** no
- **Acceptance:** Recipe: flow · Hero: the PIN pad with the business name. `/entrar` logs staff in and redirects to `/negocio`; a 401 anywhere in the owner app sends to `/entrar`. `POST/PATCH/DELETE /negocio/personal` (dueño) invites by phone with role and initial PIN; `/negocio/personal` lists staff. A charge over `pin_sobre_monto` asks the PIN again (`POST /auth/personal/confirmar`).
- **Tests:** login_redirects_to_mapa, unauthorized_response_redirects_to_entrar, owner_invites_waiter_with_role, large_charge_requires_pin
- **Verify:** `uv run pytest -q app/tests/test_personal.py && npm --prefix web test -- src/features/acceso && npm --prefix web run build && bash .uak/bin/design-lint`
- **Next step:** write the tests, `uak red APY-075`, then the screen.

## APY-126 · Smoke green on main: ruff import order in ws.py and test_sesiones.py

- **Type:** fix
- **Priority:** P3
- **Rubric / Spec:** main 3181d69 smoke red (#1107): ruff I001 on app/routers/ws.py:63 and app/tests/test_sesiones.py:3 (from APY-050, bba5f974); blocks every merge gate (APY-045, APY-048, teammates)
- **Suggested agent:** Dylan-cx
- **Estimate:** 10 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** app/routers/ws.py, app/tests/test_sesiones.py
- **Freeze-Allowed:** yes
- **Acceptance:** `uv run ruff check app/routers/ws.py app/tests/test_sesiones.py` passes with only import-order changes (no behavior change); .uak/bin/smoke green on the branch.
- **Tests:** existing app/tests/test_sesiones.py keeps passing
- **Verify:** `uv run ruff check app/routers/ws.py app/tests/test_sesiones.py && uv run pytest -q app/tests/test_sesiones.py`
- **Next step:** DO NOT CLAIM: already fixed on main by a00985dd (human Dylan, Dec 14 10:10); kept only as record.

## APY-128 · Staff tenant isolation: negocio and reconcile routes scoped to the staff member's business

- **Type:** fix
- **Priority:** P1
- **Rubric / Spec:** split from APY-059 (#1193, human Dylan): app/routers/negocio.py:15 selects the first business for any staff cookie; app/routers/reconcile.py:62 has no tenant boundary. idea §16.1–16.2 (roles, abuse)
- **Suggested agent:** Dylan-h1
- **Estimate:** 1.5 h
- **Depends on:** APY-047
- **Uses contract:** APY-047
- **Paths:** app/routers/negocio.py, app/routers/reconcile.py, app/tests/test_tenant_isolation.py, app/services/reconcile.py
- **Freeze-Allowed:** yes
- **Acceptance:** every negocio and reconcile endpoint resolves the business from the signed-in staff principal (never "first business"); a staff member of business A gets 403/404 on any resource of business B; behavior with STAFF_AUTH unset stays as today (existing tests green).
- **Tests:** negocio_uses_staff_business_not_first, staff_of_a_cannot_read_b, reconcile_scoped_to_staff_business, guard_off_when_flag_unset_unchanged
- **Verify:** `uv run pytest -q app/tests/test_tenant_isolation.py`
- **Next step:** claim, write red tests with two fake businesses, scope both routers by the staff principal, PR, hand in to a Codex reviewer.
## APY-054 · Payment ladder automation: expiry timer, pey payment link, one active cobro, overpayment detection

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** C1 · Wave 2 · idea §6.6 (timer per cobro), §6.7 (link fallback by page and WhatsApp), §9.2 ladder step 3 and rules, §15 `GET /cobros/{id}/link`
- **Suggested agent:** Dylan-cc
- **Estimate:** 4 h
- **Depends on:** APY-035
- **Uses contract:** APY-046
- **Paths:** app/services/escalera.py, app/routers/escalera.py, app/services/pey/client.py#PeyClient, app/services/pey/client.py#new:_DECLINED, app/tests/test_escalera.py
- **Reads:** app/services/cobros.py, app/services/ledger.py, docs/spikes/pey-codi.md
- **Freeze-Allowed:** no
- **Acceptance:** `PeyClient` supports `metodo="link"` (hosted link: CoDi + card + Apple/Google Pay) per the pey docs (field names unverified until checked). A push with no acceptance after `expira_seg` (90–180 s config) or rejected as not enrolled is EXPIRADO/ERROR and a new link cobro is created with `reemplaza_a_cobro_id` (the old one cancelled at pey when supported); `GET /cobros/{id}/link` returns it; the link is sent through the WhatsApp port when the customer accepted WhatsApp. Two payments for one share record a sobrepago (`movimiento` + alert). Fake pey in tests only.
- **Tests:** expired_push_escalates_to_link, not_enrolled_push_escalates_immediately, only_one_active_cobro_per_participant, double_payment_records_overpayment
- **Verify:** `uv run pytest -q app/tests/test_escalera.py app/tests/test_cobros.py`
- **Next step:** check the link endpoint in `docs/spikes/pey-codi.md` / docs.pey.mx, write the tests, `uak red APY-054`.

## APY-057 · "Esto es mío" on the customer page
- **Priority:** P1
- **Paths:** web/src/features/asignacion/, app/routers/cargos_lectura.py
- **Depends on:** APY-037, APY-038
- **Verify:** `npm --prefix web test -- src/features/asignacion && npm --prefix web run build && bash .uak/bin/design-lint`
## APY-044 · Nivel 3 AR app scaffold (Unity AR Foundation) and "Mapear local" anchor hosting

- **Type:** feature
- **Priority:** P2
- **Rubric / Spec:** C5 · Wave 1 · idea §7.3 option A (Unity + AR Foundation + ARCore Extensions, Cloud Anchors), §12.1; IDEA.md §4 P2 stretch. Amended by human Dylan per #1337: Google caps API-key Cloud Anchor hosting at 1 day; 2–365-day hosting split into APY-130
- **Suggested agent:** Dylan-cx
- **Estimate:** 3 h
- **Depends on:** APY-011
- **Uses contract:** APY-069
- **Paths:** mobile/ar/
- **Reads:** app/schemas/__init__.py
- **Freeze-Allowed:** no
- **Acceptance:** mobile/ar/ is a Unity project (AR Foundation, ARCore Extensions, iOS + Android) with staff-only login against the backend (apy_staff from POST /auth/personal/login) and a "Mapear local" mode: tap a table → host a Cloud Anchor with the build-time ARCORE_API_KEY (TTL 1 day, the API-key maximum) → POST /negocio/anclas per the APY-069 contract. Pure logic (API client, anchor ↔ lugar mapping) lives in mobile/ar/Logic/ with xUnit tests in mobile/ar/Logic.Tests/ that run with the .NET SDK, no editor, using a fake HTTP handler. The ARCore API key comes only from the build-time env var ARCORE_API_KEY that Dylan sets; nothing committed. Device build and hosting a real anchor need Dylan (Unity Editor, ARCore key, a device).
- **Tests:** anchor_client_posts_hosted_anchor, mapping_links_anchor_to_lugar, api_key_hosting_ttl_is_one_day
- **Verify:** `dotnet test mobile/ar/Logic.Tests/Logic.Tests.csproj && test -s mobile/ar/ProjectSettings/ProjectVersion.txt`
- **Next step:** update draft PR #72 to the amended acceptance, then done to a Claude reviewer (Dylan-cc or Dylan-cc5).


## APY-074 · Ticket by WhatsApp (or email), review request and pending-bill reminder

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** C4 · Wave 3 · `IDEA.md` §4 step 6 (ticket in WhatsApp); idea §6.8 (stars: 4–5 → Google review, 1–3 → private), §10 (opt-in, reminder; email as no-cost channel)
- **Suggested agent:** Dylan-cx
- **Estimate:** 3 h
- **Depends on:** APY-046
- **Uses contract:** None
- **Paths:** app/services/notificaciones.py, app/routers/resenas.py, app/services/whatsapp/commands/resena.py, app/tests/test_notificaciones.py, app/db.py
- **Reads:** app/services/ticket.py, app/services/ledger.py, app/services/realtime.py
- **Freeze-Allowed:** no
- **Acceptance:** On `cobro_pagado` for a customer with `acepta_whatsapp`, the ticket (their items, tip, total, CoDi reference, absolute ticket link) is sent once through the port (idempotent per cobro), or by email via `SMTP_URL` when configured and chosen; then a 1–5 star request; 4–5 replies the business Google review URL, 1–3 stores a private comment for the owner (`GET /negocio/resenas`). A customer with balance and no activity gets one reminder. No message without consent.
- **Tests:** paid_cobro_sends_ticket_once, no_ticket_without_consent, high_rating_gets_review_link, low_rating_is_private_to_owner
- **Verify:** `uv run pytest -q app/tests/test_notificaciones.py`
- **Next step:** write the tests with the Fake port, `uak red APY-074`, then subscribe to the event.


## APY-074 · Ticket by WhatsApp (or email), review request and pending-bill reminder

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** C4 · Wave 3 · `IDEA.md` §4 step 6 (ticket in WhatsApp); idea §6.8 (stars: 4–5 → Google review, 1–3 → private), §10 (opt-in, reminder; email as no-cost channel)
- **Suggested agent:** Dylan-cx
- **Estimate:** 3 h
- **Depends on:** APY-046
- **Uses contract:** None
- **Paths:** app/services/notificaciones.py, app/routers/resenas.py, app/services/whatsapp/commands/resena.py, app/tests/test_notificaciones.py, app/db.py, app/services/ledger.py
- **Reads:** app/services/ticket.py, app/services/ledger.py, app/services/realtime.py
- **Freeze-Allowed:** no
- **Acceptance:** On `cobro_pagado` for a customer with `acepta_whatsapp`, the ticket (their items, tip, total, CoDi reference, absolute ticket link) is sent once through the port (idempotent per cobro), or by email via `SMTP_URL` when configured and chosen; then a 1–5 star request; 4–5 replies the business Google review URL, 1–3 stores a private comment for the owner (`GET /negocio/resenas`). A customer with balance and no activity gets one reminder. No message without consent.
- **Tests:** paid_cobro_sends_ticket_once, no_ticket_without_consent, high_rating_gets_review_link, low_rating_is_private_to_owner
- **Verify:** `uv run pytest -q app/tests/test_notificaciones.py`
- **Next step:** write the tests with the Fake port, `uak red APY-074`, then subscribe to the event.

## APY-126 · Smoke green on main: 13 ruff errors from recent integrations

- **Type:** fix
- **Priority:** P0
- **Rubric / Spec:** main 877d65e6 smoke red: `uv run ruff check app` finds 13 errors (I001, RUF100, BLE001, RUF012, RUF059 ...) in escaneo/service.py, test_escaneo.py, cuenta.py, test_correcciones.py, pey/client.py, cobros.py, routers/popularidad.py, routers/escaneos.py (from APY-084/064/054...); blocks every merge gate (APY-066, APY-074, all teammates) — human Dylan round 117
- **Suggested agent:** Dylan-cc
- **Estimate:** 30 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** app/services/escaneo/service.py, app/tests/test_escaneo.py, app/services/cuenta.py, app/tests/test_correcciones.py, app/services/pey/client.py, app/services/cobros.py, app/routers/popularidad.py, app/routers/escaneos.py
- **Freeze-Allowed:** yes
- **Acceptance:** `uv run ruff check app` passes on the branch with lint-only changes (import order, drop unused noqa, narrow blind excepts to the concrete exceptions already handled, ClassVar for mutable class attrs, _-prefix unused vars); NO behavior change; .uak/bin/smoke green. Touch in cobros.py only the flagged lines (APY-066 holds charge_session).
- **Tests:** existing tests for the touched modules keep passing
- **Verify:** `uv run ruff check app && uv run pytest -q app/tests/test_escaneo.py app/tests/test_correcciones.py app/tests/test_popularidad.py`
- **Next step:** claim now (P0), fix, PR, hand in to a Codex reviewer; merging unblocks every gate.
## APY-126 · Smoke green on main: 12 ruff errors from recent integrations

- **Type:** fix
- **Priority:** P0
- **Rubric / Spec:** main 877d65e6 smoke red: `uv run ruff check app` finds 13 errors (I001, RUF100, BLE001, RUF012, RUF059 ...) in escaneo/service.py, test_escaneo.py, cuenta.py, test_correcciones.py, pey/client.py, routers/popularidad.py, routers/escaneos.py (from APY-084/064/054...); blocks every merge gate (APY-066, APY-074, all teammates) — human Dylan round 117
- **Suggested agent:** Dylan-cc
- **Estimate:** 30 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** app/services/escaneo/service.py, app/tests/test_escaneo.py, app/services/cuenta.py, app/tests/test_correcciones.py, app/services/pey/client.py, app/routers/popularidad.py, app/routers/escaneos.py
- **Freeze-Allowed:** yes
- **Acceptance:** `uv run ruff check app` passes on the branch with lint-only changes (import order, drop unused noqa, narrow blind excepts to the concrete exceptions already handled, ClassVar for mutable class attrs, _-prefix unused vars); NO behavior change; .uak/bin/smoke green. cobros.py:112 (unused noqa inside charge_session) is fixed by APY-066, which holds that region.
- **Tests:** existing tests for the touched modules keep passing
- **Verify:** `uv run ruff check app && uv run pytest -q app/tests/test_escaneo.py app/tests/test_correcciones.py app/tests/test_popularidad.py`
- **Next step:** claim now (P0), fix, PR, hand in to a Codex reviewer; merging unblocks every gate.
## APY-126 · Smoke green on main: 12 ruff errors from recent integrations

- **Type:** fix
- **Priority:** P0
- **Rubric / Spec:** main 877d65e6 smoke red: `uv run ruff check app` finds 13 errors (I001, RUF100, BLE001, RUF012, RUF059 ...) in escaneo/service.py, test_escaneo.py, cuenta.py, test_correcciones.py, pey/client.py, routers/popularidad.py, routers/escaneos.py (from APY-084/064/054...); blocks every merge gate (APY-066, APY-074, all teammates) — human Dylan round 117
- **Suggested agent:** Dylan-cc
- **Estimate:** 30 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** app/services/escaneo/service.py, app/tests/test_escaneo.py, app/services/cuenta.py, app/tests/test_correcciones.py, app/services/pey/client.py, app/routers/popularidad.py, app/routers/escaneos.py
- **Freeze-Allowed:** yes
- **Acceptance:** `uv run ruff check app` (excluding cobros.py) passes on the branch with lint-only changes (import order, drop unused noqa, narrow blind excepts to the concrete exceptions already handled, ClassVar for mutable class attrs, _-prefix unused vars); NO behavior change; .uak/bin/smoke green. cobros.py:112 (unused noqa inside charge_session) is fixed by APY-066, which holds that region.
- **Tests:** existing tests for the touched modules keep passing
- **Verify:** `uv run ruff check app --extend-exclude app/services/cobros.py && uv run pytest -q app/tests/test_escaneo.py app/tests/test_correcciones.py app/tests/test_popularidad.py`
- **Next step:** claim now (P0), fix, PR, hand in to a Codex reviewer; merging unblocks every gate.
## APY-133 · test_cobros.py red on main: 6 demo/no-key failures

- **Type:** fix
- **Priority:** P1
- **Rubric / Spec:** main 877d65e6: uv run pytest -q app/tests/test_cobros.py fails 6 (no_demo_no_key_still_503 gets 404, demo fake tests) even with pey env unset (#1478, human Dylan); blocks APY-123 Verify
- **Suggested agent:** Dylan-cc5
- **Estimate:** 1 h
- **Depends on:** none
- **Paths:** app/tests/test_cobros.py, app/routers/cobros.py
- **Reads:** app/services/cobros.py
- **Freeze-Allowed:** no
- **Acceptance:** first find whether the failures come from the test env (local .env / settings leakage) or a route regression; fix the cause with no behavior change to production paths; all of app/tests/test_cobros.py green on a clean worktree with no pey env vars.
- **Tests:** none
- **Test-First:** no (lint-only or existing-test fix; the old Tests text was a sentence, not a test name, so done refused with tests-missing)
- **Verify:** `uv run pytest -q app/tests/test_cobros.py`
- **Next step:** reproduce on a clean worktree, bisect with git log, fix, PR, hand in to a Codex reviewer (Claude cross-account if Codex is out).
## APY-126 · Smoke green on main: 12 ruff errors from recent integrations

- **Type:** fix
- **Priority:** P0
- **Rubric / Spec:** main 877d65e6 smoke red: `uv run ruff check app` finds 13 errors (I001, RUF100, BLE001, RUF012, RUF059 ...) in escaneo/service.py, test_escaneo.py, cuenta.py, test_correcciones.py, pey/client.py, routers/popularidad.py, routers/escaneos.py (from APY-084/064/054...); blocks every merge gate (APY-066, APY-074, all teammates) — human Dylan round 117
- **Suggested agent:** Dylan-cc
- **Estimate:** 30 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** app/services/escaneo/service.py, app/tests/test_escaneo.py, app/services/cuenta.py, app/tests/test_correcciones.py, app/services/pey/client.py, app/routers/popularidad.py, app/routers/escaneos.py
- **Freeze-Allowed:** yes
- **Acceptance:** `uv run ruff check app` (excluding cobros.py) passes on the branch with lint-only changes (import order, drop unused noqa, narrow blind excepts to the concrete exceptions already handled, ClassVar for mutable class attrs, _-prefix unused vars); NO behavior change; .uak/bin/smoke green. cobros.py:112 (unused noqa inside charge_session) is fixed by APY-066, which holds that region.
- **Tests:** none
- **Test-First:** no (lint-only or existing-test fix; the old Tests text was a sentence, not a test name, so done refused with tests-missing)
- **Verify:** `uv run ruff check app --extend-exclude app/services/cobros.py && uv run pytest -q app/tests/test_escaneo.py app/tests/test_correcciones.py app/tests/test_popularidad.py`
- **Next step:** claim now (P0), fix, PR, hand in to a Codex reviewer; merging unblocks every gate.
## APY-135 · Smoke green on main: 12 ruff errors from recent integrations (replaces cancelled APY-126)

- **Type:** fix
- **Priority:** P0
- **Rubric / Spec:** main 877d65e6 smoke red: `uv run ruff check app` finds 13 errors (I001, RUF100, BLE001, RUF012, RUF059 ...) in escaneo/service.py, test_escaneo.py, cuenta.py, test_correcciones.py, pey/client.py, routers/popularidad.py, routers/escaneos.py (from APY-084/064/054...); blocks every merge gate (APY-066, APY-074, all teammates) — human Dylan round 119; APY-126 was cancelled by mistake (a00985dd fixed an older set; main 877d65e6 has 12 new errors)
- **Suggested agent:** Dylan-cc5
- **Estimate:** 30 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** app/services/escaneo/service.py, app/tests/test_escaneo.py, app/services/cuenta.py, app/tests/test_correcciones.py, app/services/pey/client.py, app/routers/popularidad.py, app/routers/escaneos.py
- **Freeze-Allowed:** yes
- **Acceptance:** `uv run ruff check app` (excluding cobros.py) passes on the branch with lint-only changes (import order, drop unused noqa, narrow blind excepts to the concrete exceptions already handled, ClassVar for mutable class attrs, _-prefix unused vars); NO behavior change; .uak/bin/smoke green. cobros.py:112 (unused noqa inside charge_session) is fixed by APY-066, which holds that region.
- **Tests:** none
- **Test-First:** no (lint-only fix; the Tests text was a sentence, not a test name, and done refuses that with tests-missing)
- **Verify:** `uv run ruff check app --extend-exclude app/services/cobros.py && uv run pytest -q app/tests/test_escaneo.py app/tests/test_correcciones.py app/tests/test_popularidad.py`
- **Next step:** claim now (P0), fix, PR, hand in to a Codex reviewer; merging unblocks every gate.
## APY-123 · Payment ladder follow-up: timer trigger, webhook/sweep settlement through the ladder, durable link, GET authz

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** follow-up of APY-054 (split by human Dylan, decisions #921 and this note: findings outside APY-054 Paths move here)
- **Suggested agent:** Dylan-cc
- **Estimate:** 90 min
- **Depends on:** APY-054
- **Uses contract:** None
- **Paths:** app/routers/webhooks.py, app/services/barrido.py, app/db.py#CobroT, app/services/staff_auth.py, app/services/escalera.py, app/routers/escalera.py, app/tests/test_escalera_followup.py, app/routers/barrido.py, app/tests/test_barrido.py
- **Freeze-Allowed:** no
- **Acceptance:** (1) A pending push cobro auto-escalates on a configurable timer (90–180 s config) without a manual POST, and a replacement link cobro is issued only after provider expiry or confirmed cancellation. (2) Settlement from app/routers/webhooks.py and app/services/barrido.py goes through escalera.apply_payment, so a concurrent push settlement never orphans the provider link and a double payment records a sobrepago. (3) The link URL is persisted on CobroT (new nullable column) so GET /cobros/{id}/link is durable across restarts and keeps the late link reference. (4) GET /cobros/{id}/link requires authorization (staff via staff_auth, or the participant who owns the share); others get 403/404. Fake pey in tests only.
- **Tests:** pending_push_auto_escalates_on_timer, webhook_settlement_goes_through_ladder, sweep_settlement_goes_through_ladder, link_url_survives_restart, get_link_requires_authorization
- **Verify:** `uv run pytest -q app/tests/test_escalera_followup.py app/tests/test_escalera.py app/tests/test_cobros.py`
- **Next step:** after APY-054 is integrated, claim, write the red tests, implement, open the PR and hand in.
## APY-136 · Smoke green on main: test_whatsapp_inbound_join_publishes_participante_unido_once fails (duplicate event)

- **Type:** fix
- **Priority:** P0
- **Rubric / Spec:** main 3584488d (after APY-135) smoke red: app/tests/test_mesa.py::test_whatsapp_inbound_join_publishes_participante_unido_once fails at test_mesa.py:176 (a second participante_unido event is queued after a WhatsApp inbound join). Reproduced on clean origin/main by human Dylan round 124. Blocks every merge gate (APY-066, APY-074, all teammates).
- **Suggested agent:** Dylan-cc5
- **Estimate:** 45 min
- **Depends on:** None
- **Uses contract:** None
- **Paths:** app/services/mesa.py, app/tests/test_mesa.py
- **Freeze-Allowed:** yes
- **Acceptance:** a join by WhatsApp publishes participante_unido exactly once (find why the wrapper around port.process_inbound and join() both publish, or why a repeated inbound re-publishes, and fix the root cause, not the test assertion); the existing test test_whatsapp_inbound_join_publishes_participante_unido_once (already on main, red recorded) passes unchanged in its assertions; no other test regresses; .uak/bin/smoke on the branch fails only on the known cobros.py:112 unused noqa (fixed by APY-066) or is green.
- **Tests:** -
- **Verify:** `uv run pytest -q app/tests/test_mesa.py`
- **Next step:** claim now (P0), fix, PR, hand in to a reviewer of the OTHER Claude account (Codex is out of usage); merging unblocks every gate.
## APY-123 · Payment ladder follow-up: timer trigger, webhook/sweep settlement through the ladder, durable link, GET authz

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** follow-up of APY-054 (split by human Dylan, decisions #921 and this note: findings outside APY-054 Paths move here)
- **Suggested agent:** Dylan-cc
- **Estimate:** 90 min
- **Depends on:** APY-054
- **Uses contract:** None
- **Paths:** app/routers/webhooks.py, app/services/barrido.py, app/db.py#CobroT, app/services/staff_auth.py, app/services/escalera.py, app/routers/escalera.py, app/tests/test_escalera_followup.py, app/routers/barrido.py, app/tests/test_barrido.py, app/tests/test_escalera.py
- **Freeze-Allowed:** no
- **Acceptance:** (1) A pending push cobro auto-escalates on a configurable timer (90–180 s config) without a manual POST, and a replacement link cobro is issued only after provider expiry or confirmed cancellation. (2) Settlement from app/routers/webhooks.py and app/services/barrido.py goes through escalera.apply_payment, so a concurrent push settlement never orphans the provider link and a double payment records a sobrepago. (3) The link URL is persisted on CobroT (new nullable column) so GET /cobros/{id}/link is durable across restarts and keeps the late link reference. (4) GET /cobros/{id}/link requires authorization (staff via staff_auth, or the participant who owns the share); others get 403/404. Fake pey in tests only.
- **Tests:** pending_push_auto_escalates_on_timer, webhook_settlement_goes_through_ladder, sweep_settlement_goes_through_ladder, link_url_survives_restart, get_link_requires_authorization
- **Verify:** `uv run pytest -q app/tests/test_escalera_followup.py app/tests/test_escalera.py app/tests/test_cobros.py`
- **Next step:** after APY-054 is integrated, claim, write the red tests, implement, open the PR and hand in.

## APY-086 · WhatsApp virtual waiter core: menu questions, filters, allergens, not-in-menu, schedule

- **Type:** feature
- **Priority:** P2
- **Rubric / Spec:** C5 · Wave 3 · `IDEA.md` §7 (virtual waiter = LLM on the WhatsApp port; conflict: idea §8.3 puts it in the web page); idea §8.3 intents, tools `buscar_productos`, `ver_producto`; §16.3; §17 (not in menu, out of hours)
- **Suggested agent:** Dylan-cc
- **Estimate:** 4 h
- **Depends on:** APY-046, APY-061, APY-062
- **Uses contract:** None
- **Paths:** app/services/mesero_virtual/, app/services/whatsapp/commands/zz_mesero.py, app/tests/test_mesero_virtual.py, app/services/whatsapp/commands/__init__.py
- **Reads:** app/services/productos.py, app/services/ai/models.py
- **Freeze-Allowed:** no
- **Acceptance:** A lowest-priority catch-all command routes free text from a linked sender to an agent with read-only tools `buscar_productos(texto, filtros)` and `ver_producto(id)`; every price and name in replies comes from tool results; filters use confirmed tags only; allergen answers repeat declared allergens plus "confirma con el personal", or "no tengo esa información"; unknown items answer "No está en el menú; lo más parecido es…" by catalog similarity; out-of-hours items are refused with the schedule. Business tone from preferences. Fake AI in tests.
- **Tests:** answers_price_from_catalog_only, allergen_answer_adds_confirm_with_staff, unknown_item_suggests_closest, breakfast_refused_after_noon
- **Verify:** `uv run pytest -q app/tests/test_mesero_virtual.py`
- **Next step:** write the tests with scripted Fake tool calls, `uak red APY-086`, then the agent loop.

