# worklog/WL-1796606882-Dylan-cx2-APY-019-hack.PSkmcq.md · APY-019

## Live summary
- Done: APY-019 already integrated as 98b234b. Recorded APY-003 review rejection on ccfe1b9 and removed its review checkout.
- Decision: -
- Why: -
- Failing: APY-003 uses a static SVG with no Three.js scene required by R3. The route matcher also throws URIError on malformed URL escapes.
- Commands: APY-003 task Verify and smoke --affected ran. npm run build passed, npm test 9/9, Chromium rendered four normal routes at 1280 and 390. uak review recorded reject.
- Next: APY-019 is integrated. On resume run uak next, which currently offers the APY-017 review. APY-011 waits on APY-003.

## History
- 1796606882 | CLAIMED | Dylan-cx2 | claim; next: write `app/tests/test_letreros.py`, then generate one marker with OpenCV ArUco and lay out the PDF. | Harness: codex | Model: codex-default
- 1796607226 | CLAIMED | Dylan-cx2 | checkpoint; next: Commit, push, open PR, and hand in with uak done. | Harness: codex | Model: codex-default
- 1796607251 | REVIEW | Dylan-cx2 | done; PR https://github.com/DylanMCDS/apunta_y_paga/pull/12; evidence: 68ff140: assertion red reproduced for the amended WhatsApp criterion; q Verify 4 passed; full pytest 20 passed; Ruff and smoke --affected secret scan passed. Raster at 150 dpi decoded both QR modes and ArUco IDs; both black squares measured 15.02 cm. WhatsApp exercised with a fake APY-023 provider. · red at 3bc35a6: E   AssertionError: assert ('https', 'ap.../mesa%20%231') == ('https', 'wa.../15550100000'); reviewer: - | Harness: codex | Model: codex-default
- 1796607288 | REVIEW | Dylan-cx2 | checkpoint; next: Wait for an independent review and merge through UAK if approved. | Harness: codex | Model: codex-default
- 1796607367 | REVIEW | Dylan-cc5 | review; approve; SHA 68ff140a99bf6821e4eee799ded2b3388bcd9230; reviewer Dylan-cc5 (checks unknown) | Harness: claude-code | Model: claude-default
- 1796607409 | INTEGRATED | Dylan-cx2 | merge; smoke and Verify PASS (smoke: full); commit 98b234b4be9e15bcbd7410c3aeeacf4511eed3ae; reviewer Dylan-cc5 | Harness: codex | Model: codex-default
- 1796625735 | INTEGRATED | Dylan-cx2 | checkpoint; next: APY-019 is integrated. On resume run uak next, which currently offers the APY-017 review. APY-011 waits on APY-003. | Harness: codex | Model: codex-default
- 1796625738 | INTEGRATED | Dylan-cx2 | handoff; next: APY-019 is integrated. On resume run uak next, which currently offers the APY-017 review. APY-011 waits on APY-003. | Harness: codex | Model: codex-default
