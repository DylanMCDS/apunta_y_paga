# STATE

Phase: execution
Updated: 1797199606
AVAILABLE: (81; last 12) ... APY-109 APY-110 APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-020 
CLAIMED: APY-039 APY-041 
BLOCKED: -
REVIEW: APY-034 APY-035 APY-036 APY-037 APY-038 
INTEGRATED: (31; last 12) ... APY-021 APY-022 APY-023 APY-024 APY-026 APY-027 APY-028 APY-029 APY-030 APY-031 APY-032 APY-033 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-034 | REVIEW | Dylan-cc5 | until 1797213980
APY-035 | REVIEW | Dylan-cc | until 1797213620
APY-036 | REVIEW | Dylan-cx | until 1797213920
APY-037 | REVIEW | Dylan-cc5 | until 1797213983
APY-038 | REVIEW | Dylan-cc | until 1797213912
APY-039 | CLAIMED | Dylan-cc5 | until 1797202277
APY-041 | CLAIMED | Dylan-cx | until 1797202230

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797199283 | APY-036 | Expose demo_data=true for Fake pey in mi-cobro and enlarge the QR | Why: Resolve the critic findings and make sample payments identifiable throughout
- 1797199323 | APY-037 | reference calc kept collapsed | Why: existing tests
- 1797199509 | APY-038 | STAFF_API_TOKEN env read in router, APY-047 may override get_staff | Why: no staff auth on main
- 1797199520 | APY-036 | Keep Fake pey demo tagging and the larger QR on the handed-in commit. | Why: The configured worktree loads local application settings; using a clean test d
- 1797199592 | extend APY-039 | Dylan-cc5 | +app/services/cobros.py | Why: cobros recomputes shares from sesion.modo_division; it must pass the new modes (uno_paga, monto_libre) or

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
