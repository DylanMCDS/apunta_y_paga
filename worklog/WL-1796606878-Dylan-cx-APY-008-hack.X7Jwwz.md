# worklog/WL-1796606878-Dylan-cx-APY-008-hack.X7Jwwz.md · APY-008

## Live summary
- Done: Claim created; implementation pending
- Decision: Own branch and worktree
- Why: Parallel work without touching the main checkout
- Failing: No validation run yet
- Commands: `uv run pytest -q app/tests/test_seed.py`
- Next: write `app/seed/fogon.json` from IDEA.md §3, then the 4 tests.

## History
- 1796606878 | CLAIMED | Dylan-cx | claim; next: write `app/seed/fogon.json` from IDEA.md §3, then the 4 tests. | Harness: codex | Model: codex-default
- 1796606934 | CLAIMED | Dylan-cx | pending decision APY-008-1796606934; option: Extend APY-008 Paths to app/db.py for persisted demo_data on the eight seeded SQLModel tables; Why: Acceptance requires every seeded row to carry demo_data and none of the current SQLModel tables store it | Harness: codex | Model: codex-default
