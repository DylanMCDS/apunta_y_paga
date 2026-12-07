# worklog/WL-1796606882-Dylan-cx2-APY-019-hack.PSkmcq.md · APY-019

## Live summary
- Done: Amend v6 integrated locally; four named tests and 20 full-suite tests green; scanned both PDF modes and measured markers at 15.02 cm.
- Decision: Use the APY-023 wa_me_link provider when present, with a same-origin web fallback.
- Why: Keeps P0 printing available before optional WhatsApp adapter ships.
- Failing: No live Meta verification; APY-023 adapter and credentials are pending.
- Commands: uak red APY-019; q uv run pytest -q app/tests/test_letreros.py; q uv run pytest -q; smoke --affected; pdftoppm and OpenCV at 150 dpi
- Next: Commit, push, open PR, and hand in with uak done.

## History
- 1796606882 | CLAIMED | Dylan-cx2 | claim; next: write `app/tests/test_letreros.py`, then generate one marker with OpenCV ArUco and lay out the PDF. | Harness: codex | Model: codex-default
- 1796607226 | CLAIMED | Dylan-cx2 | checkpoint; next: Commit, push, open PR, and hand in with uak done. | Harness: codex | Model: codex-default
