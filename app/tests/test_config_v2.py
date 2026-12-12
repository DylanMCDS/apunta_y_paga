from app.config import Settings

NEW_STR = [
    "public_base_url", "session_secret", "encryption_key", "anthropic_api_key",
    "stt_provider", "stt_api_key", "sms_provider", "sms_api_key", "sms_sender",
    "captcha_secret", "captcha_site_key", "pac_provider", "pac_user",
    "pac_password", "smtp_url", "redis_url", "whatsapp_otp_template",
]
SECRETS = [
    "session_secret", "encryption_key", "anthropic_api_key", "stt_api_key",
    "sms_api_key", "captcha_secret", "pac_password", "smtp_url", "redis_url",
]


def _clean(monkeypatch):
    for n in NEW_STR + ["staff_auth"]:
        monkeypatch.delenv(n.upper(), raising=False)


def test_new_settings_default_to_empty(monkeypatch):
    _clean(monkeypatch)
    s = Settings(_env_file=None)
    for n in NEW_STR:
        assert getattr(s, n) == "", n
    assert s.staff_auth is False


def test_repr_never_prints_new_secrets(monkeypatch):
    _clean(monkeypatch)
    values = dict((n, "VALUE-" + n) for n in SECRETS)
    s = Settings(_env_file=None, **values)
    for text in (repr(s), str(s)):
        for n in SECRETS:
            assert "VALUE-" + n not in text


def test_public_base_url_is_read_from_env(monkeypatch):
    _clean(monkeypatch)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://demo.example.com")
    monkeypatch.setenv("STAFF_AUTH", "true")
    s = Settings(_env_file=None)
    assert s.public_base_url == "https://demo.example.com"
    assert s.staff_auth is True
