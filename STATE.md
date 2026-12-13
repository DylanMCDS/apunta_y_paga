# STATE

Phase: execution
Updated: 1797201936
AVAILABLE: (74; last 12) ... APY-110 APY-111 APY-112 APY-113 APY-114 APY-115 APY-116 APY-117 APY-118 APY-119 APY-020 APY-041 
CLAIMED: APY-050 APY-063 
BLOCKED: APY-053 
REVIEW: APY-038 APY-039 APY-042 APY-043 APY-047 APY-056 APY-061 APY-121 
INTEGRATED: (35; last 12) ... APY-026 APY-027 APY-028 APY-029 APY-030 APY-031 APY-032 APY-033 APY-034 APY-035 APY-036 APY-037 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-038 | REVIEW | Dylan-cc | until 1797215678
APY-039 | REVIEW | Dylan-cc5 | until 1797216311
APY-042 | REVIEW | Dylan-cc5 | until 1797216106
APY-043 | REVIEW | Dylan-h1 | until 1797216320
APY-047 | REVIEW | Dylan-h2 | until 1797216285
APY-050 | CLAIMED | Dylan-h2 | until 1797204560
APY-053 | BLOCKED | Dylan-cx | until 1797204636
APY-056 | REVIEW | Dylan-h2 | until 1797216288
APY-061 | REVIEW | Dylan-h1 | until 1797216323
APY-063 | CLAIMED | Dylan-h1 | until 1797204600
APY-121 | REVIEW | Dylan-cc | until 1797216269

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797201816 | APY-056 | lazy import mi_parte in ledger | Why: circular import
- 1797201823 | APY-053 | Use cuenta.previa for positive shares and preserve pending positive cobros and the prior fallback for sessions without item totals. | Why: The normal pey c
- 1797201897 | APY-063 | fresh session resumes | Why: context long after APY-043 handoff
- 1797201911 | APY-039 | logic-only fix; no push possible | Why: git push is denied (requires approval) in this headless session
- 1797201936 | APY-053 | Retain refusal when a provider charge may still be payable. Wait for the staff, cancellation and shared creation contracts. | Why: Existing auth is uninteg

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
