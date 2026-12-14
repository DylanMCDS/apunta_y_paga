# STATE

Phase: execution
Updated: 1797253649
AVAILABLE: (65; last 12) ... APY-115 APY-116 APY-117 APY-118 APY-119 APY-123 APY-124 APY-125 APY-020 APY-053 APY-057 APY-083 
CLAIMED: APY-041 APY-045 
BLOCKED: -
REVIEW: APY-038 APY-046 APY-048 APY-049 APY-050 APY-054 APY-075 APY-084 
INTEGRATED: (49; last 12) ... APY-042 APY-043 APY-047 APY-052 APY-056 APY-058 APY-061 APY-062 APY-063 APY-065 APY-121 APY-122 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-038 | REVIEW | Dylan-cc | until 1797267905
APY-041 | CLAIMED | Dylan-cx | until 1797256344
APY-045 | CLAIMED | Dylan-cc | until 1797256273
APY-046 | REVIEW | fer-2 | until 1797233143
APY-048 | REVIEW | Dylan-h2 | until 1797268000
APY-049 | REVIEW | Dylan-h1 | until 1797267993
APY-050 | REVIEW | Dylan-h2 | until 1797268034
APY-054 | REVIEW | Dylan-cc | until 1797267909
APY-075 | REVIEW | Dylan-h1 | until 1797267997
APY-084 | REVIEW | Dylan-cc5 | until 1797267966

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797251659 | extend APY-041 | Dylan-cx | +app/tests/test_letreros.py | Why: Use an authenticated fixture for existing print tests when the PDF is scoped to staff and their busine
- 1797251715 | APY-041 | Use APY-047 manager guard and principal business ID on sign routes. | Why: PDFs contain Wi-Fi credentials and active replacement tokens.
- 1797253486 | allow | Dylan | test change: APY-041 | Why: APY-047 staff auth returns 401 instead of the temporary 503; PDF fixtures need staff login (msg #1080)
- 1797253573 | APY-045 | pey statements marked unverified, web read denied; recommend keep model A | Why: no invented facts
- 1797253644 | APY-041 | Use APY-047 owner and manager roles for both sign operations. | Why: Printed signs contain active tokens and optional Wi-Fi credentials.

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
