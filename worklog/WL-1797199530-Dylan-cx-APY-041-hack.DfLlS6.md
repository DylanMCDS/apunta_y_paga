# worklog/WL-1797199530-Dylan-cx-APY-041-hack.DfLlS6.md · APY-041

## Live summary
- Done: Pushed 4d136c7c. PDF prints one A2 tent card per table, both faces with full-size ArUco, join QR and optional Wi-Fi QR. Atomic token rotation revokes the old URL and preserves the marker; integration tests inject the staff business. RED_OK for the three named tests. Verify: seven tests passed; Ruff and git diff --check passed; OpenCV decoded both A2 faces (ArUco and both QRs) after rasterizing and cropping the QR regions.
- Decision: Keep the APY-041 revocation handler fail-closed until APY-047 supplies the staff business. Use A2 to keep both halves and the 20 cm marker in one foldable print.
- Why: The join token is printed on every table and does not authorize rotation. There is no staff identity provider in main yet.
- Failing: Live invocation returns HTTP 503 Autenticación del personal no disponible. The test exercises success only with an injected staff business.
- Commands: uak red APY-041; q uv run pytest -q app/tests/test_letreros_v2.py app/tests/test_letreros.py; q uv run ruff check app/services/letreros.py app/routers/letreros.py app/tests/test_letreros_v2.py; pdftoppm and OpenCV; git push
- Next: After APY-047 exposes require_staff and authenticated negocio_id, wire get_sign_business_id to the staff owner/manager role, verify the real login-to-revocation flow, rerun Verify and smoke, then open PR and done.

## History
- 1797199530 | CLAIMED | Dylan-cx | claim; next: write the tests, `uak red APY-041`, then extend the PDF.; lessons shown #2 | Harness: codex | Model: codex-default
- 1797199826 | BLOCKED | Dylan-cx | POST /negocio/letreros/{qr_token}/revocar returns 503 Autenticación del personal no disponible until APY-047 provides the authenticated business and role. | Harness: codex | Model: codex-default
- 1797199829 | BLOCKED | Dylan-cx | checkpoint; next: After APY-047 exposes require_staff and authenticated negocio_id, wire get_sign_business_id to the staff owner/manager role, verify the real login-to-revocation flow, rerun Verify and smoke, then open PR and done. | Harness: codex | Model: codex-default
- 1797199835 | BLOCKED | Dylan-cx | handoff; next: After APY-047 exposes require_staff and authenticated negocio_id, wire get_sign_business_id to the staff owner/manager role, verify the real login-to-revocation flow, rerun Verify and smoke, then open PR and done. | Harness: codex | Model: codex-default
- 1797199845 | AVAILABLE | Dylan-cx | release; claim released by Dylan-cx; reason: -; summary kept | Harness: codex | Model: codex-default
