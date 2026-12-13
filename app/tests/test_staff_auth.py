import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from app import db
from app.config import get_settings
from app.main import app
from app.routers.mesa import get_session
from app.services import staff_auth

PIN = "4821"
DUENO = "5500000001"
OPERADOR = "5500000002"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret-not-real")
    monkeypatch.setenv("STAFF_AUTH", "1")
    get_settings.cache_clear()
    staff_auth.reset_rate_limits()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    db.init_db(engine)
    with Session(engine) as session:
        session.add(db.NegocioT(id=1, nombre="El Fogón", giro="taquería"))
        session.flush()
        session.add_all(
            [
                db.PersonalT(
                    negocio_id=1,
                    nombre="Dueña",
                    telefono=DUENO,
                    rol="dueño",
                    pin_hash=staff_auth.hash_pin(PIN),
                ),
                db.PersonalT(
                    negocio_id=1,
                    nombre="Op",
                    telefono=OPERADOR,
                    rol="operador",
                    pin_hash=staff_auth.hash_pin(PIN),
                ),
            ]
        )
        session.commit()

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        yield TestClient(app)
    finally:
        del app.dependency_overrides[get_session]
        engine.dispose()
        get_settings.cache_clear()


def login(http, telefono=DUENO, pin=PIN):
    return http.post("/auth/personal/login", json={"telefono": telefono, "pin": pin})


def test_login_with_valid_pin_sets_cookie(client):
    response = login(client)

    assert response.status_code == 200
    assert response.json()["rol"] == "dueño"
    set_cookie = response.headers["set-cookie"].lower()
    assert "apy_staff=" in set_cookie and "httponly" in set_cookie
    assert client.get("/api/negocio/mapa").status_code != 401
    assert client.post("/auth/personal/logout").status_code == 200
    assert client.get("/api/negocio/mapa").status_code == 401


def test_wrong_pin_is_rate_limited(client):
    codes = [
        login(client, pin="0000").status_code for _ in range(staff_auth.MAX_FAILURES)
    ]
    assert codes == [401] * staff_auth.MAX_FAILURES

    assert login(client, pin="0000").status_code == 429
    assert login(client).status_code == 429  # even the right PIN waits out the lockout


def test_staff_path_without_cookie_is_401_when_enabled(client):
    assert client.get("/api/negocio/mapa").status_code == 401
    assert client.post("/sesiones/1/cobrar", json={}).status_code == 401
    assert client.post("/internal/reconciliar").status_code == 401
    assert client.get("/api/health").status_code == 200


def test_operador_cannot_refund(client):
    assert login(client, telefono=OPERADOR).status_code == 200

    assert client.post("/cobros/1/devolver").status_code == 403
    assert (
        client.post("/cobros/1/marcar-pagado").status_code != 403
    )  # operators may mark paid


def test_guard_off_when_flag_unset(client, monkeypatch):
    monkeypatch.delenv("STAFF_AUTH")
    get_settings.cache_clear()

    assert client.get("/api/negocio/mapa").status_code != 401
