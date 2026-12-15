# worklog/WL-1797323526-Dylan-cc5-APY-088-hack.GOWxRC.md · APY-088

## Live summary
- Done: backend cart API + 5 pytest green (cef4a7a3b)
- Decision: cart in-memory per (sesion,participante); prices always from catalog; enviar reuses pedidos.crear
- Why: no db.py change allowed in Paths
- Failing: none
- Commands: bash .uak/bin/q uv run pytest -q --tb=short -x app/tests/test_carrito.py
- Next: web/src/features/menu-cliente: mesaTab.tsx + vitest + build + design-lint + screenshots + critic

## History
- 1797323526 | CLAIMED | Dylan-cc5 | claim; next: write the tests, `uak red APY-088`, then the cart API and the tab.; lessons shown #2 | Harness: claude-code | Model: claude-default
- 1797323573 | CLAIMED | Dylan-cc5 | heartbeat; lease until 1797326273 | Harness: claude-code | Model: claude-default
- 1797323604 | CLAIMED | Dylan-cc5 | checkpoint; next: web/src/features/menu-cliente: mesaTab.tsx + vitest + build + design-lint + screenshots + critic | Harness: claude-code | Model: claude-default
