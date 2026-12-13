# STATE

Phase: execution
Updated: 1797199283
AVAILABLE: (83; last 12) ... APY-109 APY-110 APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-020 
CLAIMED: APY-036 APY-037 APY-038 
BLOCKED: -
REVIEW: APY-034 APY-035 
INTEGRATED: (31; last 12) ... APY-021 APY-022 APY-023 APY-024 APY-026 APY-027 APY-028 APY-029 APY-030 APY-031 APY-032 APY-033 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-034 | REVIEW | Dylan-cc5 | until 1797213382
APY-035 | REVIEW | Dylan-cc | until 1797213620
APY-036 | CLAIMED | Dylan-cx | until 1797201983
APY-037 | CLAIMED | Dylan-cc5 | until 1797201864
APY-038 | CLAIMED | Dylan-cc | until 1797201979

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797199164 | APY-037 | kept old equal-split calc under real Cuenta flow in Dividir tab | Why: existing Mesa.test asserts parte/personas testids; tests cannot be edited
- 1797199185 | APY-036 | Use the existing backend encoder and existing UI primitives | Why: No third-party request or new dependency; additive contract communicated in #576
- 1797199195 | extend APY-036 | Dylan-cx | +app/routers/ticket.py | Why: Label Fake pey values in the payment screen before QR reissue succeeds, including pending and refused state
- 1797199279 | APY-038 | get_staff dependency returns False until APY-047 overrides it | Why: no staff auth exists yet
- 1797199283 | APY-036 | Expose demo_data=true for Fake pey in mi-cobro and enlarge the QR | Why: Resolve the critic findings and make sample payments identifiable throughout

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
