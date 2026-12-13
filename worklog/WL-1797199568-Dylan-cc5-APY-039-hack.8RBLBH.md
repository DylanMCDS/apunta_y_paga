# worklog/WL-1797199568-Dylan-cc5-APY-039-hack.8RBLBH.md · APY-039

## Live summary
- Done: Claim created; implementation pending
- Decision: Own branch and worktree
- Why: Parallel work without touching the main checkout
- Failing: No validation run yet
- Commands: `uv run pytest -q app/tests/test_cuenta_modos.py app/tests/test_cuenta.py && npm --prefix web test -- src/features/cuenta && npm --prefix web run build`
- Next: write both test files, `uak red APY-039`, then `split_libre` and the modes.

## History
- 1797199568 | CLAIMED | Dylan-cc5 | claim; next: write both test files, `uak red APY-039`, then `split_libre` and the modes.; lessons shown #9,#7,#2 | Harness: claude-code | Model: claude-default
- 1797199577 | CLAIMED | Dylan-cc5 | heartbeat; lease until 1797202277 | Harness: claude-code | Model: claude-default
- 1797199592 | CLAIMED | Dylan-cc5 | Paths extended: +app/services/cobros.py · why: cobros recomputes shares from sesion.modo_division; it must pass the new modes (uno_paga, monto_libre) or the charge differs from the bill | Harness: claude-code | Model: claude-default
