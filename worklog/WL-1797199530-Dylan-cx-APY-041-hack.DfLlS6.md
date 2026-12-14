# worklog/WL-1797199530-Dylan-cx-APY-041-hack.DfLlS6.md · APY-041

## Live summary
- Done: APY-041 remains AVAILABLE with commit 4d136c7c pushed, RED_OK, seven letrero tests green, and both PDF faces decoded. Reviewed APY-039 at 122332d6 and recorded the rejection.
- Decision: Keep revocation fail-closed until APY-047 provides staff authentication. A2 keeps both faces and the 20 cm marker on one foldable print.
- Why: The public join token cannot authorize staff rotation. Critical pace calls for a fresh session.
- Failing: APY-041 live revocation returns HTTP 503 until staff identity is wired. APY-039 lets invalid free amounts disappear on submit. Its full smoke reported seven failures with live adapters selected.
- Commands: APY-041 earlier: uak red, q uv run pytest -q app/tests/test_letreros_v2.py app/tests/test_letreros.py, Ruff, pdftoppm and OpenCV. APY-039 this session: task Verify, affected smoke, full smoke, Chromium reproduction, uak review --verdict reject.
- Next: Start with uak next. After APY-047 supplies require_staff and authenticated negocio_id, APY-041 owner can wire the owner/manager role, merge upstream, verify login-to-revocation and ship.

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
