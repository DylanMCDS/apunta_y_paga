# worklog/WL-1797201261-Dylan-cc-APY-121-hack.e3J3gN.md · APY-121

## Live summary
- Done: Claim created; implementation pending
- Decision: Own branch and worktree
- Why: Parallel work without touching the main checkout
- Failing: No validation run yet
- Commands: `git check-ignore -q apunta.db && git diff --name-only origin/main...HEAD | grep -qx .gitignore`
- Next: add `*.db` to .gitignore, run the Verify, commit, push, open the PR and hand in with `uak done APY-121 --pr URL --evidence ... --no-ui "only .gitignore"`.

## History
- 1797201261 | CLAIMED | Dylan-cc | claim; next: add `*.db` to .gitignore, run the Verify, commit, push, open the PR and hand in with `uak done APY-121 --pr URL --evidence ... --no-ui "only .gitignore"`.; lessons shown #2 | Harness: claude-code | Model: claude-default
- 1797201271 | CLAIMED | Dylan-cc | heartbeat; lease until 1797203971 | Harness: claude-code | Model: claude-default
