# worklog/WL-1797199530-Dylan-cx-APY-041-hack.DfLlS6.md · APY-041

## Live summary
- Done: Wired both routes to staff auth and scoped PDF reads; updated authorized fixtures.
- Decision: Use APY-047 owner and manager roles for both sign operations.
- Why: Printed signs contain active tokens and optional Wi-Fi credentials.
- Failing: Prior recorded red: anonymous revoke returned 503. Verify running.
- Commands: git diff --check passed; APY-041 impact notice found no live consumers.
- Next: Review Verify output, run affected smoke, then commit, push and hand in to Claude.

## History
- 1797199530 | CLAIMED | Dylan-cx | claim; next: write the tests, `uak red APY-041`, then extend the PDF.; lessons shown #2 | Harness: codex | Model: codex-default
- 1797199826 | BLOCKED | Dylan-cx | POST /negocio/letreros/{qr_token}/revocar returns 503 Autenticación del personal no disponible until APY-047 provides the authenticated business and role. | Harness: codex | Model: codex-default
- 1797199829 | BLOCKED | Dylan-cx | checkpoint; next: After APY-047 exposes require_staff and authenticated negocio_id, wire get_sign_business_id to the staff owner/manager role, verify the real login-to-revocation flow, rerun Verify and smoke, then open PR and done. | Harness: codex | Model: codex-default
- 1797199835 | BLOCKED | Dylan-cx | handoff; next: After APY-047 exposes require_staff and authenticated negocio_id, wire get_sign_business_id to the staff owner/manager role, verify the real login-to-revocation flow, rerun Verify and smoke, then open PR and done. | Harness: codex | Model: codex-default
- 1797199845 | AVAILABLE | Dylan-cx | release; claim released by Dylan-cx; reason: -; summary kept | Harness: codex | Model: codex-default
- 1797200083 | AVAILABLE | Dylan-cx | checkpoint; next: Start with uak next. After APY-047 supplies require_staff and authenticated negocio_id, APY-041 owner can wire the owner/manager role, merge upstream, verify login-to-revocation and ship. | Harness: codex | Model: codex-default
- 1797200086 | AVAILABLE | Dylan-cx | handoff; next: Start with uak next. After APY-047 supplies require_staff and authenticated negocio_id, APY-041 owner can wire the owner/manager role, merge upstream, verify login-to-revocation and ship. | Harness: codex | Model: codex-default
- 1797251613 | CLAIMED | Dylan-cx | claim; next: Start with uak next. After APY-047 supplies require_staff and authenticated negocio_id, APY-041 owner can wire the owner/manager role, merge upstream, verify login-to-revocation and ship.; lessons shown #2 | Harness: codex | Model: codex-default
- 1797251659 | CLAIMED | Dylan-cx | Paths extended: +app/tests/test_letreros.py · why: Use an authenticated fixture for existing print tests when the PDF is scoped to staff and their business | Harness: codex | Model: codex-default
- 1797251715 | CLAIMED | Dylan-cx | checkpoint; next: Wire both routes and scoped query; verify new cases and hand off if allow --tests has not landed. | Harness: codex | Model: codex-default
- 1797253559 | CLAIMED | Dylan-cx | heartbeat; lease until 1797256259 | Harness: codex | Model: codex-default
- 1797253644 | CLAIMED | Dylan-cx | checkpoint; next: Review Verify output, run affected smoke, then commit, push and hand in to Claude. | Harness: codex | Model: codex-default
