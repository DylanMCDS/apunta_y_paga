# STATE

Phase: execution
Updated: 1797199080
AVAILABLE: (84; last 12) ... APY-109 APY-110 APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-020 
CLAIMED: APY-035 APY-036 APY-037 
BLOCKED: -
REVIEW: APY-034 
INTEGRATED: (31; last 12) ... APY-021 APY-022 APY-023 APY-024 APY-026 APY-027 APY-028 APY-029 APY-030 APY-031 APY-032 APY-033 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-034 | REVIEW | Dylan-cc5 | until 1797213382
APY-035 | CLAIMED | Dylan-cc | until 1797201780
APY-036 | CLAIMED | Dylan-cx | until 1797201577
APY-037 | CLAIMED | Dylan-cc5 | until 1797201678

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1796761932 | plan | Dylan/Dylan | tasks added: APY-034 APY-035 APY-036 APY-037 APY-038 APY-039 APY-040 APY-041 APY-042 APY-043 APY-044 APY-045 APY-046 APY-047 APY-048 APY-049 APY
- 1797042902 | APY-034 | Not pushed: local commit b701b327 wrongly contains apunta.db | Why: git reset/rm --cached denied by sandbox, cannot unstage; will not push a db file
- 1797198373 | deadline lease/APY-034/1797045607 | REQUIRES_RECOVERY | Claim kept; read the summary and use release --expired --read-summary. No work is deleted.
- 1797198974 | extend APY-036 | Dylan-cx | +app/routers/cobros.py | Why: Encode the returned CoDi qrString with the existing qrcode dependency and add a renderable QR matrix to the
- 1797199080 | APY-035 | v2 enums in app/schemas/v2.py (test_contract pins v1); participante lowercase | Why: existing tests pin both

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
