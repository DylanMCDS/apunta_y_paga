# worklog/WL-1797312439-javier-2-APY-131-hack.vVspqp.md · APY-131

## Live summary
- Done: test_participantes, test_mesa, test_whatsapp green; ruff app ok; full suite fails only 2 test_health (Windows, fixed in PR 89) and test_optimizador fast timing test · red at f490d18: E   AssertionError: assert False
- Decision: Own branch and worktree
- Why: Parallel work without touching the main checkout
- Failing: No validation run yet
- Commands: `uv run pytest -q app/tests/test_participantes.py`
- Next: Another agent reviews https://github.com/DylanMCDS/apunta_y_paga/pull/90; run .uak/bin/smoke

## History
- 1797312439 | CLAIMED | javier-2 | claim; next: write the tests, `uak red APY-131`, then the GET and the event field.; lessons shown #2 | Harness: claude | Model: claude-sonnet-5-5
- 1797313084 | CLAIMED | javier-2 | pending decision APY-131-1797313084; option: Delta over APY-132: active participants may read the list; es_host kept beside es_anfitrion; Why: APY-131 criteria ask it; APY-132 limited to host/staff; pending, removed and outsiders still get 403 | Harness: claude | Model: claude-sonnet-5-5
- 1797313139 | REVIEW | javier-2 | done; PR https://github.com/DylanMCDS/apunta_y_paga/pull/90; evidence: test_participantes, test_mesa, test_whatsapp green; ruff app ok; full suite fails only 2 test_health (Windows, fixed in PR 89) and test_optimizador fast timing test · red at f490d18: E   AssertionError: assert False; reviewer: - | Harness: claude | Model: claude-sonnet-5-5
