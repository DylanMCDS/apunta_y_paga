# worklog/WL-1797323039-Dylan-cc-APY-072-hack.g7kBQJ.md · APY-072

## Live summary
- Done: queue.ts (IndexedDB+memory store), useOffline, banner, sw.js, manifest, SW registration; Verify green; pushed 4911bf3
- Decision: queue offline only when navigator.onLine is false; online network errors keep old retry behavior
- Why: existing test reuses key on network failure; must not break
- Failing: none
- Commands: npm --prefix web test -- src/lib/offline src/features/catalogo && npm --prefix web run build
- Next: capture .uak-shots/APY-072/1280.png+390.png (offline banner), design-lint --changed, design-critic SHIP, gh pr create, uak done --to Dylan-h1

## History
- 1797323039 | CLAIMED | Dylan-cc | claim; next: write the tests, `uak red APY-072`, then the queue.; lessons shown #2 | Harness: claude-code | Model: claude-default
- 1797323051 | CLAIMED | Dylan-cc | checkpoint; next: write tests offline_order_is_queued, queue_replays_in_order_when_online, replay_uses_same_idempotency_key in web/src/lib/offline, uak red APY-072, then queue + sw + banner; read web/DESIGN.md catalogo row first | Harness: claude-code | Model: claude-default
- 1797323054 | CLAIMED | Dylan-cc | handoff; next: write tests offline_order_is_queued, queue_replays_in_order_when_online, replay_uses_same_idempotency_key in web/src/lib/offline, uak red APY-072, then queue + sw + banner; read web/DESIGN.md catalogo row first | Harness: claude-code | Model: claude-default
- 1797323393 | CLAIMED | Dylan-cc | heartbeat; lease until 1797326093 | Harness: claude-code | Model: claude-default
- 1797323475 | CLAIMED | Dylan-cc | checkpoint; next: capture .uak-shots/APY-072/1280.png+390.png (offline banner), design-lint --changed, design-critic SHIP, gh pr create, uak done --to Dylan-h1 | Harness: claude-code | Model: claude-default
- 1797323479 | CLAIMED | Dylan-cc | handoff; next: capture .uak-shots/APY-072/1280.png+390.png (offline banner), design-lint --changed, design-critic SHIP, gh pr create, uak done --to Dylan-h1 | Harness: claude-code | Model: claude-default
- 1797325649 | CLAIMED | Dylan-cc | heartbeat; lease until 1797328349 | Harness: claude-code | Model: claude-default
