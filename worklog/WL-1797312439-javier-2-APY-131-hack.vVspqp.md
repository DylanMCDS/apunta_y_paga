# worklog/WL-1797312439-javier-2-APY-131-hack.vVspqp.md · APY-131

## Live summary
- Done: PR 90 in review
- Decision: Delta over APY-132: active participants may read the list; es_host kept beside es_anfitrion
- Why: APY-131 criteria ask it; APY-132 limited to host/staff; pending, removed and outsiders still get 403
- Failing: none own
- Commands: pytest test_participantes mesa whatsapp; ruff check app
- Next: Integrated in main: abda0cac367cbabb51288e19c96f8fe3bd419a68

## History
- 1797312439 | CLAIMED | javier-2 | claim; next: write the tests, `uak red APY-131`, then the GET and the event field.; lessons shown #2 | Harness: claude | Model: claude-sonnet-5-5
- 1797313084 | CLAIMED | javier-2 | pending decision APY-131-1797313084; option: Delta over APY-132: active participants may read the list; es_host kept beside es_anfitrion; Why: APY-131 criteria ask it; APY-132 limited to host/staff; pending, removed and outsiders still get 403 | Harness: claude | Model: claude-sonnet-5-5
- 1797313139 | REVIEW | javier-2 | done; PR https://github.com/DylanMCDS/apunta_y_paga/pull/90; evidence: test_participantes, test_mesa, test_whatsapp green; ruff app ok; full suite fails only 2 test_health (Windows, fixed in PR 89) and test_optimizador fast timing test · red at f490d18: E   AssertionError: assert False; reviewer: - | Harness: claude | Model: claude-sonnet-5-5
- 1797313429 | REVIEW | javier-2 | checkpoint; next: address review verdict | Harness: claude | Model: claude-sonnet-5-5
- 1797314438 | REVIEW | scheduler | deadline decision APY-131-1797313084; option: Delta over APY-132: active participants may read the list; es_host kept beside es_anfitrion; Why: APY-131 criteria ask it; APY-132 limited to host/staff; pending, removed and outsiders still get 403
- 1797315829 | REVIEW | Dylan-h1 | review; approve; SHA f45a199ac933ae1fc275324162cf173156cccd65; reviewer Dylan-h1 (checks unknown) | Harness: claude-code | Model: claude-default
- 1797318545 | REVIEW | Dylan-h2 | merge rechazado; Process interrupted; needs revalidation | Harness: claude-code | Model: claude-default
- 1797320845 | INTEGRATED | Dylan-h1 | merge; smoke and Verify PASS (smoke: train of 2: full); commit abda0cac367cbabb51288e19c96f8fe3bd419a68; reviewer Dylan-h1 | Harness: claude-code | Model: claude-default
