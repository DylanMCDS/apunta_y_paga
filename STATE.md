# STATE

Phase: execution
Updated: 1797259731
AVAILABLE: (62; last 12) ... APY-115 APY-116 APY-117 APY-118 APY-119 APY-123 APY-124 APY-125 APY-126 APY-020 APY-057 APY-083 
CLAIMED: APY-055 APY-127 
BLOCKED: -
REVIEW: APY-038 APY-046 APY-048 APY-049 APY-051 APY-053 APY-054 APY-060 APY-075 APY-084 
INTEGRATED: (52; last 12) ... APY-045 APY-047 APY-050 APY-052 APY-056 APY-058 APY-061 APY-062 APY-063 APY-065 APY-121 APY-122 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-038 | REVIEW | Dylan-cc | until 1797273053
APY-046 | REVIEW | fer-2 | until 1797233143
APY-048 | REVIEW | Dylan-h2 | until 1797273813
APY-049 | REVIEW | Dylan-h1 | until 1797272966
APY-051 | REVIEW | sebastian-1 | until 1797271424
APY-053 | REVIEW | sebastian-2 | until 1797272137
APY-054 | REVIEW | Dylan-cc | until 1797272305
APY-055 | CLAIMED | Dylan-cc5 | until 1797273868
APY-060 | REVIEW | sebastian-1 | until 1797272385
APY-075 | REVIEW | Dylan-h1 | until 1797270660
APY-084 | REVIEW | Dylan-cc5 | until 1797272997
APY-127 | CLAIMED | Dylan-h2 | until 1797262185

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797258658 | plan | Dylan/Dylan | tasks added: APY-127 | Why: backlog without PR (Plan-Channel: claims)
- 1797258914 | APY-048 | none | Why: approve was on 2613135
- 1797259465 | APY-055 | billing filter + staff matcher need Paths amend (staff_auth.py, cuenta.py, cobros.py) | Why: REVIEW tasks cannot extend; human msg #1147 sent
- 1797259481 | APY-127 | done blocked by Tests field 'none (docs)' gate; asked human to amend | Why: done.sh test_gate only accepts exact none
- 1797259647 | plan --amend | Dylan/Dylan | amended: APY-055 Paths: app/routers/correcciones.py, app/services/correcciones.py, app/tests/test_correcciones.py → app/routers/correc

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
