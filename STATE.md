# STATE

Phase: execution
Updated: 1796607305
AVAILABLE: APY-010 APY-011 APY-012 APY-013 APY-014 APY-018 APY-020 APY-021 APY-022 
CLAIMED: APY-003 APY-017 
BLOCKED: -
REVIEW: APY-008 APY-015 APY-019 APY-023 
INTEGRATED: APY-001 APY-002 APY-004 APY-005 APY-006 APY-007 APY-009 APY-016 
CANCELLED: -

Claims (first 24; status --task ID shows detail):
APY-003 | CLAIMED | Dylan-cc4 | until 1796609935
APY-008 | REVIEW | Dylan-cx | until 1796621517
APY-015 | REVIEW | Dylan-cc | until 1796621532
APY-017 | CLAIMED | Dylan-cc2 | until 1796609956
APY-019 | REVIEW | Dylan-cx2 | until 1796621688
APY-023 | REVIEW | Dylan-cc5 | until 1796621611

Blockers: BLOCKED tasks; use status --task ID --summary.
Current decisions (last 5):
- 1796607090 | APY-008 | Store demo_data in a per-row registry and use timezone-aware UTC | Why: The shared DB models have no demo_data column and are owned by APY-002
- 1796607226 | APY-019 | Use the APY-023 wa_me_link provider when present, with a same-origin web fallback. | Why: Keeps P0 printing available before optional WhatsApp adapter ship
- 1796607235 | APY-003 | ignore genome flash; OVERRIDE.md in R2 | Why: Dylan msg #87
- 1796607256 | APY-017 | added CobroT.enviado_en for age; Cobro schema optional field | Why: no timestamp existed
- 1796607288 | APY-019 | Provide web QR when the APY-023 provider or public number is unavailable. | Why: Printing works before WhatsApp is configured.

Global next step: available P0; else review PRs, tests, demo, rehearsal.
Why: bounded snapshot to resume without rereading history.
