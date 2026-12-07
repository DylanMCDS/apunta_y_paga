# STATE

Phase: execution
Updated: 1796666004
AVAILABLE: APY-020 APY-021 APY-025 APY-026 APY-012 APY-018 
CLAIMED: APY-011 APY-013 APY-014 APY-022 
BLOCKED: -
REVIEW: APY-010 
INTEGRATED: APY-001 APY-002 APY-003 APY-004 APY-005 APY-006 APY-007 APY-008 APY-009 APY-015 APY-016 APY-017 APY-019 APY-023 APY-024 
CANCELLED: -

Claims (first 24; status --task ID shows detail):
APY-010 | REVIEW | Dylan-cc5 | until 1796679519
APY-011 | CLAIMED | Dylan-cc | until 1796667802
APY-013 | CLAIMED | Dylan-cc5 | until 1796667834
APY-014 | CLAIMED | Dylan-cx2 | until 1796668704
APY-022 | CLAIMED | David | until 1796624860 (EXPIRED: release --expired --read-summary TOKEN)

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1796665193 | APY-012 | Use APY-002 WsEvent as published and dispatch onto the server event loop from the sync endpoint after confirm_order commits. | Why: The existing hub uses a
- 1796665500 | APY-012 | Use the locked PageLayout flow and real seeded products from GET /api/sesiones/{id}/catalogo. Expose a web API alias for POST /api/sesiones/{id}/cargos whi
- 1796665678 | APY-012 | Keep the claim for the catalog-local desktop design fix. Continue against the published dotted WsEvent name and verify both sessions with the real customer
- 1796665862 | APY-012 | Scoped the desktop width and row-size changes to the catalog. Opened a draft PR while the customer live-update acceptance check is pending. | Why: The desi
- 1796665919 | APY-026 | follow-up of APY-001 by Dylan-cc5: SPA fallback in app/main.py so client routes (mapa, Cobrar, /negocio, /l/…) serve index.html on the production StaticF

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
