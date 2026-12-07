# worklog/WL-1796606882-Dylan-cx2-APY-019-hack.PSkmcq.md · APY-019

## Live summary
- Done: 68ff140: assertion red reproduced for the amended WhatsApp criterion; q Verify 4 passed; full pytest 20 passed; Ruff and smoke --affected secret scan passed. Raster at 150 dpi decoded both QR modes and ArUco IDs; both black squares measured 15.02 cm. WhatsApp exercised with a fake APY-023 provider. · red at 3bc35a6: E   AssertionError: assert ('https', 'ap.../mesa%20%231') == ('https', 'wa.../15550100000')
- Decision: Use the APY-023 wa_me_link provider when present, with a same-origin web fallback.
- Why: Keeps P0 printing available before optional WhatsApp adapter ships.
- Failing: No live Meta verification; APY-023 adapter and credentials are pending.
- Commands: uak red APY-019; q uv run pytest -q app/tests/test_letreros.py; q uv run pytest -q; smoke --affected; pdftoppm and OpenCV at 150 dpi
- Next: Another agent reviews https://github.com/DylanMCDS/apunta_y_paga/pull/12; run .uak/bin/smoke

## History
- 1796606882 | CLAIMED | Dylan-cx2 | claim; next: write `app/tests/test_letreros.py`, then generate one marker with OpenCV ArUco and lay out the PDF. | Harness: codex | Model: codex-default
- 1796607226 | CLAIMED | Dylan-cx2 | checkpoint; next: Commit, push, open PR, and hand in with uak done. | Harness: codex | Model: codex-default
- 1796607251 | REVIEW | Dylan-cx2 | done; PR https://github.com/DylanMCDS/apunta_y_paga/pull/12; evidence: 68ff140: assertion red reproduced for the amended WhatsApp criterion; q Verify 4 passed; full pytest 20 passed; Ruff and smoke --affected secret scan passed. Raster at 150 dpi decoded both QR modes and ArUco IDs; both black squares measured 15.02 cm. WhatsApp exercised with a fake APY-023 provider. · red at 3bc35a6: E   AssertionError: assert ('https', 'ap.../mesa%20%231') == ('https', 'wa.../15550100000'); reviewer: - | Harness: codex | Model: codex-default
