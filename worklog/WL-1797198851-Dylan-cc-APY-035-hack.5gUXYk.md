# worklog/WL-1797198851-Dylan-cc-APY-035-hack.5gUXYk.md · APY-035

## Live summary
- Done: tables, enums, auditoria, fixtures, 5 tests green
- Decision: v2 enums in app/schemas/v2.py (test_contract pins v1); participante lowercase
- Why: existing tests pin both
- Failing: 7 pre-existing failures also on main (test_cobros demo x6, test_whatsapp x1)
- Commands: bash .uak/bin/q uv run pytest -q
- Next: PR + uak done

## History
- 1797198851 | CLAIMED | Dylan-cc | claim; next: write `app/tests/test_contract_v2.py`, `uak red APY-035`, then the tables; run the whole suite.; lessons shown #2 | Harness: claude-code | Model: claude-default
- 1797198920 | CLAIMED | Dylan-cc | heartbeat; lease until 1797201620 | Harness: claude-code | Model: claude-default
- 1797199080 | CLAIMED | Dylan-cc | checkpoint; next: PR + uak done | Harness: claude-code | Model: claude-default
