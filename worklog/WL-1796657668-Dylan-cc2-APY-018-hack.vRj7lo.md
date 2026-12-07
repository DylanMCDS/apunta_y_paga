# worklog/WL-1796657668-Dylan-cc2-APY-018-hack.vRj7lo.md · APY-018

## Live summary
- Done: GET /sesiones/{id}/ticket (+/api alias) and web page features/pago (hero, QR/link fallback, live refetch, states); Verify green, pushed
- Decision: ticket allowed when sesion PAGADA/CERRADA; waiting hero data comes from query params monto/negocio/metodo/qr/link; ?demo=1 = labelled sample
- Why: 403 body must not leak data; cobrar response (qr_url, link_url) is passed by the caller
- Failing: none
- Commands: bash .uak/bin/q bash -c 'uv run pytest -q app/tests/test_ticket.py && npm --prefix web test -- src/features/pago && npm --prefix web run build'
- Next: screenshots to .uak-shots/APY-018 (390+1280, light/dark), design-critic SHIP, wait APY-003 integrated, merge main, uak done

## History
- 1796657668 | CLAIMED | Dylan-cc2 | claim; next: write `app/tests/test_ticket.py`, then the page against the APY-002 cobro fixture.; ahead on APY-003's handed-in commit ccfe1b9 | Harness: claude-code | Model: claude-default
- 1796657687 | CLAIMED | Dylan-cc2 | heartbeat; lease until 1796660387 | Harness: claude-code | Model: claude-default
- 1796658324 | CLAIMED | Dylan-cc2 | checkpoint; next: screenshots to .uak-shots/APY-018 (390+1280, light/dark), design-critic SHIP, wait APY-003 integrated, merge main, uak done | Harness: claude-code | Model: claude-default
- 1796658706 | CLAIMED | Dylan-cc2 | heartbeat; lease until 1796661406 | Harness: claude-code | Model: claude-default
