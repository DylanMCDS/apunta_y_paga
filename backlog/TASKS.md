# Backlog published on claims (uak plan)

Append-only; added to .uak/TASKS.md from main. Why: adding tasks never waits for a PR.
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
- **Acceptance:** `app/services/whatsapp/port.py` defines a `WhatsAppPort` protocol (verify_webhook, verify_signature, handle_inbound, send_message, wa_me_link). `app/services/whatsapp/fake.py` is a Fake used by tests and by the demo when credentials are absent; it never calls Meta. `app/services/whatsapp/cloud.py` is the Cloud API adapter: it reads only `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET` from settings (already listed in read `.env.example` and read `app/config.py`) and sends via Graph API `/{phone_number_id}/messages`., The Cloud adapter is wired only when those env vars are set; with them empty the app uses the Fake and never pretends a real send succeeded., `GET /webhooks/whatsapp` implements Meta's verify handshake: when `hub.mode=subscribe` and `hub.verify_token` matches `WHATSAPP_VERIFY_TOKEN`, return `hub.challenge` as plain text; otherwise 403., `POST /webhooks/whatsapp` verifies `X-Hub-Signature-256` (HMAC-SHA256 of the raw body with `WHATSAPP_APP_SECRET`); an invalid or missing signature returns 401 and changes nothing. A valid inbound message that contains a table/session code links that WhatsApp sender's number as a verified participant of the matching open session (creates the session if needed) and can send a reply through the port (welcome + link to `/l/{qr_token}`)., No real token, app secret or phone number in any committed file. Dylan enters the Meta credentials himself once this task is done; the real adapter must then work with only those four env vars.
- **Tests:** get_webhook_verify_returns_challenge_when_token_matches, get_webhook_verify_rejects_wrong_token, post_inbound_with_valid_x_hub_signature_is_accepted, post_inbound_with_invalid_signature_returns_401_without_state_change, fake_adapter_records_and_sends_without_credentials, cloud_adapter_is_not_wired_when_env_vars_are_empty
- **Verify:** `uv run pytest -q app/tests/test_whatsapp.py`
- **Next step:** write `app/tests/test_whatsapp.py` with the 6 names, then the port and Fake, then the router; keep Cloud API calls behind the adapter.
## APY-024 · Crear tablas y seed demo al arrancar en producción (Render)

- **Type:** feature
- **Priority:** P0
- **Rubric / Spec:** C4 · production incident on Render: inbound WhatsApp POST crashes; `IDEA.md` demo seed (El Fogón, negocio id 1)
- **Suggested agent:** Dylan-cx
- **Estimate:** 2 h
- **Depends on:** APY-001, APY-002, APY-008, APY-023
- **Uses contract:** APY-008
- **Paths:** app/main.py, app/config.py, .env.example, app/tests/test_startup.py
- **Reads:** app/db.py, app/services/seed.py
- **Freeze-Allowed:** no
- **Acceptance:** Root cause on Render (`https://apunta-y-paga.onrender.com`, `DATABASE_URL=sqlite:///./apunta.db`, free Docker, auto-deploy on push to main): `POST /webhooks/whatsapp` arrives but crashes with `sqlite3.OperationalError: no such table: letrero`. FastAPI never calls `app.db.init_db` / `SQLModel.metadata.create_all` on startup; tests create tables themselves. The pey webhook is already registered at `/webhooks/pey/1`, so the demo negocio must exist as id 1., On application startup (FastAPI lifespan in `app/main.py` is the preferred hook; a start script / Dockerfile CMD is acceptable if equivalent), call existing `db.init_db` (idempotent `create_all`) so every table exists, including `letrero`. Import `app.services.seed` (or `SeededRow`) before `create_all` so `demo_seed_row` is registered in metadata., When the env flag `SEED_DEMO=1` is set *and* the database has no negocio rows, run existing `seed_database` idempotently (El Fogón catalog: 6 tables, letreros/QR tokens, menu). Do not open the demo session unless a separate existing flag already does. With the flag unset, create tables only and do not seed. Add `seed_demo` to settings and document `SEED_DEMO=` in `.env.example`. Never commit secrets or print env secret values., After the fix is on main and Render auto-deploys: `GET /api/health` returns 200; a correctly signed fake WhatsApp text POST to `/webhooks/whatsapp` (X-Hub-Signature-256 with `WHATSAPP_APP_SECRET` read into a shell variable, never printed; fake sender e.g. `5215500000000`) returns 200 and logs show no `no such table` traceback. An outbound Meta failure to the fake number is acceptable; just report it. If you cannot set Render env vars, tell Dylan/the supervisor to add the non-secret `SEED_DEMO=1` (do not touch secret vars). Confirm the seeded negocio is id 1 when the flag ran on an empty DB.
- **Tests:** startup_creates_tables_on_empty_database, startup_create_all_is_idempotent, startup_seeds_el_fogon_when_seed_demo_set_and_db_empty, startup_does_not_seed_when_flag_unset
- **Verify:** `uv run pytest -q app/tests/test_startup.py && uv run ruff check app/main.py app/config.py app/tests/test_startup.py`
- **Next step:** write `app/tests/test_startup.py` first (`uak red APY-024`): use a temp sqlite `DATABASE_URL`, clear `get_settings` cache, and enter `TestClient` as a context manager so lifespan runs (do not touch the default `./apunta.db`). Then add the lifespan/`init_db` + conditional seed, keep the change small, run Verify, open the PR, and `uak done`.

## APY-025 · Add three (three.js) to web deps for the APY-003 isometric map scene (follow-up of APY-001)

- **Type:** follow-up
- **Priority:** P1
- **Depends on:** APY-001
- **Follow-up of:** APY-001
- **Paths:** pyproject.toml, uv.lock, app/__init__.py, app/main.py, app/config.py, app/routers/__init__.py, app/services/__init__.py, app/tests/__init__.py, app/tests/test_health.py, web/package.json, web/package-lock.json, web/index.html, web/vite.config.ts, web/tsconfig.json, web/tsconfig.app.json, web/tsconfig.node.json, web/eslint.config.js, web/src/main.tsx, web/src/App.tsx, web/src/index.css, web/src/lib/api.ts, web/src/lib/api.test.ts, web/src/lib/realtime.ts, web/src/test/, .env.example, Dockerfile, .dockerignore, render.yaml, .github/workflows/, .uak/bin/smoke-project, .gitignore
- **Freeze-Allowed:** no
- **Acceptance:**
  - Add three (three.js) to web deps for the APY-003 isometric map scene
- **Verify:** `uv run pytest -q app/tests/test_health.py && npm --prefix web ci && npm --prefix web test && npm --prefix web run build && test -s render.yaml && test -s Dockerfile`

## APY-026 · SPA fallback in app/main.py so client routes (mapa, Cobrar, /negocio, /l/…) serve index.html on the production StaticFiles mount; keep 404 for unknown /api/* paths (follow-up of APY-001)

- **Type:** follow-up
- **Priority:** P1
- **Depends on:** APY-001
- **Follow-up of:** APY-001
- **Paths:** pyproject.toml, uv.lock, app/__init__.py, app/main.py, app/config.py, app/routers/__init__.py, app/services/__init__.py, app/tests/__init__.py, app/tests/test_health.py, web/package.json, web/package-lock.json, web/index.html, web/vite.config.ts, web/tsconfig.json, web/tsconfig.app.json, web/tsconfig.node.json, web/eslint.config.js, web/src/main.tsx, web/src/App.tsx, web/src/index.css, web/src/lib/api.ts, web/src/lib/api.test.ts, web/src/lib/realtime.ts, web/src/test/, .env.example, Dockerfile, .dockerignore, render.yaml, .github/workflows/, .uak/bin/smoke-project, .gitignore
- **Freeze-Allowed:** no
- **Acceptance:**
  - SPA fallback in app/main.py so client routes (mapa, Cobrar, /negocio, /l/…) serve index.html on the production StaticFiles mount; keep 404 for unknown /api/* paths
- **Verify:** `uv run pytest -q app/tests/test_health.py && npm --prefix web ci && npm --prefix web test && npm --prefix web run build && test -s render.yaml && test -s Dockerfile`

## APY-027 · Idempotent order confirm: re-confirming the same order must not double cargos (seeded Mesa 4 goes 18400 -> 36800) (follow-up of APY-012)

- **Type:** follow-up
- **Priority:** P1
- **Depends on:** APY-012
- **Follow-up of:** APY-012
- **Paths:** app/routers/cargos.py, app/services/cargos.py, app/tests/test_cargos.py, web/src/features/catalogo/
- **Freeze-Allowed:** no
- **Acceptance:**
  - Idempotent order confirm: re-confirming the same order must not double cargos (seeded Mesa 4 goes 18400 -> 36800)
- **Verify:** `uv run pytest -q app/tests/test_cargos.py && npm --prefix web test -- src/features/catalogo && npm --prefix web run build`

## APY-028 · Demo boot: when SEED_DEMO is set, lifespan seeds the Mesa 4 demo session (Ana, Luis, the 184.00 order) so a fresh deploy has an open bill (follow-up of APY-026)

- **Type:** follow-up
- **Priority:** P1
- **Depends on:** APY-026
- **Follow-up of:** APY-026
- **Paths:** pyproject.toml, uv.lock, app/__init__.py, app/main.py, app/config.py, app/routers/__init__.py, app/services/__init__.py, app/tests/__init__.py, app/tests/test_health.py, web/package.json, web/package-lock.json, web/index.html, web/vite.config.ts, web/tsconfig.json, web/tsconfig.app.json, web/tsconfig.node.json, web/eslint.config.js, web/src/main.tsx, web/src/App.tsx, web/src/index.css, web/src/lib/api.ts, web/src/lib/api.test.ts, web/src/lib/realtime.ts, web/src/test/, .env.example, Dockerfile, .dockerignore, render.yaml, .github/workflows/, .uak/bin/smoke-project, .gitignore
- **Freeze-Allowed:** no
- **Acceptance:**
  - Demo boot: when SEED_DEMO is set, lifespan seeds the Mesa 4 demo session (Ana, Luis, the 184.00 order) so a fresh deploy has an open bill
- **Verify:** `uv run pytest -q app/tests/test_health.py && npm --prefix web ci && npm --prefix web test && npm --prefix web run build && test -s render.yaml && test -s Dockerfile`

## APY-029 · Demo pey: when DEMO_MODE is set and PEY_API_KEY is missing, get_pey returns the FakePey instead of 503, with demo_data flagged (follow-up of APY-015)

- **Type:** follow-up
- **Priority:** P1
- **Depends on:** APY-015
- **Follow-up of:** APY-015
- **Paths:** app/routers/cobros.py, app/services/cobros.py, app/services/pey/client.py, app/tests/test_cobros.py, docs/evidence/codi-charge.md
- **Freeze-Allowed:** no
- **Acceptance:**
  - Demo pey: when DEMO_MODE is set and PEY_API_KEY is missing, get_pey returns the FakePey instead of 503, with demo_data flagged
- **Verify:** `uv run pytest -q app/tests/test_cobros.py && test -s docs/evidence/codi-charge.md`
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
- **Tests:** none (build config); a red is the current Render build log failure.
- **Verify:** `rg -q '^COPY app/fixtures /src/app/fixtures' Dockerfile && npm --prefix web run build`
- **Next step:** add the COPY line, run Verify, open the PR, `uak done`. Codex reviews (cross-review).

## APY-031 · Catalog total uses the type scale (28/48): text-3xl/lg:text-4xl are off-scale and push the app to 8 type sizes, failing the repo design-lint gate (follow-up of APY-027)

- **Type:** follow-up
- **Priority:** P1
- **Depends on:** APY-027
- **Follow-up of:** APY-027
- **Paths:** app/routers/cargos.py, app/services/cargos.py, app/tests/test_cargos.py, web/src/features/catalogo/
- **Freeze-Allowed:** no
- **Acceptance:**
  - Catalog total uses the type scale (28/48): text-3xl/lg:text-4xl are off-scale and push the app to 8 type sizes, failing the repo design-lint gate
- **Verify:** `uv run pytest -q app/tests/test_cargos.py && npm --prefix web test -- src/features/catalogo && npm --prefix web run build`

## APY-032 · Re-issue a participant share as CoDi QR when the push was not received, marking the push superseded so it cannot be paid twice (follow-up of APY-015)

- **Type:** follow-up
- **Priority:** P1
- **Depends on:** APY-015
- **Follow-up of:** APY-015
- **Paths:** app/routers/cobros.py, app/services/cobros.py, app/services/pey/client.py, app/tests/test_cobros.py, docs/evidence/codi-charge.md
- **Freeze-Allowed:** no
- **Acceptance:**
  - Re-issue a participant share as CoDi QR when the push was not received, marking the push superseded so it cannot be paid twice
- **Verify:** `uv run pytest -q app/tests/test_cobros.py && test -s docs/evidence/codi-charge.md`

## APY-033 · Cuenta hero totals text-4xl -> text-2xl: main breaks design-lint (7 type sizes) and blocks every merge (follow-up of APY-013)

- **Type:** follow-up
- **Priority:** P1
- **Depends on:** APY-013
- **Follow-up of:** APY-013
- **Paths:** app/routers/cuenta.py, app/services/cuenta.py, app/tests/test_cuenta.py, web/src/features/cuenta/
- **Freeze-Allowed:** no
- **Acceptance:**
  - Cuenta hero totals text-4xl -> text-2xl: main breaks design-lint (7 type sizes) and blocks every merge
- **Verify:** `uv run pytest -q app/tests/test_cuenta.py && npm --prefix web test -- src/features/cuenta && npm --prefix web run build`
