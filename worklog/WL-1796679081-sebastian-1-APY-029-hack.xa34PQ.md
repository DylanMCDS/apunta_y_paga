# worklog/WL-1796679081-sebastian-1-APY-029-hack.xa34PQ.md · APY-029

## Live summary
- Done: Claim created; implementation pending
- Decision: Own branch and worktree
- Why: Parallel work without touching the main checkout
- Failing: No validation run yet
- Commands: `uv run pytest -q app/tests/test_cobros.py && test -s docs/evidence/codi-charge.md`
- Next: Write its tests, see them fail (uak red APY-029), then implement until this passes: `uv run pytest -q app/tests/test_cobros.py && test -s docs/evidence/codi-charge.md`

## History
- 1796679081 | CLAIMED | sebastian-1 | claim; next: Write its tests, see them fail (uak red APY-029), then implement until this passes: `uv run pytest -q app/tests/test_cobros.py && test -s docs/evidence/codi-charge.md`; lessons shown #2 | Harness: unknown | Model: unknown
