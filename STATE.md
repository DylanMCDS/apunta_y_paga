# STATE

Phase: execution
Updated: 1797234571
AVAILABLE: (66; last 12) ... APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-020 APY-041 APY-053 
CLAIMED: APY-057 APY-065 
BLOCKED: -
REVIEW: APY-038 APY-040 APY-046 APY-048 APY-050 APY-052 APY-054 APY-058 APY-062 APY-063 
INTEGRATED: (43; last 12) ... APY-034 APY-035 APY-036 APY-037 APY-039 APY-042 APY-043 APY-047 APY-056 APY-061 APY-121 APY-122 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-038 | REVIEW | Dylan-cc | until 1797248950
APY-040 | REVIEW | fer-1 | until 1797232976
APY-046 | REVIEW | fer-2 | until 1797233143
APY-048 | REVIEW | Dylan-h2 | until 1797246586
APY-050 | REVIEW | Dylan-h2 | until 1797246572
APY-052 | REVIEW | Dylan-cc | until 1797248957
APY-054 | REVIEW | Dylan-cc | until 1797246610
APY-057 | CLAIMED | Dylan-h2 | until 1797237267
APY-058 | REVIEW | Dylan-cc5 | until 1797248954
APY-062 | REVIEW | Dylan-cc5 | until 1797248946
APY-063 | REVIEW | Dylan-h1 | until 1797247052
APY-065 | CLAIMED | Dylan-h1 | until 1797235349

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797229487 | APY-062 | OpenAI whisper as the only STT provider | Why: unsupported providers return None -> AINotConfigured
- 1797229610 | APY-063 | re-review requested for ruff-only change fda0de4 | Why: approval was on d6de761
- 1797229745 | APY-053 | Approved within published APY-048 Paths; production wiring follows human decision #806. | Why: ARCO preserves in-flight reconciliation references and purge
- 1797229975 | APY-058 | cobros.py live wiring left to follow-up (Dylan #869) | Why: outside Paths
- 1797232193 | APY-057 | fresh session builds it: tests first in web/src/features/asignacion, then uak red | Why: UI task needs a full session (shots, design-critic); pace conserve

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
