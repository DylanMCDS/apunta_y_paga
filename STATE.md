# STATE

Phase: execution
Updated: 1797266845
AVAILABLE: (61; last 12) ... APY-115 APY-116 APY-117 APY-118 APY-119 APY-123 APY-124 APY-125 APY-020 APY-057 APY-083 APY-126 
CLAIMED: -
BLOCKED: -
REVIEW: APY-038 APY-046 APY-049 APY-051 APY-054 APY-055 APY-059 APY-075 APY-084 APY-128 
INTEGRATED: (56; last 12) ... APY-052 APY-053 APY-056 APY-058 APY-060 APY-061 APY-062 APY-063 APY-065 APY-121 APY-122 APY-127 
CANCELLED: APY-025 

Claims (first 24; status --task ID shows detail):
APY-038 | REVIEW | Dylan-cc | until 1797279791
APY-046 | REVIEW | fer-2 | until 1797233143
APY-049 | REVIEW | Dylan-h1 | until 1797280231
APY-051 | REVIEW | sebastian-1 | until 1797271424
APY-054 | REVIEW | Dylan-cc | until 1797279794
APY-055 | REVIEW | Dylan-cc5 | until 1797279559
APY-059 | REVIEW | Dylan-cx | until 1797281218
APY-075 | REVIEW | Dylan-h1 | until 1797281159
APY-084 | REVIEW | Dylan-cc5 | until 1797279550
APY-128 | REVIEW | Dylan-h2 | until 1797281245

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1797264549 | extend APY-128 | Dylan-h2 | +app/services/reconcile.py | Why: reconcile() needs an optional negocio_id filter so the route can scope by staff principal
- 1797264858 | APY-059 | Scope preferences to the signed owner cookie even with STAFF_AUTH disabled. Keep flat HTTP alert fields mapped to config_json.alertas, and serialize SQLite
- 1797265223 | APY-059 | Under #1201, return only the new negocio_id at 201 without issuing a session, use 409 for an occupied active phone and 422 for invalid registration. Notifi
- 1797266154 | APY-128 | wait for Codex review | Why: cross-review rule
- 1797266428 | APY-059 | Self-service registration creates the business and owner atomically, returns the new business ID, and leaves session creation to staff login. Public rollou

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
