# worklog/WL-1797198877-Dylan-cx-APY-036-hack.wgcV1A.md · APY-036

## Live summary
- Done: Pushed 9cfebc7: 22 payment tests, 76 frontend tests, full isolated backend suite, build, lint and real Chromium with Fake pey passed. OpenCV decoded the rendered QR to the API payload.
- Decision: Use the existing backend encoder and existing UI primitives
- Why: No third-party request or new dependency; additive contract communicated in #576
- Failing: The light install reports PRODUCT_UNVERIFIED for --affected; executed product checks independently. CLI PR permission unavailable.
- Commands: q task Verify; isolated pytest app/tests; q ruff; npm lint/test/build; Playwright reduced-motion at 1280 and 390; OpenCV QR decode
- Next: After genuine design verdict, open PR via GitHub connector if possible and run uak done

## History
- 1797198877 | CLAIMED | Dylan-cx | claim; next: write `Reissue.test.tsx` with a fetch stub, `uak red APY-036`, wire the button.; lessons shown #6,#2 | Harness: codex | Model: codex-default
- 1797198974 | CLAIMED | Dylan-cx | Paths extended: +app/routers/cobros.py · why: Encode the returned CoDi qrString with the existing qrcode dependency and add a renderable QR matrix to the reissue response | Harness: codex | Model: codex-default
- 1797199121 | CLAIMED | Dylan-cx | checkpoint; next: Finish isolated backend and Chromium checks, then commit and request visual review | Harness: codex | Model: codex-default
- 1797199185 | CLAIMED | Dylan-cx | checkpoint; next: After genuine design verdict, open PR via GitHub connector if possible and run uak done | Harness: codex | Model: codex-default
- 1797199195 | CLAIMED | Dylan-cx | Paths extended: +app/routers/ticket.py · why: Label Fake pey values in the payment screen before QR reissue succeeds, including pending and refused states | Harness: codex | Model: codex-default
