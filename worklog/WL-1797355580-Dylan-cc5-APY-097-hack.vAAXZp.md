# worklog/WL-1797355580-Dylan-cc5-APY-097-hack.vAAXZp.md · APY-097

## Live summary
- Done: backend: quote, deposit, final, evidence, retention; test_taller 8 passed
- Decision: tables CotizacionT/EvidenciaT live in services/taller.py (db.py outside Paths); charges via cobros._charge_one_ex with fixed idempotency keys
- Why: db.py not in Paths
- Failing: none
- Commands: bash .uak/bin/q uv run pytest -q --tb=short -x app/tests/test_taller.py
- Next: UI web/src/features/taller (quote card with Aprobar on customer page, staff panel), vitest, build, shots, design-critic, then uak done

## History
- 1797355580 | CLAIMED | Dylan-cc5 | claim; next: write the tests, `uak red APY-097`, then the service.; lessons shown #17,#2 | Harness: claude-code | Model: claude-default
- 1797358935 | CLAIMED | Dylan-cc5 | heartbeat; lease until 1797361635 | Harness: claude-code | Model: claude-default
- 1797358996 | CLAIMED | Dylan-cc5 | checkpoint; next: UI web/src/features/taller (quote card with Aprobar on customer page, staff panel), vitest, build, shots, design-critic, then uak done | Harness: claude-code | Model: claude-default
- 1797359001 | CLAIMED | Dylan-cc5 | handoff; next: UI web/src/features/taller (quote card with Aprobar on customer page, staff panel), vitest, build, shots, design-critic, then uak done | Harness: claude-code | Model: claude-default
