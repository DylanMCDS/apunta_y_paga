# STATE

Phase: execution
Updated: 1796685181
AVAILABLE: APY-020 
CLAIMED: APY-022 
BLOCKED: -
REVIEW: APY-010 APY-011 APY-013 APY-018 
INTEGRATED: (23; last 12) ... APY-015 APY-016 APY-017 APY-019 APY-021 APY-023 APY-024 APY-026 APY-027 APY-028 APY-029 APY-030 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-010 | REVIEW | Dylan-cc5 | until 1796699458
APY-011 | REVIEW | Dylan-cc | until 1796699345
APY-013 | REVIEW | Dylan-cc5 | until 1796699581
APY-018 | REVIEW | sebastian-1 | until 1796690195
APY-022 | CLAIMED | David | until 1796624860 (EXPIRED: release --expired --read-summary TOKEN)

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1796683256 | plan --amend | Dylan/Dylan | amended: APY-030 | Why: scope or criteria fixed before review
- 1796684593 | APY-013 | backend splits by asignado_a | Why: reject 69d212d
- 1796684945 | APY-011 | separate effect refetches only when connected=true (avoids stale-seq cancel on close) | Why: reject: reconnect without event left table stale
- 1796684947 | APY-013 | keep Persona N (API has no names) | Why: critic P1s
- 1796685175 | APY-013 | backend preview needed for choose-state hero | Why: critic REVISE 949c234 P1: choose state has no amount hero (15% of frame)

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
