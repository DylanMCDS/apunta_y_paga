# STATE

Phase: execution
Updated: 1797298389
AVAILABLE: (48; last 12) ... APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-129 APY-130 APY-131 APY-134 APY-020 
CLAIMED: APY-067 APY-069 APY-079 APY-126 APY-133 
BLOCKED: -
REVIEW: APY-066 APY-074 APY-076 APY-077 APY-078 APY-083 APY-123 APY-125 APY-132 
INTEGRATED: (71; last 12) ... APY-062 APY-063 APY-064 APY-065 APY-073 APY-075 APY-084 APY-121 APY-122 APY-124 APY-127 APY-128 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-066 | REVIEW | Dylan-h2 | until 1797312735
APY-067 | CLAIMED | Dylan-cx | until 1797299701
APY-069 | CLAIMED | fer-1 | until 1797286649 (EXPIRED: release --expired --read-summary TOKEN)
APY-074 | REVIEW | fer-2 | until 1797295998
APY-076 | REVIEW | Dylan-h1 | until 1797311516
APY-077 | REVIEW | fer-1 | until 1797308609
APY-078 | REVIEW | fer-1 | until 1797308586
APY-079 | CLAIMED | fer-2 | until 1797285428 (EXPIRED: release --expired --read-summary TOKEN)
APY-083 | REVIEW | fer-1 | until 1797308589
APY-123 | REVIEW | Dylan-cc | until 1797311452
APY-125 | REVIEW | Dylan-cc5 | until 1797312731
APY-126 | CLAIMED | Dylan-cc5 | until 1797301060
APY-132 | REVIEW | Dylan-h1 | until 1797312720
APY-133 | CLAIMED | Dylan-cc | until 1797301042

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797296888 | plan --amend | Dylan/Dylan | amended: APY-126 Paths: app/services/escaneo/service.py, app/tests/test_escaneo.py, app/services/cuenta.py, app/tests/test_correcciones.
- 1797296903 | plan --amend | Dylan/Dylan | amended: APY-126 Verify changed; | Why: scope or criteria fixed before review
- 1797296992 | APY-067 | Used camera-level tests for selection, tapping, and the warning. The pose test covers the camera position in the sign coordinate frame. | Why: Critical pac
- 1797297089 | APY-133 | autouse chdir-tmp fixture | Why: env_ignore_empty lets .env PEY_API_KEY override setenv('')
- 1797297307 | APY-066 | merge gate red from main ruff errors (APY-126), not my diff | Why: Dylan msg #1529: he integrates once APY-126 is on main

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
