# worklog/WL-1796737314-sebastian-2-APY-032-hack.gYUQg9.md · APY-032

## Live summary
- Done: Claim created; implementation pending
- Decision: Own branch and worktree
- Why: Parallel work without touching the main checkout
- Failing: No validation run yet
- Commands: `uv run pytest -q app/tests/test_cobros.py && test -s docs/evidence/codi-charge.md`
- Next: Write its tests, see them fail (uak red APY-032), then implement until this passes: `uv run pytest -q app/tests/test_cobros.py && test -s docs/evidence/codi-charge.md`

## History
- 1796737314 | CLAIMED | sebastian-2 | claim; next: Write its tests, see them fail (uak red APY-032), then implement until this passes: `uv run pytest -q app/tests/test_cobros.py && test -s docs/evidence/codi-charge.md`; lessons shown #2 | Harness: unknown | Model: unknown
