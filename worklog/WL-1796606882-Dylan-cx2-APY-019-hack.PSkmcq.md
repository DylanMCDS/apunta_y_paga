# worklog/WL-1796606882-Dylan-cx2-APY-019-hack.PSkmcq.md · APY-019

## Live summary
- Done: PR #12 handed in at 68ff140; full product smoke passed (20 Python tests, 3 web tests, web build).
- Decision: Provide web QR when the APY-023 provider or public number is unavailable.
- Why: Printing works before WhatsApp is configured.
- Failing: Live WhatsApp pending APY-023 and human configuration.
- Commands: q uv run pytest -q app/tests/test_letreros.py; smoke --affected; smoke; pdftoppm/OpenCV E2E
- Next: Integrated in main: 98b234b4be9e15bcbd7410c3aeeacf4511eed3ae

## History
- 1796606882 | CLAIMED | Dylan-cx2 | claim; next: write `app/tests/test_letreros.py`, then generate one marker with OpenCV ArUco and lay out the PDF. | Harness: codex | Model: codex-default
- 1796607226 | CLAIMED | Dylan-cx2 | checkpoint; next: Commit, push, open PR, and hand in with uak done. | Harness: codex | Model: codex-default
- 1796607251 | REVIEW | Dylan-cx2 | done; PR https://github.com/DylanMCDS/apunta_y_paga/pull/12; evidence: 68ff140: assertion red reproduced for the amended WhatsApp criterion; q Verify 4 passed; full pytest 20 passed; Ruff and smoke --affected secret scan passed. Raster at 150 dpi decoded both QR modes and ArUco IDs; both black squares measured 15.02 cm. WhatsApp exercised with a fake APY-023 provider. · red at 3bc35a6: E   AssertionError: assert ('https', 'ap.../mesa%20%231') == ('https', 'wa.../15550100000'); reviewer: - | Harness: codex | Model: codex-default
- 1796607288 | REVIEW | Dylan-cx2 | checkpoint; next: Wait for an independent review and merge through UAK if approved. | Harness: codex | Model: codex-default
- 1796607367 | REVIEW | Dylan-cc5 | review; approve; SHA 68ff140a99bf6821e4eee799ded2b3388bcd9230; reviewer Dylan-cc5 (checks unknown) | Harness: claude-code | Model: claude-default
- 1796607409 | INTEGRATED | Dylan-cx2 | merge; smoke and Verify PASS (smoke: full); commit 98b234b4be9e15bcbd7410c3aeeacf4511eed3ae; reviewer Dylan-cc5 | Harness: codex | Model: codex-default
