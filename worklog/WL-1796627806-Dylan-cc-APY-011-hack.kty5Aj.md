# worklog/WL-1796627806-Dylan-cc-APY-011-hack.kty5Aj.md · APY-011

## Live summary
- Done: backend: /negocio/mapa, /ws/negocio, /ws/sesion/{id}; 3 pytest green
- Decision: serve both /x and /api/x paths; poll-drain relay for cross-thread publish
- Why: web api.ts prefixes /api; spec names bare paths
- Failing: none
- Commands: bash .uak/bin/q uv run pytest -q app/tests/test_mapa.py
- Next: web/src/features/mapa: route.tsx, vitest test, build, screenshots, design-critic

## History
- 1796627806 | CLAIMED | Dylan-cc | claim; next: write `app/tests/test_mapa.py`, then `GET /negocio/mapa` from the seed shape.; ahead on APY-003's handed-in commit ccfe1b9 | Harness: claude-code | Model: claude-default
- 1796627812 | CLAIMED | Dylan-cc | heartbeat; lease until 1796630512 | Harness: claude-code | Model: claude-default
- 1796627904 | CLAIMED | Dylan-cc | checkpoint; next: web/src/features/mapa: route.tsx, vitest test, build, screenshots, design-critic | Harness: claude-code | Model: claude-default
- 1796629088 | CLAIMED | Dylan-cc | heartbeat; lease until 1796631788 | Harness: claude-code | Model: claude-default
- 1796630977 | CLAIMED | Dylan-cc | heartbeat; lease until 1796633677 | Harness: claude-code | Model: claude-default
- 1796632943 | CLAIMED | Dylan-cc | heartbeat; lease until 1796635643 | Harness: claude-code | Model: claude-default
