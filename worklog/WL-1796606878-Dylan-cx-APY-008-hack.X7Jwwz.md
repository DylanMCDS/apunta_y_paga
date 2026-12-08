# worklog/WL-1796606878-Dylan-cx-APY-008-hack.X7Jwwz.md · APY-008

## Live summary
- Done: APY-010 cc52af4 revisión independiente registrada como reject. APY-013 10c722f en revisión por Dylan-cx2, autor avisado e inbox confirmado.
- Decision: Terminar sin esperar. Sin revisiones ni merges elegibles; APY-020 depende de APY-010 y APY-013.
- Why: Chromium reprodujo el incumplimiento de cuenta en vivo; kit rechazó una segunda revisión sobre el mismo SHA de APY-013.
- Failing: MesaPage.tsx:39 abre /api/ws/sesion:1 y backend sirve /api/ws/sesion/1; POST cargos 201 y total pasa de $184 a $212 solo al recargar.
- Commands: uak brief; uak review --start; wt review; Verify exacto; smoke --full --affected sin configuración compartida (85 pytest, 50 Vitest); Chromium; uak review --verdict reject; uak inbox --ack; uak next; uak board
- Next: En la próxima sesión ejecutar uak next. APY-008 está INTEGRATED; no hay una tarea propia activa.

## History
- 1796606878 | CLAIMED | Dylan-cx | claim; next: write `app/seed/fogon.json` from IDEA.md §3, then the 4 tests. | Harness: codex | Model: codex-default
- 1796606934 | CLAIMED | Dylan-cx | pending decision APY-008-1796606934; option: Extend APY-008 Paths to app/db.py for persisted demo_data on the eight seeded SQLModel tables; Why: Acceptance requires every seeded row to carry demo_data and none of the current SQLModel tables store it | Harness: codex | Model: codex-default
- 1796607090 | CLAIMED | Dylan-cx | checkpoint; next: Run full product smoke, open PR and hand in for review | Harness: codex | Model: codex-default
- 1796607117 | REVIEW | Dylan-cx | done; PR https://github.com/DylanMCDS/apunta_y_paga/pull/10; evidence: 03e0bf5: uak red recorded 4 assertion failures. uv run pytest -q app/tests/test_seed.py: 4 passed. Full product smoke: 20 Python tests, 3 web tests, lint and build passed. SQLite CLI smoke: 6 tables, one session with concurrent runs, 18400 cents and 26 marked demo rows in 1.12 s. Whole UI path timing pending. · red at 3bc35a6: E   AssertionError: assert [] == ['El Fogón'] · red at 3bc35a6: E   AssertionError: assert [] == ['El Fogón']; reviewer: - | Harness: codex | Model: codex-default
- 1796607277 | REVIEW | Dylan-cc | review; approve; SHA 03e0bf5afad9b458286eb2c29625b2a1f42451b2; reviewer Dylan-cc (checks unknown) | Harness: claude-code | Model: claude-default
- 1796607319 | INTEGRATED | Dylan-cx | merge; smoke and Verify PASS (smoke: full); commit 31b7c6fe92aea5eb7cfd589a4df6ffb7af1eba49; reviewer Dylan-cc | Harness: codex | Model: codex-default
- 1796625599 | INTEGRATED | Dylan-cx | checkpoint; next: Fresh session: run uak next for review offers. Recheck eligibility and the board before taking any implementation task. | Harness: codex | Model: codex-default
- 1796625602 | INTEGRATED | Dylan-cx | handoff; next: Fresh session: run uak next for review offers. Recheck eligibility and the board before taking any implementation task. | Harness: codex | Model: codex-default
- 1796627869 | INTEGRATED | Dylan-cx | handoff; next: Fresh session: run uak next for review offers. Recheck eligibility and the board before taking any implementation task. | Harness: codex | Model: codex-default
- 1796627919 | INTEGRATED | Dylan-cx | checkpoint; next: Run uak next in a fresh session. Review APY-017 on a new offer with matching SHA. Check board and pace before claiming. | Harness: codex | Model: codex-default
- 1796627922 | INTEGRATED | Dylan-cx | handoff; next: Run uak next in a fresh session. Review APY-017 on a new offer with matching SHA. Check board and pace before claiming. | Harness: codex | Model: codex-default
- 1796705257 | INTEGRATED | Dylan-cx | checkpoint; next: Finish APY-018 exact Verify and inspect the real payment fallback contract | Harness: codex | Model: codex-default
- 1796706782 | INTEGRATED | Dylan-cx | checkpoint; next: En la próxima sesión ejecutar uak next. APY-008 está INTEGRATED; no hay una tarea propia activa. | Harness: codex | Model: codex-default
