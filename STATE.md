# STATE

Phase: execution
Updated: 1797219423
AVAILABLE: (70; last 12) ... APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-122 APY-020 APY-041 APY-053 
CLAIMED: -
BLOCKED: -
REVIEW: APY-038 APY-040 APY-042 APY-043 APY-046 APY-047 APY-048 APY-050 APY-054 APY-058 APY-061 APY-062 APY-063 
INTEGRATED: (38; last 12) ... APY-029 APY-030 APY-031 APY-032 APY-033 APY-034 APY-035 APY-036 APY-037 APY-039 APY-056 APY-121 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-038 | REVIEW | Dylan-cc | until 1797233626
APY-040 | REVIEW | fer-1 | until 1797232976
APY-042 | REVIEW | Dylan-cc5 | until 1797233733
APY-043 | REVIEW | Dylan-h1 | until 1797233583
APY-046 | REVIEW | fer-2 | until 1797233143
APY-047 | REVIEW | Dylan-h2 | until 1797233590
APY-048 | REVIEW | Dylan-h2 | until 1797233599
APY-050 | REVIEW | Dylan-h2 | until 1797233601
APY-054 | REVIEW | Dylan-cc | until 1797232361
APY-058 | REVIEW | Dylan-cc5 | until 1797233807
APY-061 | REVIEW | Dylan-h1 | until 1797233722
APY-062 | REVIEW | Dylan-cc5 | until 1797233736
APY-063 | REVIEW | Dylan-h1 | until 1797232237

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797218600 | extend APY-046 | fer-2 | +app/tests/test_whatsapp.py#set_env | Why: PUBLIC_BASE_URL for the join test; human allowed (msg #752)
- 1797218743 | APY-046 | smoke red is pre-existing ruff F841 in test_mi_parte.py (main), left alone: outside Paths | Why: scope
- 1797219153 | APY-122 | follow-up of APY-056 by Dylan: Fix red smoke on main: rename unused 'fake' to '_fake' in app/tests/test_mi_parte.py:75-138 (ruff RUF059/F841 x6) | Why: sam
- 1797219322 | APY-061 | staff_id dependency is the identity seam, no auth wiring (human #784) | Why: reject #764 minus auth
- 1797219404 | APY-058 | llaves.get_pey added; cobros.py wiring not done | Why: cobros.py outside Paths

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
