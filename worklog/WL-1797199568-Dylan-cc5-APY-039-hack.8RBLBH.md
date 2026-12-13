# worklog/WL-1797199568-Dylan-cc5-APY-039-hack.8RBLBH.md · APY-039

## Live summary
- Done: backend modes, cobros parity, Cuenta UI, PR 38, Verify green
- Decision: modo_division stores uno_paga:ID / monto_libre:ID=CENTS; extended claim to services/cobros.py
- Why: charge must equal bill
- Failing: test_cobros failures pre-existing on main
- Commands: uv run pytest app/tests/test_cuenta_modos.py app/tests/test_cuenta.py; npm --prefix web test -- src/features/cuenta; build; design-lint
- Next: wait critic SHIP 122332d then uak done APY-039 --pr PR38; stop dev server wt stop

## History
- 1797199568 | CLAIMED | Dylan-cc5 | claim; next: write both test files, `uak red APY-039`, then `split_libre` and the modes.; lessons shown #9,#7,#2 | Harness: claude-code | Model: claude-default
- 1797199577 | CLAIMED | Dylan-cc5 | heartbeat; lease until 1797202277 | Harness: claude-code | Model: claude-default
- 1797199592 | CLAIMED | Dylan-cc5 | Paths extended: +app/services/cobros.py · why: cobros recomputes shares from sesion.modo_division; it must pass the new modes (uno_paga, monto_libre) or the charge differs from the bill | Harness: claude-code | Model: claude-default
- 1797199869 | CLAIMED | Dylan-cc5 | checkpoint; next: wait critic SHIP 122332d then uak done APY-039 --pr PR38; stop dev server wt stop | Harness: claude-code | Model: claude-default
