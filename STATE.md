# STATE

Phase: execution
Updated: 1796627866
AVAILABLE: APY-012 APY-013 APY-014 APY-018 APY-020 APY-021 
CLAIMED: APY-010 APY-011 APY-022 
BLOCKED: -
REVIEW: APY-003 APY-017 
INTEGRATED: APY-001 APY-002 APY-004 APY-005 APY-006 APY-007 APY-008 APY-009 APY-015 APY-016 APY-019 APY-023 APY-024 
CANCELLED: -

Claims (first 24; status --task ID shows detail):
APY-003 | REVIEW | David | until 1796639961
APY-010 | CLAIMED | Dylan-cc5 | until 1796630477
APY-011 | CLAIMED | Dylan-cc | until 1796630512
APY-017 | REVIEW | Dylan-cc2 | until 1796640012
APY-022 | CLAIMED | David | until 1796624860 (EXPIRED: release --expired --read-summary TOKEN)

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1796625537 | deadline lease/APY-017/1796624511 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.
- 1796625537 | deadline lease/APY-022/1796624860 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.
- 1796625599 | APY-008 | Leave APY-003 with its active reviewer and skip APY-010 while claimed. | Why: The kit reported an active review lease, APY-010 is claimed, and the current 
- 1796625697 | APY-010 | JSON under /api/l/{token}; /l/{token} serves SPA for browsers | Why: SPA route /l/:token collides with the JSON path; web api() prefixes /api
- 1796626019 | APY-010 | Waiting APY-003 merge; it was rejected by Dylan-cx2 (needs owner fix) | Why: done refuses until APY-003 INTEGRATED

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
