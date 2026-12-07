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


@pytest.fixture
def demo_database(tmp_path, monkeypatch):
    from sqlmodel import create_engine

    from app import db, main
    from app.config import get_settings

    # The config reload test above leaves stale cached copies in db and main: clear every one.
    caches = {get_settings, db.get_settings, main.get_settings}
    url = f"sqlite:///{tmp_path / 'demo_boot.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("SEED_DEMO", "1")
    for cache in caches:
        cache.cache_clear()
    yield create_engine(url)
    for cache in caches:
        cache.cache_clear()


def _boot() -> None:
    with TestClient(app):
        pass


def _open_sessions(engine):
    from sqlmodel import Session, select

    from app import db

    with Session(engine) as session:
        sesiones = session.exec(select(db.SesionT).where(db.SesionT.estado == "ABIERTA")).all()
        report = []
        for sesion in sesiones:
            mesa = session.get(db.LugarT, sesion.lugar_id)
            cargos = session.exec(select(db.CargoT).where(db.CargoT.sesion_id == sesion.id)).all()
            clientes = session.exec(
                select(db.ClienteT.nombre_opcional)
                .join(db.ParticipanteT, db.ParticipanteT.cliente_id == db.ClienteT.id)
                .where(db.ParticipanteT.sesion_id == sesion.id)
            ).all()
            total = sum(c.cantidad * c.precio_unitario_congelado for c in cargos)
            report.append((mesa.nombre, sorted(clientes), total))
        return report


def test_boot_with_seed_demo_has_open_mesa4_bill_of_18400(demo_database):
    _boot()
    assert _open_sessions(demo_database) == [("Mesa 4", ["Ana", "Luis"], 18400)]


def test_second_boot_does_not_duplicate_demo_session(demo_database):
    _boot()
    _boot()
    assert _open_sessions(demo_database) == [("Mesa 4", ["Ana", "Luis"], 18400)]


def test_empty_flags_from_env_example_load_as_false(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import Settings

    monkeypatch.setenv("DEMO_MODE", "")
    monkeypatch.setenv("SEED_DEMO", "")
    settings = Settings(_env_file=None)
    assert (settings.demo_mode, settings.seed_demo) == (False, False)
