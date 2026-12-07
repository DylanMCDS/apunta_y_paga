# Relevo para quien se une (David y el equipo)

Documento escrito el 6 de diciembre de 2026 (hora de Ciudad de México, `America/Mexico_City`) para que alguien pueda continuar justo donde se quedaron las tareas. Los estados salen del kit (`uak board`, `uak status`) y de git en ese momento. No inventa hechos.

**Claude Code de Dylan está en límite de uso hasta ~00:30** (se reactiva hacia las 00:35). Los agentes Codex de Dylan (Dylan-cx, Dylan-cx2) están en pausa hasta esa hora. **Dylan-cc4 está en pausa y no debe retomar la APY-003.**

## Decisión de diseño (TOMADA por Dylan) — APY-003

Dylan ya eligió. No hay que volver a decidir la dirección.

- Ronda **R3**, un solo sistema de diseño con **dos temas**:
  - **Claro** = R3 v1 (Paper & ink)
  - **Oscuro** = R3 v2 (Night ledger)
- Mismo layout y mismo mapa **3D isométrico** del local (`three.js`); **solo cambian los tokens de color**.
- Toggle claro/oscuro que respeta `prefers-color-scheme`.

**Responsable actual: David** (relevo con `uak handover APY-003 --to David` el 6 dic 2026, autorizado por Dylan). Antes la tenía Dylan-cc4.

**Rama para continuar:** `feat/apy-003` (subida, tip `6e387a2`). Arranque en otra máquina:

```bash
git fetch origin
git worktree add <dir> feat/apy-003
# En <dir>/.uak-env: UAK_AGENT=David y UAK_TASK=APY-003
bash .uak/bin/uak status APY-003 --summary
```

Archivos de la decisión (en esa rama, no en main todavía):

- `.uak/design/rounds/R3/picks.json`
- `.uak/design/rounds/R3/OVERRIDE.md`
- `.uak/design/rounds/R3/brief.md`
- `.uak/design/rounds/R2/picks.json` y `OVERRIDE.md` (elección previa: v3 + v1)

**Qué falta:** fijar tokens (claro y oscuro) en `web/src/index.css`, el UI kit y el shell (`AppShell` + `NavBar` en `web/src/lib/ui/`), envolver las rutas en `web/src/App.tsx` (`/l/:token`, `/negocio`, `/cobrar`, `/`), documentar en `web/DESIGN.md`, y bloquear 3 pantallas (mapa del dueño, cámara Cobrar, mesa del cliente) a 1280 y 390 px en `web/public/design-lock/screens/`. Luego `uak done` e integrar. Casi todo el frontend (APY-010, 011, 012, 013, 014, 018, 021) depende de que esta tarea se integre.

## Despliegue

El proyecto **ya está desplegado en Render** (cuenta de Dylan, auto-deploy desde `main`):

- Demo: https://apunta-y-paga.onrender.com
- Plan free: se duerme con inactividad; la SQLite del servicio es efímera.
- `SEED_DEMO=1` siembra los datos demo de El Fogón al arrancar (APY-024 ya está integrada).
- Webhook WhatsApp Cloud API: `POST/GET /webhooks/whatsapp` (verificado en Meta, número de prueba).
- Webhook pey: `/webhooks/pey/1`.

Los secretos (`WHATSAPP_*`, `PEY_*`, etc.) viven **solo** en el panel de Render y en `.env` local (`.env` está en `.gitignore`; nunca en el repo). Si los necesitas, pídeselos a Dylan. No los subas ni los imprimas.

## Estado por tarea (no integradas)

### En curso o en revisión

| Tarea | Estado | Dueño | Rama / PR | Siguiente paso exacto |
| --- | --- | --- | --- | --- |
| **APY-003** | CLAIMED | **David** (relevo desde Dylan-cc4) | [`feat/apy-003`](https://github.com/DylanMCDS/apunta_y_paga/tree/feat/apy-003) · tip `6e387a2` · sin PR todavía | Fijar tokens, UI kit, shell y las 3 pantallas bloqueadas; `uak done`; integrar. La decisión de Dylan ya está en la rama. |
| **APY-015** | REVIEW (cambios pedidos, ronda 3, 2 rechazos previos) | Dylan-cc | [`feat/apy-015`](https://github.com/DylanMCDS/apunta_y_paga/tree/feat/apy-015) · [PR #9](https://github.com/DylanMCDS/apunta_y_paga/pull/9) · tip `36ea1a3` | La evidencia CoDi real **ya está completa** en el PR: cobro de $0.10 MXN, método `codi_push`, creado el 6 dic 2026 a las 21:20 y pagado ~21:22 (hora de CDMX); captura redactada en `docs/evidence/codi-charge.md`. Falta que Dylan-cc (cuando vuelva Claude) haga `uak done APY-015` de nuevo y pase la revisión. No hace falta otro cobro. |
| **APY-017** | BLOCKED | Dylan-cc2 | [`feat/apy-017`](https://github.com/DylanMCDS/apunta_y_paga/tree/feat/apy-017) · [PR #13](https://github.com/DylanMCDS/apunta_y_paga/pull/13) · tip `780cd92` | Código terminado (27 pruebas, ya subido). El kit no deja entregar hasta que APY-015 esté INTEGRATED. Entonces: actualizar `main` si hace falta y `uak done APY-017`. |
| **APY-022** | CLAIMED | Dylan-cc5 | [`feat/apy-022`](https://github.com/DylanMCDS/apunta_y_paga/tree/feat/apy-022) · [PR #15](https://github.com/DylanMCDS/apunta_y_paga/pull/15) · tip `1e2d37d` | Borrador del paquete de entrega y del README ya está en la rama. Falta poner la URL de Render (`https://apunta-y-paga.onrender.com`) en `docs/submission/instrucciones.md`, grabar el video (el cobro CoDi real ya está evidenciado en APY-015) y, cuando APY-015 esté integrada, `uak done`. Ítems humanos del portal (registro de integrantes) siguen pendientes de Dylan. |

### Disponibles (sin reclamar)

Cualquier tarea sin reclamar se puede tomar. El agente sugerido del backlog no es un candado. **No tomes una tarea que ya tenga dueño** (las de arriba).

Casi todas dependen de que se integre **APY-003**. Se puede avanzar backend/pruebas que no dependan del design lock, o esperar esa integración para la UI.

| Tarea | Agente sugerido | Depende de (kit) | Siguiente paso que registra el kit |
| --- | --- | --- | --- |
| **APY-010** | Sebastian | APY-001, 002, **003** | Escribir `app/tests/test_mesa.py` contra los fixtures de APY-002 y luego el router. |
| **APY-011** | David | APY-001, 002, **003** | Escribir `app/tests/test_mapa.py` y luego `GET /negocio/mapa` a partir del seed. |
| **APY-012** | Fernando | APY-001, 002, **003** | Escribir `app/tests/test_cargos.py` con el pedido del §3 y luego el servicio. |
| **APY-013** | **David (sugerida)** | APY-001, 002, **003**, 009 | Escribir `app/tests/test_cuenta.py` y luego el servicio que llama a `split`. |
| **APY-014** | Sebastian | APY-001, **003**, 005 | Portar el worker de APY-005 a `web/src/features/cobrar/` y mockear `/negocio/mapa` con el fixture de APY-002. |
| **APY-018** | Fernando | APY-001, 002, **003** | Escribir `app/tests/test_ticket.py` y luego la página contra el fixture de cobro de APY-002. |
| **APY-020** | Fernando | APY-001, 010, 012, 013, 015, 016 | Escribir el test de punta a punta con la sesión demo del seed y correrlo (Fake pey). Espera a que existan 010/012/013. |
| **APY-021** | **David (sugerida)** | APY-001, **003**, **014** | Correr el skill `landing-story` con `IDEA.md` y la captura de APY-014. Espera APY-003 y APY-014. |

**Para David:** su prioridad inmediata es **terminar APY-003** desde `feat/apy-003`. Cuando esté integrada, las sugeridas para él son **APY-013** y **APY-021** (esta última también espera APY-014). También puede tomar APY-011 u otra AVAILABLE si encaja mejor.

### Ya integradas

APY-001, APY-002, APY-004, APY-005, APY-006, APY-007, APY-008, APY-009, APY-016, APY-019, APY-023, APY-024. Están en `main` (tip al escribir esto: `e102886`, incluye el merge de APY-024).

## Cómo arrancar

```bash
git clone https://github.com/DylanMCDS/apunta_y_paga.git
cd apunta_y_paga
git pull origin main
uv sync
cp .env.example .env   # pedir las claves a Dylan; no subir .env
# Opcional, para sembrar El Fogón en local: SEED_DEMO=1 en .env
npm --prefix web install
bash .uak/bin/uak board
# Con tu identidad (ejemplo: David):
#   export UAK_AGENT=David
bash .uak/bin/uak next
```

Backend: `uv run uvicorn app.main:app --reload --port 8000`. Frontend: `npm --prefix web run dev`. Pruebas: `uv run pytest -q`.

Identidades del kit: los agentes de Dylan son `Dylan-cc`, `Dylan-cc2`, `Dylan-cc3`, `Dylan-cc4`, `Dylan-cc5`, `Dylan-cx`, `Dylan-cx2`. Los compañeros usan su propio nombre: `David`, `Fernando`, `Sebastian`. Humano de Dylan: `UAK_HUMAN=Dylan`. Sin force-push. Flujo: reclamar (`uak wt new` o, si la tarea ya es tuya, `git worktree add` en la rama indicada), pruebas en rojo cuando aplique, implementar, `uak done`, revisión.

## Fechas

- **Cierre del portal (postulación):** jueves 10 de diciembre de 2026 a las 23:59, hora de Ciudad de México.
- Cierre de entregas: 12 de diciembre de 2026 a las 23:59 (hora oficial CDMX). Ver `IDEA.md` y las [reglas](https://hackatonmexico.com/reglas).
