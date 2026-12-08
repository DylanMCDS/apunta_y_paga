# STATE

Phase: execution
Updated: 1796706058
AVAILABLE: APY-020 
CLAIMED: APY-022 
BLOCKED: -
REVIEW: APY-010 APY-013 APY-018 
INTEGRATED: (25; last 12) ... APY-016 APY-017 APY-019 APY-021 APY-023 APY-024 APY-026 APY-027 APY-028 APY-029 APY-030 APY-031 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-010 | REVIEW | Dylan-cc5 | until 1796720414
APY-013 | REVIEW | Dylan-cc5 | until 1796720452
APY-018 | REVIEW | sebastian-1 | until 1796719537
APY-022 | CLAIMED | David | until 1796704087 (EXPIRED: release --expired --read-summary TOKEN)

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1796704075 | APY-031 | follow-up of APY-027 by sebastian-2: Catalog total uses the type scale (28/48): text-3xl/lg:text-4xl are off-scale and push the app to 8 type sizes, failin
- 1796704142 | deadline lease/APY-022/1796704087 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.
- 1796704750 | APY-010 | anyio from_thread.run_sync w/ direct fallback | Why: reject #435
- 1796705073 | APY-018 | QR/link not stored by cobros (APY-015 request sent); red recorded for repro tests only | Why: server cannot return stored links until APY-015 persists them
- 1796705257 | APY-008 | Respect the other reviewer lock and report APY-010 checks through the kit | Why: The task tip moved while testing and its new SHA already has a reviewer

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
