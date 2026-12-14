# STATE

Phase: execution
Updated: 1797283815
AVAILABLE: (50; last 12) ... APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-123 APY-129 APY-130 APY-020 APY-126 
CLAIMED: APY-069 APY-079 APY-125 
BLOCKED: -
REVIEW: APY-054 APY-055 APY-057 APY-064 APY-074 APY-076 APY-077 APY-078 APY-083 APY-084 APY-124 
INTEGRATED: (65; last 12) ... APY-059 APY-060 APY-061 APY-062 APY-063 APY-065 APY-073 APY-075 APY-121 APY-122 APY-127 APY-128 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-054 | REVIEW | Dylan-cc | until 1797297271
APY-055 | REVIEW | Dylan-cc5 | until 1797298179
APY-057 | REVIEW | Dylan-h2 | until 1797297624
APY-064 | REVIEW | Dylan-h2 | until 1797297621
APY-069 | CLAIMED | fer-1 | until 1797286515
APY-074 | REVIEW | fer-2 | until 1797295998
APY-076 | REVIEW | Dylan-h1 | until 1797297300
APY-077 | REVIEW | fer-1 | until 1797297770
APY-078 | REVIEW | fer-1 | until 1797297772
APY-079 | CLAIMED | fer-2 | until 1797285428
APY-083 | REVIEW | fer-1 | until 1797297980
APY-084 | REVIEW | Dylan-cc5 | until 1797298172
APY-124 | REVIEW | Dylan-cc | until 1797297279
APY-125 | CLAIMED | Dylan-cc5 | until 1797282897 (EXPIRED: release --expired --read-summary TOKEN)

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797281459 | extend APY-074 | fer-2 | +app/db.py | Why: tablas ticket enviado y reseña
- 1797281469 | extend APY-074 | fer-2 | +app/services/ledger.py | Why: hook cobro_pagado
- 1797281854 | APY-044 | Integrate the approved one-day API-key scope; APY-130 owns 2–365-day hosting. | Why: Dylan-h1 approved b9742c9; GitHub and claims independently confirm i
- 1797282918 | deadline lease/APY-125/1797282897 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.
- 1797282941 | APY-064 | 2nd reject: fix in-Paths findings popularidad.py:122,146,169 next; :74 needs timestamp outside Paths (asked human) | Why: pace critical, no strong model

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
