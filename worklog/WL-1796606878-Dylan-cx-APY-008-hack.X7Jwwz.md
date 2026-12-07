# worklog/WL-1796606878-Dylan-cx-APY-008-hack.X7Jwwz.md · APY-008

## Live summary
- Done: Pushed 03e0bf5 with El Fogón fixture, seed CLI, provenance and four tests
- Decision: Store demo_data in a per-row registry and use timezone-aware UTC
- Why: The shared DB models have no demo_data column and are owned by APY-002
- Failing: UI path timing remains unmeasured; affected smoke executed the secret and syntax scans only
- Commands: uak red: 4 assertion failures; task Verify: 4 passed; full pytest: 20 passed; CLI smoke: 1.12 s with concurrent repeat; ruff check/format passed
- Next: Run full product smoke, open PR and hand in for review

## History
- 1796606878 | CLAIMED | Dylan-cx | claim; next: write `app/seed/fogon.json` from IDEA.md §3, then the 4 tests. | Harness: codex | Model: codex-default
- 1796606934 | CLAIMED | Dylan-cx | pending decision APY-008-1796606934; option: Extend APY-008 Paths to app/db.py for persisted demo_data on the eight seeded SQLModel tables; Why: Acceptance requires every seeded row to carry demo_data and none of the current SQLModel tables store it | Harness: codex | Model: codex-default
- 1796607090 | CLAIMED | Dylan-cx | checkpoint; next: Run full product smoke, open PR and hand in for review | Harness: codex | Model: codex-default
