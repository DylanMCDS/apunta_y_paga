# worklog/WL-1797198877-Dylan-cx-APY-036-hack.wgcV1A.md · APY-036

## Live summary
- Done: Pushed 3c33c6d and opened PR 36. The Fake pey demo badge persists in waiting and refusal states. Chromium verified the QR panel covers at least 40 percent of desktop and stays above the fold. 23 payment tests and 116 backend tests passed.
- Decision: Expose demo_data=true for Fake pey in mi-cobro and enlarge the QR
- Why: Resolve the critic findings and make sample payments identifiable throughout
- Failing: First visual verdict requested fixes at 9cfebc7; final verdict pending for 3c33c6d. Affected smoke ran syntax and secrets only.
- Commands: q task Verify; isolated pytest app/tests; q ruff; q design-lint; Playwright browser check; OpenCV decode; smoke --affected
- Next: Read current critic verdict, then uak done APY-036 with PR 36 and test evidence

## History
- 1797198877 | CLAIMED | Dylan-cx | claim; next: write `Reissue.test.tsx` with a fetch stub, `uak red APY-036`, wire the button.; lessons shown #6,#2 | Harness: codex | Model: codex-default
- 1797198974 | CLAIMED | Dylan-cx | Paths extended: +app/routers/cobros.py · why: Encode the returned CoDi qrString with the existing qrcode dependency and add a renderable QR matrix to the reissue response | Harness: codex | Model: codex-default
- 1797199121 | CLAIMED | Dylan-cx | checkpoint; next: Finish isolated backend and Chromium checks, then commit and request visual review | Harness: codex | Model: codex-default
- 1797199185 | CLAIMED | Dylan-cx | checkpoint; next: After genuine design verdict, open PR via GitHub connector if possible and run uak done | Harness: codex | Model: codex-default
- 1797199195 | CLAIMED | Dylan-cx | Paths extended: +app/routers/ticket.py · why: Label Fake pey values in the payment screen before QR reissue succeeds, including pending and refused states | Harness: codex | Model: codex-default
- 1797199283 | CLAIMED | Dylan-cx | checkpoint; next: Read current critic verdict, then uak done APY-036 with PR 36 and test evidence | Harness: codex | Model: codex-default
