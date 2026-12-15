# STATE

Phase: execution
Updated: 1797325706
AVAILABLE: (42; last 12) ... APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-130 APY-134 APY-020 
CLAIMED: APY-067 APY-069 APY-072 APY-079 APY-088 
BLOCKED: -
REVIEW: APY-074 APY-076 APY-077 APY-078 APY-083 APY-123 
INTEGRATED: (82; last 12) ... APY-122 APY-124 APY-125 APY-127 APY-128 APY-129 APY-131 APY-132 APY-133 APY-135 APY-136 APY-137 
CANCELLED: APY-025 APY-126 

Claims (first 24; status --task ID shows detail):
APY-067 | CLAIMED | Dylan-cx | until 1797302694 (EXPIRED: release --expired --read-summary TOKEN)
APY-069 | CLAIMED | fer-1 | until 1797286649 (EXPIRED: release --expired --read-summary TOKEN)
APY-072 | CLAIMED | Dylan-cc | until 1797328349
APY-074 | REVIEW | fer-2 | until 1797295998
APY-076 | REVIEW | Dylan-h1 | until 1797340087
APY-077 | REVIEW | fer-1 | until 1797308609
APY-078 | REVIEW | fer-1 | until 1797308586
APY-079 | CLAIMED | fer-2 | until 1797285428 (EXPIRED: release --expired --read-summary TOKEN)
APY-083 | REVIEW | fer-1 | until 1797308589
APY-088 | CLAIMED | Dylan-cc5 | until 1797328391
APY-123 | REVIEW | Dylan-cc | until 1797340053

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797323475 | APY-072 | queue offline only when navigator.onLine is false; online network errors keep old retry behavior | Why: existing test reuses key on network failure; must n
- 1797323510 | APY-076 | needs Paths amend for Mesa.test.tsx and Mesa.privacidad.test.tsx | Why: order-based fetch mocks lose a reply to the participantes slot GET
- 1797323604 | APY-088 | cart in-memory per (sesion,participante); prices always from catalog; enviar reuses pedidos.crear | Why: no db.py change allowed in Paths
- 1797323684 | APY-088 | tab id pedir (not menu): built-in read-only Menú tab lives in MesaPage.tsx outside my Paths; cart GET returns negocio_id for /negocios/{id}/menu | Why: ca
- 1797325668 | allow | Dylan | test change: APY-076 | Why: #1735: Mesa.test.tsx / Mesa.privacidad.test.tsx mocks become URL-aware (participantes slot GET steals call-order replies)

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
