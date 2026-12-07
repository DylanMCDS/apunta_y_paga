# Backlog published on claims (uak plan)

Append-only; added to .uak/TASKS.md from main. Why: adding tasks never waits for a PR.
## APY-023 · WhatsApp Cloud API connection: webhook verify + signed inbound + send via Cloud API, Fake adapter for tests

- **Type:** feature
- **Priority:** P1
- **Rubric / Spec:** C4 · `IDEA.md` §4 step 1, §7 "WhatsApp Cloud API connection"; idea doc §6.1, §10, §12
- **Suggested agent:** Dylan-cc5
- **Estimate:** 3 h
- **Depends on:** APY-001, APY-002
- **Uses contract:** None
- **Paths:** app/services/whatsapp/, app/routers/whatsapp.py, app/tests/test_whatsapp.py
- **Freeze-Allowed:** no
- **Acceptance:** `app/services/whatsapp/port.py` defines a `WhatsAppPort` protocol (verify_webhook, verify_signature, handle_inbound, send_message, wa_me_link). `app/services/whatsapp/fake.py` is a Fake used by tests and by the demo when credentials are absent; it never calls Meta. `app/services/whatsapp/cloud.py` is the Cloud API adapter: it reads only `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET` from settings (already listed in read `.env.example` and read `app/config.py`) and sends via Graph API `/{phone_number_id}/messages`., The Cloud adapter is wired only when those env vars are set; with them empty the app uses the Fake and never pretends a real send succeeded., `GET /webhooks/whatsapp` implements Meta's verify handshake: when `hub.mode=subscribe` and `hub.verify_token` matches `WHATSAPP_VERIFY_TOKEN`, return `hub.challenge` as plain text; otherwise 403., `POST /webhooks/whatsapp` verifies `X-Hub-Signature-256` (HMAC-SHA256 of the raw body with `WHATSAPP_APP_SECRET`); an invalid or missing signature returns 401 and changes nothing. A valid inbound message that contains a table/session code links that WhatsApp sender's number as a verified participant of the matching open session (creates the session if needed) and can send a reply through the port (welcome + link to `/l/{qr_token}`)., No real token, app secret or phone number in any committed file. Dylan enters the Meta credentials himself once this task is done; the real adapter must then work with only those four env vars.
- **Tests:** get_webhook_verify_returns_challenge_when_token_matches, get_webhook_verify_rejects_wrong_token, post_inbound_with_valid_x_hub_signature_is_accepted, post_inbound_with_invalid_signature_returns_401_without_state_change, fake_adapter_records_and_sends_without_credentials, cloud_adapter_is_not_wired_when_env_vars_are_empty
- **Verify:** `uv run pytest -q app/tests/test_whatsapp.py`
- **Next step:** write `app/tests/test_whatsapp.py` with the 6 names, then the port and Fake, then the router; keep Cloud API calls behind the adapter.
