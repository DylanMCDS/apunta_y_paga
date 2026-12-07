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


@pytest.fixture
def spa_client(tmp_path):
    from fastapi import FastAPI

    from app.main import mount_web

    (tmp_path / "index.html").write_text("<div id=root>spa</div>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    web = FastAPI()

    @web.get("/api/health")
    def _health() -> dict[str, str]:
        return {"status": "ok"}

    mount_web(web, tmp_path)
    return TestClient(web)


@pytest.mark.parametrize("path", ["/", "/negocio", "/cobrar", "/mapa", "/l/tok_abc123"])
def test_spa_client_routes_serve_index_html(spa_client, path: str) -> None:
    response = spa_client.get(path)
    assert response.status_code == 200
    assert "spa" in response.text


def test_spa_fallback_keeps_404_for_unknown_api_paths(spa_client) -> None:
    assert spa_client.get("/api/health").json() == {"status": "ok"}
    assert spa_client.get("/api/nope").status_code == 404


def test_spa_fallback_serves_real_assets_and_404s_missing_ones(spa_client) -> None:
    assert spa_client.get("/assets/app.js").text == "console.log(1)"
    assert spa_client.get("/assets/missing.js").status_code == 404
