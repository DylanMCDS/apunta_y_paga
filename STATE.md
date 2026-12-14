# STATE

Phase: execution
Updated: 1797247572
AVAILABLE: (65; last 12) ... APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-123 APY-020 APY-041 APY-053 APY-057 
CLAIMED: APY-075 APY-084 
BLOCKED: -
REVIEW: APY-038 APY-046 APY-048 APY-049 APY-050 APY-052 APY-054 APY-062 
INTEGRATED: (47; last 12) ... APY-039 APY-040 APY-042 APY-043 APY-047 APY-056 APY-058 APY-061 APY-063 APY-065 APY-121 APY-122 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-038 | REVIEW | Dylan-cc | until 1797260924
APY-046 | REVIEW | fer-2 | until 1797233143
APY-048 | REVIEW | Dylan-h2 | until 1797260935
APY-049 | REVIEW | Dylan-h1 | until 1797261451
APY-050 | REVIEW | Dylan-h2 | until 1797260931
APY-052 | REVIEW | Dylan-cc | until 1797260928
APY-054 | REVIEW | Dylan-cc | until 1797260939
APY-062 | REVIEW | Dylan-cc5 | until 1797261079
APY-075 | CLAIMED | Dylan-h1 | until 1797250272
APY-084 | CLAIMED | Dylan-cc5 | until 1797249403

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797244130 | APY-049 | patch mesa.join from participantes.py | Why: mesa.py outside Paths, task in REVIEW
- 1797244157 | APY-038 | get_staff fail closed, wiring is follow-up | Why: Dylan #804/#1008
- 1797246696 | APY-084 | base64 JSON upload (no python-multipart dep); sync processing; table EscaneoT in services/escaneo | Why: pyproject not in Paths
- 1797246741 | APY-049 | port.py finding needs Paths amend | Why: port.py outside Paths, held by APY-046
- 1797247572 | APY-075 | PIN gate exposed via /auth/personal/pin-requerido + signed apy_pin_ok cookie; cobros router wiring is outside Paths | Why: cobros.py not in Paths

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
