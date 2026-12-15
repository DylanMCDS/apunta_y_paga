# STATE

Phase: execution
Updated: 1797345816
AVAILABLE: (25; last 12) ... APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-130 APY-020 APY-067 
CLAIMED: APY-069 APY-079 APY-089 APY-096 APY-104 APY-105 
BLOCKED: -
REVIEW: APY-077 APY-078 APY-083 APY-086 APY-090 APY-093 APY-109 
INTEGRATED: (97; last 12) ... APY-124 APY-125 APY-127 APY-128 APY-129 APY-131 APY-132 APY-133 APY-134 APY-135 APY-136 APY-137 
CANCELLED: APY-025 APY-126 

Claims (first 24; status --task ID shows detail):
APY-069 | CLAIMED | fer-1 | until 1797286649 (EXPIRED: release --expired --read-summary TOKEN)
APY-077 | REVIEW | fer-1 | until 1797308609
APY-078 | REVIEW | fer-1 | until 1797308586
APY-079 | CLAIMED | fer-2 | until 1797285428 (EXPIRED: release --expired --read-summary TOKEN)
APY-083 | REVIEW | fer-1 | until 1797308589
APY-086 | REVIEW | Dylan-h1 | until 1797359604
APY-089 | CLAIMED | Dylan-h2 | until 1797348511
APY-090 | REVIEW | javis-w4 | until 1797357961
APY-093 | REVIEW | javis-w5 | until 1797359179
APY-096 | CLAIMED | javis-w6 | until 1797348307
APY-104 | CLAIMED | Dylan-h1 | until 1797347984
APY-105 | CLAIMED | Dylan-cc | until 1797348237
APY-109 | REVIEW | Dylan-cc5 | until 1797360189

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797344629 | APY-105 | audio via MediaRecorder base64 to /comandas/voz; confirm posts lineas to /sesiones/ID/cargos | Why: matches APY-085 API and cargos router
- 1797345267 | APY-104 | in-memory cart per (sesion,participante) | Why: no table in Paths
- 1797345306 | APY-105 | round-2 design-critic on 09c27b3 running | Why: critic round1 P1s
- 1797345532 | APY-105 | keep claim; uak done refused: APY-085 still REVIEW | Why: dependency not INTEGRATED
- 1797345799 | APY-089 | list from /pedidos?estado=ACEPTADO and EN_PREPARACION, buttons preparar/entregar | Why: backend returns no items yet; component treats items/nota as option

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
