# worklog/WL-1797323526-Dylan-cc5-APY-088-hack.GOWxRC.md · APY-088

## Live summary
- Done: backend + web tab (menu-cliente/MenuCliente.tsx, mesaTab.tsx 'Pedir' order 31) pushed 2b8844147; pytest 5, vitest 5, build, design-lint all green
- Decision: tab id pedir (not menu): built-in read-only Menú tab lives in MesaPage.tsx outside my Paths; cart GET returns negocio_id for /negocios/{id}/menu
- Why: cannot edit MesaPage; slot discovery only adds tabs
- Failing: none
- Commands: bash .uak/bin/q uv run pytest -q --tb=short -x app/tests/test_carrito.py; bash .uak/bin/q npm --prefix web test -- src/features/menu-cliente; bash .uak/bin/q npm --prefix web run build; bash .uak/bin/design-lint
- Next: capture .uak-shots/APY-088/1280.png+390.png (python playwright is in .venv; serve built web via uvicorn app.main:app with seeded DB, join Mesa 4, open Pedir tab), run design-critic on the SHA, then uak done APY-088 --to Dylan-h1 with PR; msg human to drop duplicate built-in Menú tab in MesaPage

## History
- 1797323526 | CLAIMED | Dylan-cc5 | claim; next: write the tests, `uak red APY-088`, then the cart API and the tab.; lessons shown #2 | Harness: claude-code | Model: claude-default
- 1797323573 | CLAIMED | Dylan-cc5 | heartbeat; lease until 1797326273 | Harness: claude-code | Model: claude-default
- 1797323604 | CLAIMED | Dylan-cc5 | checkpoint; next: web/src/features/menu-cliente: mesaTab.tsx + vitest + build + design-lint + screenshots + critic | Harness: claude-code | Model: claude-default
- 1797323684 | CLAIMED | Dylan-cc5 | checkpoint; next: capture .uak-shots/APY-088/1280.png+390.png (python playwright is in .venv; serve built web via uvicorn app.main:app with seeded DB, join Mesa 4, open Pedir tab), run design-critic on the SHA, then uak done APY-088 --to Dylan-h1 with PR; msg human to drop duplicate built-in Menú tab in MesaPage | Harness: claude-code | Model: claude-default
- 1797323687 | CLAIMED | Dylan-cc5 | handoff; next: capture .uak-shots/APY-088/1280.png+390.png (python playwright is in .venv; serve built web via uvicorn app.main:app with seeded DB, join Mesa 4, open Pedir tab), run design-critic on the SHA, then uak done APY-088 --to Dylan-h1 with PR; msg human to drop duplicate built-in Menú tab in MesaPage | Harness: claude-code | Model: claude-default
- 1797325691 | CLAIMED | Dylan-cc5 | heartbeat; lease until 1797328391 | Harness: claude-code | Model: claude-default
