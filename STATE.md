# STATE

Phase: execution
Updated: 1797301715
AVAILABLE: (47; last 12) ... APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-129 APY-130 APY-131 APY-134 APY-020 
CLAIMED: APY-067 APY-069 APY-079 
BLOCKED: -
REVIEW: APY-066 APY-070 APY-074 APY-076 APY-077 APY-078 APY-083 APY-123 APY-125 APY-132 APY-133 APY-135 
INTEGRATED: (71; last 12) ... APY-062 APY-063 APY-064 APY-065 APY-073 APY-075 APY-084 APY-121 APY-122 APY-124 APY-127 APY-128 
CANCELLED: APY-025 APY-126 

Claims (first 24; status --task ID shows detail):
APY-066 | REVIEW | Dylan-h2 | until 1797315512
APY-067 | CLAIMED | Dylan-cx | until 1797302694
APY-069 | CLAIMED | fer-1 | until 1797286649 (EXPIRED: release --expired --read-summary TOKEN)
APY-070 | REVIEW | Dylan-h2 | until 1797316102
APY-074 | REVIEW | fer-2 | until 1797295998
APY-076 | REVIEW | Dylan-h1 | until 1797314212
APY-077 | REVIEW | fer-1 | until 1797308609
APY-078 | REVIEW | fer-1 | until 1797308586
APY-079 | CLAIMED | fer-2 | until 1797285428 (EXPIRED: release --expired --read-summary TOKEN)
APY-083 | REVIEW | fer-1 | until 1797308589
APY-123 | REVIEW | Dylan-cc | until 1797315517
APY-125 | REVIEW | Dylan-cc5 | until 1797314556
APY-132 | REVIEW | Dylan-h1 | until 1797314206
APY-133 | REVIEW | Dylan-cc | until 1797313126
APY-135 | REVIEW | Dylan-cc5 | until 1797314575

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797299905 | APY-123 | barrido router get_pey optional; llaves.get_pey faked None in test_barrido | Why: human #1560 authorized barrido.py scheduler+endpoint edits
- 1797299910 | APY-067 | Use a synthetic 960×720 camera stream and the real worker on /cobrar with a fixture map. | Why: Exercise downscaling, pose, reticle, tapping and foreign-m
- 1797299989 | APY-067 | Handoff after reproducing browser worker script load failure across preview and standalone HTTP fixture, and across installed Chrome and Playwright Chromiu
- 1797301034 | deadline decision/APY-067-1797299978/1797300878 | REVERSIBLE_AND_LOG | Option: Handoff the browser gate with a reproducible fixture and isolate classic worker script
- 1797301715 | allow | Dylan | test change: APY-123 | Why: Dylan approves app/tests/test_barrido.py fixture edit (llaves.get_pey faked None) that follows the #1560 router change

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
