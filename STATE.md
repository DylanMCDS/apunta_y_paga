# STATE

Phase: execution
Updated: 1797303282
AVAILABLE: (47; last 12) ... APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-129 APY-130 APY-131 APY-134 APY-020 
CLAIMED: APY-067 APY-069 APY-079 
BLOCKED: -
REVIEW: APY-066 APY-070 APY-074 APY-076 APY-077 APY-078 APY-083 APY-123 APY-125 APY-132 APY-133 APY-135 
INTEGRATED: (71; last 12) ... APY-062 APY-063 APY-064 APY-065 APY-073 APY-075 APY-084 APY-121 APY-122 APY-124 APY-127 APY-128 
CANCELLED: APY-025 APY-126 

Claims (first 24; status --task ID shows detail):
APY-066 | REVIEW | Dylan-h2 | until 1797315512
APY-067 | CLAIMED | Dylan-cx | until 1797302694 (EXPIRED: release --expired --read-summary TOKEN)
APY-069 | CLAIMED | fer-1 | until 1797286649 (EXPIRED: release --expired --read-summary TOKEN)
APY-070 | REVIEW | Dylan-h2 | until 1797316596
APY-074 | REVIEW | fer-2 | until 1797295998
APY-076 | REVIEW | Dylan-h1 | until 1797316143
APY-077 | REVIEW | fer-1 | until 1797308609
APY-078 | REVIEW | fer-1 | until 1797308586
APY-079 | CLAIMED | fer-2 | until 1797285428 (EXPIRED: release --expired --read-summary TOKEN)
APY-083 | REVIEW | fer-1 | until 1797308589
APY-123 | REVIEW | Dylan-cc | until 1797317472
APY-125 | REVIEW | Dylan-cc5 | until 1797314556
APY-132 | REVIEW | Dylan-h1 | until 1797316134
APY-133 | REVIEW | Dylan-cc | until 1797313126
APY-135 | REVIEW | Dylan-cc5 | until 1797314575

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797301720 | APY-070 | one sesion per queue entry at a tipo=mostrador lugar | Why: reuses charge_session unchanged
- 1797301776 | plan --amend | Dylan/Dylan | amended: APY-123 Paths: app/routers/webhooks.py, app/services/barrido.py, app/db.py#CobroT, app/services/staff_auth.py, app/services/esc
- 1797301881 | APY-123 | keep fixture hunk; ask human amend (extend refused, claim narrowed) | Why: reverting breaks test_barrido with router get_pey wiring authorized by #1560
- 1797302196 | APY-070 | own /api/mostrador/verificar instead of editing mesa.py | Why: mesa.py outside Paths, task in REVIEW cannot extend
- 1797303009 | deadline lease/APY-067/1797302694 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
