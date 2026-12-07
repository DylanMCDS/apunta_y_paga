# worklog/WL-1796612668-Dylan-cx-APY-024-hack.IwFSRu.md · APY-024

## Live summary
- Done: Claim created; implementation pending
- Decision: Own branch and worktree
- Why: Parallel work without touching the main checkout
- Failing: No validation run yet
- Commands: `uv run pytest -q app/tests/test_startup.py && uv run ruff check app/main.py app/config.py app/tests/test_startup.py`
- Next: write `app/tests/test_startup.py` first (`uak red APY-024`): use a temp sqlite `DATABASE_URL`, clear `get_settings` cache, and enter `TestClient` as a context manager so lifespan runs (do not touch the default `./apunta.db`). Then add the lifespan/`init_db` + conditional seed, keep the change small, run Verify, open the PR, and `uak done`.

## History
- 1796612668 | CLAIMED | Dylan-cx | claim; next: write `app/tests/test_startup.py` first (`uak red APY-024`): use a temp sqlite `DATABASE_URL`, clear `get_settings` cache, and enter `TestClient` as a context manager so lifespan runs (do not touch the default `./apunta.db`). Then add the lifespan/`init_db` + conditional seed, keep the change small, run Verify, open the PR, and `uak done`. | Harness: codex | Model: codex-default
- 1796612689 | CLAIMED | Dylan | handover; Dylan-cx → Dylan-cc by Dylan | Harness: claude-code | Model: unknown
- 1796612694 | CLAIMED | Dylan-cc | heartbeat; lease until 1796615394 | Harness: codex | Model: codex-default
