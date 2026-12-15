# STATE

Phase: execution
Updated: 1797365251
AVAILABLE: (20; last 12) ... APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-130 APY-020 APY-067 
CLAIMED: APY-069 APY-079 APY-095 APY-097 APY-099 APY-104 APY-106 
BLOCKED: -
REVIEW: APY-077 APY-078 APY-083 APY-086 APY-089 APY-096 APY-098 APY-105 APY-109 
INTEGRATED: (99; last 12) ... APY-124 APY-125 APY-127 APY-128 APY-129 APY-131 APY-132 APY-133 APY-134 APY-135 APY-136 APY-137 
CANCELLED: APY-025 APY-126 

Claims (first 24; status --task ID shows detail):
APY-069 | CLAIMED | fer-1 | until 1797286649 (EXPIRED: release --expired --read-summary TOKEN)
APY-077 | REVIEW | fer-1 | until 1797308609
APY-078 | REVIEW | fer-1 | until 1797308586
APY-079 | CLAIMED | fer-2 | until 1797285428 (EXPIRED: release --expired --read-summary TOKEN)
APY-083 | REVIEW | fer-1 | until 1797308589
APY-086 | REVIEW | Dylan-h1 | until 1797373191
APY-089 | REVIEW | Dylan-h2 | until 1797373181
APY-095 | CLAIMED | Dylan-h2 | until 1797361647 (EXPIRED: release --expired --read-summary TOKEN)
APY-096 | REVIEW | javis-w6 | until 1797361043
APY-097 | CLAIMED | Dylan-cc5 | until 1797361701 (EXPIRED: release --expired --read-summary TOKEN)
APY-098 | REVIEW | javis-w7 | until 1797361760
APY-099 | CLAIMED | javis-cc3 | until 1797366359
APY-104 | CLAIMED | Dylan-h1 | until 1797361502 (EXPIRED: release --expired --read-summary TOKEN)
APY-105 | REVIEW | Dylan-cc | until 1797373098
APY-106 | CLAIMED | Dylan-cc | until 1797361756 (EXPIRED: release --expired --read-summary TOKEN)
APY-109 | REVIEW | Dylan-cc5 | until 1797373166

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797358996 | APY-097 | tables CotizacionT/EvidenciaT live in services/taller.py (db.py outside Paths); charges via cobros._charge_one_ex with fixed idempotency keys | Why: db.py 
- 1797362076 | deadline lease/APY-095/1797361647 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.
- 1797362076 | deadline lease/APY-097/1797361701 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.
- 1797362076 | deadline lease/APY-104/1797361502 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.
- 1797362076 | deadline lease/APY-106/1797361756 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
