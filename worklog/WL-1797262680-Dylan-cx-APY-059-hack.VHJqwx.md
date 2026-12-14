# worklog/WL-1797262680-Dylan-cx-APY-059-hack.VHJqwx.md · APY-059

## Live summary
- Done: Template criterion pushed in 9f6b4e26. Confirmed current staff and persistence interfaces.
- Decision: Build and verify atomic business/owner persistence before exposing registration.
- Why: New staff sessions reach the existing map route, which selects the first business, and the internal reconcile route, which has no tenant argument.
- Failing: Public registration requires a provisioning boundary or staff tenant isolation outside Paths.
- Commands: uak status --task APY-059; uak pace; targeted map, staff middleware and login reads
- Next: Record red on atomic registration service, implement and verify; request a decision on public registration boundary.

## History
- 1797262680 | CLAIMED | Dylan-cx | claim; next: write the tests, `uak red APY-059`, then the templates.; lessons shown #2 | Harness: codex | Model: codex-default
- 1797262775 | CLAIMED | Dylan-cx | checkpoint; next: Add the two remaining acceptance tests and stubs, record red, then implement POST /negocios and owner-scoped GET/PATCH /negocio/preferencias. Routers are auto-discovered. Inspect staff middleware and PIN storage integration before wiring and extend Paths if required. | Harness: codex | Model: codex-default
- 1797262783 | CLAIMED | Dylan-cx | handoff; next: Add the two remaining acceptance tests and stubs, record red, then implement POST /negocios and owner-scoped GET/PATCH /negocio/preferencias. Routers are auto-discovered. Inspect staff middleware and PIN storage integration before wiring and extend Paths if required. | Harness: codex | Model: codex-default
- 1797263383 | CLAIMED | Dylan-cx | heartbeat; lease until 1797266083 | Harness: codex | Model: codex-default
- 1797263442 | CLAIMED | Dylan-cx | checkpoint; next: Record red on atomic registration service, implement and verify; request a decision on public registration boundary. | Harness: codex | Model: codex-default
