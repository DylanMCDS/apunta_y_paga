# worklog/WL-1797344359-javis-w5-APY-093-hack.skhLaO.md · APY-093

## Live summary
- Done: bash .uak/bin/uak red APY-093 -> RED_OK (7 tests failed on assertions against stubs). bash .uak/bin/q uv run pytest -q --tb=short app/tests/test_factura.py -> OK exit=0 (7 passed). uv run ruff check app -> All checks passed! bash .uak/bin/q uv run pytest -q --tb=short -x -> OK exit=0 152s (full suite). · red at 7e3efed: E   assert 200 == 409
- Decision: Own branch and worktree
- Why: Parallel work without touching the main checkout
- Failing: No validation run yet
- Commands: `uv run pytest -q app/tests/test_factura.py`
- Next: Another agent reviews https://github.com/DylanMCDS/apunta_y_paga/pull/106; run .uak/bin/smoke

## History
- 1797344359 | CLAIMED | javis-w5 | claim; next: write the tests with the Fake PAC, `uak red APY-093`, then the port.; lessons shown #17,#12,#2 | Harness: unknown | Model: unknown
- 1797344779 | REVIEW | javis-w5 | done; PR https://github.com/DylanMCDS/apunta_y_paga/pull/106; evidence: bash .uak/bin/uak red APY-093 -> RED_OK (7 tests failed on assertions against stubs). bash .uak/bin/q uv run pytest -q --tb=short app/tests/test_factura.py -> OK exit=0 (7 passed). uv run ruff check app -> All checks passed! bash .uak/bin/q uv run pytest -q --tb=short -x -> OK exit=0 152s (full suite). · red at 7e3efed: E   assert 200 == 409; reviewer: - | Harness: unknown | Model: unknown
- 1797347536 | REVIEW | javis-cc2 | review; approve; SHA a4e7e632c0486504c08c18bdaf0ad21cf5353c8b; reviewer javis-cc2 (checks unknown) | Harness: claude-code | Model: unknown
