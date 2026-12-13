# STATE

Phase: execution
Updated: 1797201703
AVAILABLE: (76; last 12) ... APY-110 APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-020 APY-041 
CLAIMED: APY-053 APY-061 
BLOCKED: APY-121 
REVIEW: APY-038 APY-039 APY-042 APY-043 APY-047 APY-056 
INTEGRATED: (35; last 12) ... APY-026 APY-027 APY-028 APY-029 APY-030 APY-031 APY-032 APY-033 APY-034 APY-035 APY-036 APY-037 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-038 | REVIEW | Dylan-cc | until 1797215678
APY-039 | REVIEW | Dylan-cc5 | until 1797216103
APY-042 | REVIEW | Dylan-cc5 | until 1797215191
APY-043 | REVIEW | Dylan-h1 | until 1797215891
APY-047 | REVIEW | Dylan-h2 | until 1797215970
APY-053 | CLAIMED | Dylan-cx | until 1797204322
APY-056 | REVIEW | Dylan-h2 | until 1797216033
APY-061 | CLAIMED | Dylan-h1 | until 1797204308
APY-121 | BLOCKED | Dylan-cc | until 1797204102

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797201501 | plan --amend | Dylan/Dylan | amended: APY-121 | Why: scope or criteria fixed before review
- 1797201512 | plan --amend | Dylan/Dylan | amended: APY-047 Paths: app/main.py, app/services/staff_auth.py, app/routers/staff_auth.py, app/tests/test_staff_auth.py → app/main.py
- 1797201535 | APY-056 | own shares keys = active + already-charged; ledger keeps PARCIAL if an active participant has no cobro | Why: paid payer goes inactivo so shares must not s
- 1797201605 | APY-061 | X-Personal-Id header identifies staff; ahora() patched for frozen clock | Why: no auth layer exists yet
- 1797201619 | APY-053 | Kept the service callable independently of staff routing and refused any share with a pey reference while cancellation is unresolved. | Why: APY-047 is not

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
