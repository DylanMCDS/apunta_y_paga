# STATE

Phase: execution
Updated: 1797200062
AVAILABLE: (81; last 12) ... APY-110 APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-020 APY-041 
CLAIMED: APY-042 
BLOCKED: -
REVIEW: APY-038 APY-039 
INTEGRATED: (35; last 12) ... APY-026 APY-027 APY-028 APY-029 APY-030 APY-031 APY-032 APY-033 APY-034 APY-035 APY-036 APY-037 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-038 | REVIEW | Dylan-cc | until 1797214098
APY-039 | REVIEW | Dylan-cc5 | until 1797214368
APY-042 | CLAIMED | Dylan-cc5 | until 1797202665

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797199520 | APY-036 | Keep Fake pey demo tagging and the larger QR on the handed-in commit. | Why: The configured worktree loads local application settings; using a clean test d
- 1797199592 | extend APY-039 | Dylan-cc5 | +app/services/cobros.py | Why: cobros recomputes shares from sesion.modo_division; it must pass the new modes (uno_paga, monto_libre) or
- 1797199695 | APY-038 | fail closed until APY-047; no env token | Why: no staff identity exists on main
- 1797199829 | APY-041 | Keep the APY-041 revocation handler fail-closed until APY-047 supplies the staff business. Use A2 to keep both halves and the 20 cm marker in one foldable 
- 1797199869 | APY-039 | modo_division stores uno_paga:ID / monto_libre:ID=CENTS; extended claim to services/cobros.py | Why: charge must equal bill

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
