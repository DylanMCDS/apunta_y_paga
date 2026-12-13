# STATE

Phase: execution
Updated: 1797201512
AVAILABLE: (76; last 12) ... APY-110 APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-020 APY-041 
CLAIMED: APY-047 APY-053 APY-056 APY-061 
BLOCKED: APY-121 
REVIEW: APY-038 APY-039 APY-042 APY-043 
INTEGRATED: (35; last 12) ... APY-026 APY-027 APY-028 APY-029 APY-030 APY-031 APY-032 APY-033 APY-034 APY-035 APY-036 APY-037 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-038 | REVIEW | Dylan-cc | until 1797215678
APY-039 | REVIEW | Dylan-cc5 | until 1797215897
APY-042 | REVIEW | Dylan-cc5 | until 1797215191
APY-043 | REVIEW | Dylan-h1 | until 1797215891
APY-047 | CLAIMED | Dylan-h2 | until 1797215791
APY-053 | CLAIMED | Dylan-cx | until 1797204187
APY-056 | CLAIMED | Dylan-h2 | until 1797204088
APY-061 | CLAIMED | Dylan-h1 | until 1797204184
APY-121 | BLOCKED | Dylan-cc | until 1797204102

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797201406 | APY-053 | Start with service-level tests for the three named criteria, then test the authenticated route once the staff contract is integrated. | Why: APY-047 is sti
- 1797201411 | extend APY-056 | Dylan-h2 | +app/services/ledger.py | Why: apply_payment must keep session PARCIAL and mark payer inactivo for mi-parte payments
- 1797201497 | APY-039 | logic-only web change; visuals unchanged | Why: no chromium, playwright install needs approval
- 1797201501 | plan --amend | Dylan/Dylan | amended: APY-121 | Why: scope or criteria fixed before review
- 1797201512 | plan --amend | Dylan/Dylan | amended: APY-047 Paths: app/main.py, app/services/staff_auth.py, app/routers/staff_auth.py, app/tests/test_staff_auth.py → app/main.py

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
