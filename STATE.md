# STATE

Phase: execution
Updated: 1796708336
AVAILABLE: APY-020 
CLAIMED: APY-022 
BLOCKED: -
REVIEW: APY-010 APY-013 APY-018 
INTEGRATED: (25; last 12) ... APY-016 APY-017 APY-019 APY-021 APY-023 APY-024 APY-026 APY-027 APY-028 APY-029 APY-030 APY-031 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-010 | REVIEW | Dylan-cc5 | until 1796722709
APY-013 | REVIEW | Dylan-cc5 | until 1796722725
APY-018 | REVIEW | sebastian-1 | until 1796719537
APY-022 | CLAIMED | David | until 1796704087 (EXPIRED: release --expired --read-summary TOKEN)

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1796705073 | APY-018 | QR/link not stored by cobros (APY-015 request sent); red recorded for repro tests only | Why: server cannot return stored links until APY-015 persists them
- 1796705257 | APY-008 | Respect the other reviewer lock and report APY-010 checks through the kit | Why: The task tip moved while testing and its new SHA already has a reviewer
- 1796706064 | APY-013 | dual paths like cargos.py | Why: reject #462 browser 404/405
- 1796706067 | APY-010 | text-2xl not 4xl | Why: reject #459 type scale
- 1796706782 | APY-008 | Terminar sin esperar. Sin revisiones ni merges elegibles; APY-020 depende de APY-010 y APY-013. | Why: Chromium reprodujo el incumplimiento de cuenta en vi

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
