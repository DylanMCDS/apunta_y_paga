# worklog/WL-1797326236-Dylan-cc5-APY-087-hack.5JMuqz.md · APY-087

## Live summary
- Done: Tests+Pedidos.tsx, mapaPanel.tsx, route /negocio/pedidos; 3 tests green, build OK, design-lint PASS (47daf0e)
- Decision: Poll 5s + websocket refetch; modify posts items+motivo; duplicate chip from optional posible_duplicado/duplicado_de
- Why: Backend GET /pedidos returns no items/cliente/duplicate; UI handles them as optional fields
- Failing: none
- Commands: bash .uak/bin/q npm --prefix web test -- src/features/pedidos; bash .uak/bin/q npm --prefix web run build; bash .uak/bin/design-lint
- Next: Capture .uak-shots/APY-087/1280.png+390.png with Playwright (mock /api/pedidos), design-lint --changed, design-critic on 47daf0e, then PR + uak done --to Dylan-h1

## History
- 1797326236 | CLAIMED | Dylan-cc5 | claim; next: write the tests, `uak red APY-087`, then the panel.; lessons shown #2 | Harness: claude-code | Model: claude-default
- 1797326245 | CLAIMED | Dylan-cc5 | handoff; next: write the tests, `uak red APY-087`, then the panel. | Harness: claude-code | Model: claude-default
- 1797328196 | CLAIMED | Dylan-cc5 | heartbeat; lease until 1797330896 | Harness: claude-code | Model: claude-default
- 1797328278 | CLAIMED | Dylan-cc5 | checkpoint; next: Capture .uak-shots/APY-087/1280.png+390.png with Playwright (mock /api/pedidos), design-lint --changed, design-critic on 47daf0e, then PR + uak done --to Dylan-h1 | Harness: claude-code | Model: claude-default
- 1797328281 | CLAIMED | Dylan-cc5 | handoff; next: Capture .uak-shots/APY-087/1280.png+390.png with Playwright (mock /api/pedidos), design-lint --changed, design-critic on 47daf0e, then PR + uak done --to Dylan-h1 | Harness: claude-code | Model: claude-default
- 1797330493 | CLAIMED | Dylan-cc5 | heartbeat; lease until 1797333193 | Harness: claude-code | Model: claude-default
