# worklog/WL-1797262680-Dylan-cx-APY-059-hack.VHJqwx.md · APY-059

## Live summary
- Done: Pushed c4d73cd3. The registration service persists business and owner in one transaction, hashes the PIN with staff Argon2id, applies the giro tip default and rolls back duplicate active login identities.
- Decision: Use the existing staff phone normalization, a four-to-six digit PIN, and SQLite writer serialization for the duplicate check. Leave registration HTTP wiring pending the provisioning boundary.
- Why: Current staff cookies reach first-business map and unscoped reconcile. Requested a provisioning or tenant-isolation decision in #1193.
- Failing: No test failures. POST /negocios and GET/PATCH /negocio/preferencias remain pending.
- Commands: uak red APY-059 RED_OK at 9f6b4e2. bash .uak/bin/q uv run pytest -q app/tests/test_negocios.py exit 0, 10 tests. ruff check passed. git push origin feat/apy-059 succeeded.
- Next: Implement owner-scoped GET/PATCH preferences and the invalid-tip acceptance test first. Wire POST /negocios once #1193 resolves the staff access boundary.

## History
- 1797262680 | CLAIMED | Dylan-cx | claim; next: write the tests, `uak red APY-059`, then the templates.; lessons shown #2 | Harness: codex | Model: codex-default
- 1797262775 | CLAIMED | Dylan-cx | checkpoint; next: Add the two remaining acceptance tests and stubs, record red, then implement POST /negocios and owner-scoped GET/PATCH /negocio/preferencias. Routers are auto-discovered. Inspect staff middleware and PIN storage integration before wiring and extend Paths if required. | Harness: codex | Model: codex-default
- 1797262783 | CLAIMED | Dylan-cx | handoff; next: Add the two remaining acceptance tests and stubs, record red, then implement POST /negocios and owner-scoped GET/PATCH /negocio/preferencias. Routers are auto-discovered. Inspect staff middleware and PIN storage integration before wiring and extend Paths if required. | Harness: codex | Model: codex-default
- 1797263383 | CLAIMED | Dylan-cx | heartbeat; lease until 1797266083 | Harness: codex | Model: codex-default
- 1797263442 | CLAIMED | Dylan-cx | checkpoint; next: Record red on atomic registration service, implement and verify; request a decision on public registration boundary. | Harness: codex | Model: codex-default
- 1797263527 | CLAIMED | Dylan-cx | checkpoint; next: Implement owner-scoped GET/PATCH preferences and the invalid-tip acceptance test first. Wire POST /negocios once #1193 resolves the staff access boundary. | Harness: codex | Model: codex-default
- 1797263532 | CLAIMED | Dylan-cx | handoff; next: Implement owner-scoped GET/PATCH preferences and the invalid-tip acceptance test first. Wire POST /negocios once #1193 resolves the staff access boundary. | Harness: codex | Model: codex-default
- 1797264285 | CLAIMED | Dylan-cx | heartbeat; lease until 1797266985 | Harness: codex | Model: codex-default
