# worklog/WL-1797198877-Dylan-cx-APY-036-hack.wgcV1A.md · APY-036

## Live summary
- Done: Claim created; implementation pending
- Decision: Own branch and worktree
- Why: Parallel work without touching the main checkout
- Failing: No validation run yet
- Commands: `npm --prefix web test -- src/features/pago && npm --prefix web run build`
- Next: write `Reissue.test.tsx` with a fetch stub, `uak red APY-036`, wire the button.

## History
- 1797198877 | CLAIMED | Dylan-cx | claim; next: write `Reissue.test.tsx` with a fetch stub, `uak red APY-036`, wire the button.; lessons shown #6,#2 | Harness: codex | Model: codex-default
- 1797198974 | CLAIMED | Dylan-cx | Paths extended: +app/routers/cobros.py · why: Encode the returned CoDi qrString with the existing qrcode dependency and add a renderable QR matrix to the reissue response | Harness: codex | Model: codex-default
