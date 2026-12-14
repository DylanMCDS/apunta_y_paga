# STATE

Phase: execution
Updated: 1797212932
AVAILABLE: (71; last 12) ... APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-020 APY-041 APY-053 
CLAIMED: APY-040 APY-046 APY-054 
BLOCKED: -
REVIEW: APY-038 APY-042 APY-043 APY-047 APY-048 APY-050 APY-061 APY-063 
INTEGRATED: (38; last 12) ... APY-029 APY-030 APY-031 APY-032 APY-033 APY-034 APY-035 APY-036 APY-037 APY-039 APY-056 APY-121 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-038 | REVIEW | Dylan-cc | until 1797218083
APY-040 | CLAIMED | fer-1 | until 1797212452 (EXPIRED: release --expired --read-summary TOKEN)
APY-042 | REVIEW | Dylan-cc5 | until 1797218079
APY-043 | REVIEW | Dylan-h1 | until 1797221588
APY-046 | CLAIMED | fer-2 | until 1797212367 (EXPIRED: release --expired --read-summary TOKEN)
APY-047 | REVIEW | Dylan-h2 | until 1797227332
APY-048 | REVIEW | Dylan-h2 | until 1797225151
APY-050 | REVIEW | Dylan-h2 | until 1797225154
APY-054 | CLAIMED | Dylan-cc | until 1797206408 (EXPIRED: release --expired --read-summary TOKEN)
APY-061 | REVIEW | Dylan-h1 | until 1797220425
APY-063 | REVIEW | Dylan-h1 | until 1797220428

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797209667 | APY-046 | fail closed: join reply drops the link and logs when PUBLIC_BASE_URL is empty | Why: criterion: never a relative link
- 1797209752 | APY-040 | preview-only split change; generic holder name | Why: router/cuenta outside Paths
- 1797210737 | deadline decision/APY-040-1797209552/1797210452 | REVERSIBLE_AND_LOG | Option: Cambiar división reopens the split modes as a preview (GET /sesiones/{id}/cuenta?modo
- 1797212922 | deadline lease/APY-040/1797212452 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.
- 1797212922 | deadline lease/APY-046/1797212367 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
