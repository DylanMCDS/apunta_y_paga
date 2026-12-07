# STATE

Phase: execution
Updated: 1796679172
AVAILABLE: APY-020 
CLAIMED: APY-011 APY-013 APY-022 APY-028 APY-029 
BLOCKED: -
REVIEW: APY-010 APY-018 APY-021 APY-027 
INTEGRATED: (18; last 12) ... APY-007 APY-008 APY-009 APY-012 APY-014 APY-015 APY-016 APY-017 APY-019 APY-023 APY-024 APY-026 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-010 | REVIEW | Dylan-cc5 | until 1796679519
APY-011 | CLAIMED | Dylan-cc | until 1796681798
APY-013 | CLAIMED | Dylan-cc5 | until 1796681801
APY-018 | REVIEW | sebastian-1 | until 1796690195
APY-021 | REVIEW | sebastian-2 | until 1796691150
APY-022 | CLAIMED | David | until 1796624860 (EXPIRED: release --expired --read-summary TOKEN)
APY-027 | REVIEW | sebastian-1 | until 1796692656
APY-028 | CLAIMED | sebastian-2 | until 1796681769
APY-029 | CLAIMED | sebastian-1 | until 1796681781

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1796675847 | APY-021 | landing uses only scale sizes 48/20/16/14; design-lint 6 sizes (pass). Earlier diagnosis (catalogo) was wrong: the landing's text-xl/2xl was the 7th size |
- 1796677303 | deadline decision/APY-018-1796675788/1796676688 | REVERSIBLE_AND_LOG | Option: waive red: tests and code landed together in an earlier session; the 6 new tests were 
- 1796678107 | APY-027 | follow-up of APY-012 by sebastian-1: Idempotent order confirm: re-confirming the same order must not double cargos (seeded Mesa 4 goes 18400 -> 36800) | Wh
- 1796679048 | APY-028 | follow-up of APY-026 by sebastian-2: Demo boot: when SEED_DEMO is set, lifespan seeds the Mesa 4 demo session (Ana, Luis, the 184.00 order) so a fresh depl
- 1796679056 | APY-029 | follow-up of APY-015 by sebastian-1: Demo pey: when DEMO_MODE is set and PEY_API_KEY is missing, get_pey returns the FakePey instead of 503, with demo_data

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
