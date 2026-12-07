import importlib

import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok() -> None:
    assert TestClient(app).get("/api/health").json() == {"status": "ok"}


def test_config_never_exposes_pey_key_to_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PEY_API_KEY", "sk_test_secret_value")
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", "whsec_secret_value")
    monkeypatch.setenv("WHATSAPP_TOKEN", "wa_test_secret_value")
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "wa_app_secret_value")
    from app import config

    importlib.reload(config)
    client = TestClient(app)
    for path in ("/api/health", "/openapi.json"):
        body = client.get(path).text
        assert "sk_test_secret_value" not in body
        assert "whsec_secret_value" not in body
        assert "wa_test_secret_value" not in body
        assert "wa_app_secret_value" not in body
    settings = config.get_settings()
    assert settings.pey_api_key == "sk_test_secret_value"
    assert settings.whatsapp_token == "wa_test_secret_value"
    assert "sk_test_secret_value" not in repr(settings)
    assert "wa_test_secret_value" not in repr(settings)
