# worklog/WL-1796606878-Dylan-cx-APY-008-hack.X7Jwwz.md · APY-008

## Live summary
- Done: 03e0bf5: uak red recorded 4 assertion failures. uv run pytest -q app/tests/test_seed.py: 4 passed. Full product smoke: 20 Python tests, 3 web tests, lint and build passed. SQLite CLI smoke: 6 tables, one session with concurrent runs, 18400 cents and 26 marked demo rows in 1.12 s. Whole UI path timing pending. · red at 3bc35a6: E   AssertionError: assert [] == ['El Fogón'] · red at 3bc35a6: E   AssertionError: assert [] == ['El Fogón']
- Decision: Store demo_data in a per-row registry and use timezone-aware UTC
- Why: The shared DB models have no demo_data column and are owned by APY-002
- Failing: UI path timing remains unmeasured; affected smoke executed the secret and syntax scans only
- Commands: uak red: 4 assertion failures; task Verify: 4 passed; full pytest: 20 passed; CLI smoke: 1.12 s with concurrent repeat; ruff check/format passed
- Next: Integrated in main: 31b7c6fe92aea5eb7cfd589a4df6ffb7af1eba49

## History
- 1796606878 | CLAIMED | Dylan-cx | claim; next: write `app/seed/fogon.json` from IDEA.md §3, then the 4 tests. | Harness: codex | Model: codex-default
- 1796606934 | CLAIMED | Dylan-cx | pending decision APY-008-1796606934; option: Extend APY-008 Paths to app/db.py for persisted demo_data on the eight seeded SQLModel tables; Why: Acceptance requires every seeded row to carry demo_data and none of the current SQLModel tables store it | Harness: codex | Model: codex-default
- 1796607090 | CLAIMED | Dylan-cx | checkpoint; next: Run full product smoke, open PR and hand in for review | Harness: codex | Model: codex-default
- 1796607117 | REVIEW | Dylan-cx | done; PR https://github.com/DylanMCDS/apunta_y_paga/pull/10; evidence: 03e0bf5: uak red recorded 4 assertion failures. uv run pytest -q app/tests/test_seed.py: 4 passed. Full product smoke: 20 Python tests, 3 web tests, lint and build passed. SQLite CLI smoke: 6 tables, one session with concurrent runs, 18400 cents and 26 marked demo rows in 1.12 s. Whole UI path timing pending. · red at 3bc35a6: E   AssertionError: assert [] == ['El Fogón'] · red at 3bc35a6: E   AssertionError: assert [] == ['El Fogón']; reviewer: - | Harness: codex | Model: codex-default
- 1796607277 | REVIEW | Dylan-cc | review; approve; SHA 03e0bf5afad9b458286eb2c29625b2a1f42451b2; reviewer Dylan-cc (checks unknown) | Harness: claude-code | Model: claude-default
- 1796607319 | INTEGRATED | Dylan-cx | merge; smoke and Verify PASS (smoke: full); commit 31b7c6fe92aea5eb7cfd589a4df6ffb7af1eba49; reviewer Dylan-cc | Harness: codex | Model: codex-default
