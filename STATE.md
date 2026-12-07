# STATE

Phase: execution
Updated: 1796676553
AVAILABLE: APY-020 
CLAIMED: APY-011 APY-013 APY-021 APY-022 
BLOCKED: -
REVIEW: APY-010 APY-018 
INTEGRATED: (18; last 12) ... APY-007 APY-008 APY-009 APY-012 APY-014 APY-015 APY-016 APY-017 APY-019 APY-023 APY-024 APY-026 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-010 | REVIEW | Dylan-cc5 | until 1796679519
APY-011 | CLAIMED | Dylan-cc | until 1796681798
APY-013 | CLAIMED | Dylan-cc5 | until 1796681801
APY-018 | REVIEW | sebastian-1 | until 1796690195
APY-021 | CLAIMED | sebastian-2 | until 1796678547
APY-022 | CLAIMED | David | until 1796624860 (EXPIRED: release --expired --read-summary TOKEN)

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1796673795 | APY-014 | no server endpoint returns pre-charge per-person amounts (mi-cobro needs a cobro, ticket needs paid, cuenta is fixture-only); client split in businessMap.t
- 1796673860 | APY-014 | client split as fallback, server wins when non-zero | Why: human: stop waiting on APY-011 #241
- 1796674635 | APY-026 | SPAStaticFiles falls back to index.html on 404 except api/ and assets/ | Why: deep links 404'd on built app; missing chunks must not get HTML
- 1796675541 | APY-021 | hero = cropped real Cobrar capture (mocked map, fake camera, stub detector); numbers only from IDEA §10 (sunday ~10-15 min, CoDi 21 M) | Why: landing need
- 1796675847 | APY-021 | landing uses only scale sizes 48/20/16/14; design-lint 6 sizes (pass). Earlier diagnosis (catalogo) was wrong: the landing's text-xl/2xl was the 7th size |

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
