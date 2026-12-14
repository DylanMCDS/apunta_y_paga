import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers.mesa import get_session
from app.services import staff_auth

PIN = "4821"
DUENO = "5500000001"
OPERADOR = "5500000002"
NUEVO = "5500000003"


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
        session.add(
            db.NegocioT(
                id=1,
                nombre="El Fogón",
                giro="taquería",
                config_json={"pin_sobre_monto": 100000},
            )
        )
        session.flush()
        for nombre, tel, rol in (("Dueña", DUENO, "dueño"), ("Op", OPERADOR, "operador")):
            session.add(
                db.PersonalT(
                    negocio_id=1,
                    nombre=nombre,
                    telefono=tel,
                    rol=rol,
                    pin_hash=staff_auth.hash_pin(PIN),
                )
            )
        session.commit()

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    http = TestClient(app)
    http.engine = engine
    try:
        yield http
    finally:
        del app.dependency_overrides[get_session]
        engine.dispose()
        get_settings.cache_clear()


def login(http, telefono=DUENO, pin=PIN):
    return http.post("/auth/personal/login", json={"telefono": telefono, "pin": pin})


def test_owner_invites_waiter_with_role(client):
    assert login(client).status_code == 200

    created = client.post(
        "/negocio/personal",
        json={"nombre": "Mesero", "telefono": NUEVO, "rol": "operador", "pin": "7342"},
    )

    assert created.status_code == 201
    body = created.json()
    assert body["rol"] == "operador" and "pin" not in body and "pin_hash" not in body
    listed = client.get("/negocio/personal").json()
    assert [p["nombre"] for p in listed] == ["Dueña", "Op", "Mesero"]
    client.post("/auth/personal/logout")
    assert login(client, telefono=NUEVO, pin="7342").json()["rol"] == "operador"


def test_only_owner_manages_staff_and_input_is_validated(client):
    login(client, telefono=OPERADOR)
    denied = client.post(
        "/negocio/personal",
        json={"nombre": "X", "telefono": NUEVO, "rol": "operador", "pin": "7342"},
    )
    assert denied.status_code == 403

    client.post("/auth/personal/logout")
    login(client)
    bad = [
        {"nombre": "X", "telefono": NUEVO, "rol": "root", "pin": "7342"},
        {"nombre": "X", "telefono": NUEVO, "rol": "operador", "pin": "12"},
        {"nombre": "X", "telefono": "123", "rol": "operador", "pin": "7342"},
        {"nombre": "X", "telefono": OPERADOR, "rol": "operador", "pin": "7342"},
    ]
    assert [client.post("/negocio/personal", json=b).status_code for b in bad] == [422] * 4


def test_owner_changes_role_and_deactivates(client):
    login(client)
    with Session(client.engine) as s:
        op_id = s.exec(select(db.PersonalT).where(db.PersonalT.telefono == OPERADOR)).one().id

    patched = client.patch(f"/negocio/personal/{op_id}", json={"rol": "encargado", "pin": "9911"})
    assert patched.status_code == 200 and patched.json()["rol"] == "encargado"
    assert client.delete(f"/negocio/personal/{op_id}").status_code == 200

    client.post("/auth/personal/logout")
    assert login(client, telefono=OPERADOR, pin="9911").status_code == 401
    login(client)
    own = client.get("/negocio/personal").json()[0]["id"]
    assert client.delete(f"/negocio/personal/{own}").status_code == 409  # never lock out the owner


def test_existing_session_revalidated_after_demotion_or_deactivation(client):
    login(client)  # owner session cookie stays in the client
    with Session(client.engine) as s:
        owner = s.exec(select(db.PersonalT).where(db.PersonalT.telefono == DUENO)).one()
        owner.rol = "operador"
        s.add(owner)
        s.commit()
        oid = owner.id
    assert client.get("/negocio/personal").status_code == 403

    with Session(client.engine) as s:
        owner = s.get(db.PersonalT, oid)
        owner.rol = "dueño"
        owner.activo = False
        s.add(owner)
        s.commit()
    assert client.get("/negocio/personal").status_code == 401
    assert client.get("/auth/personal/pin-requerido", params={"monto_cents": 1}).status_code == 401


def test_large_charge_requires_pin(client):
    login(client, telefono=OPERADOR)

    small = client.get("/auth/personal/pin-requerido", params={"monto_cents": 5000}).json()
    large = client.get("/auth/personal/pin-requerido", params={"monto_cents": 250000}).json()
    assert small == {"requerido": False, "confirmado": False}
    assert large == {"requerido": True, "confirmado": False}

    assert client.post("/auth/personal/confirmar", json={"pin": "0000"}).status_code == 401
    ok = client.post("/auth/personal/confirmar", json={"pin": PIN})
    assert ok.status_code == 200
    again = client.get("/auth/personal/pin-requerido", params={"monto_cents": 250000}).json()
    assert again == {"requerido": True, "confirmado": True}


def test_confirmation_token_is_short_lived_and_signed(client):
    from app.services import personal

    token = personal.sign_confirmation(7, now=1000.0)
    assert personal.read_confirmation(token, now=1010.0) == 7
    assert personal.read_confirmation(token, now=1000.0 + personal.CONFIRM_TTL + 1) is None
    assert personal.read_confirmation(token + "x", now=1010.0) is None


def test_charge_over_threshold_needs_pin_confirmation(client):
    from datetime import UTC, datetime

    from app.routers import cobros as cobros_router
    from app.services.pey.fake import FakePey

    with Session(client.engine) as s:
        s.add(db.LugarT(id=1, negocio_id=1, nombre="M1", plano_x=0, plano_y=0))
        s.add(db.ClienteT(id=1, telefono_e164="+525500000099", verificado_en=datetime.now(UTC)))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Cena", tipo="plato", precio_base=250000))
        s.flush()
        abierta = datetime.now(UTC)
        s.add(db.SesionT(id=1, lugar_id=1, estado="CUENTA_PEDIDA", abierta_en=abierta))
        s.flush()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.add(
            db.CargoT(
                sesion_id=1,
                producto_id=1,
                cantidad=1,
                precio_unitario_congelado=250000,
                asignado_a=["1"],
            )
        )
        s.commit()
    overrides = app.dependency_overrides
    overrides[cobros_router.get_session] = overrides[get_session]
    overrides[cobros_router.get_pey] = lambda: FakePey()
    try:
        login(client, telefono=OPERADOR)
        assert client.post("/sesiones/1/cobrar").status_code == 403
        assert client.post("/auth/personal/confirmar", json={"pin": PIN}).status_code == 200
        assert client.post("/sesiones/1/cobrar").status_code != 403
    finally:
        overrides.pop(cobros_router.get_session, None)
        overrides.pop(cobros_router.get_pey, None)


def _seed_cobro(
    engine, *, negocio_id=1, with_participant=True, protegido=False, abierta_en=None
):
    from datetime import UTC, datetime

    with Session(engine) as s:
        if s.get(db.NegocioT, 2) is None:
            s.add(
                db.NegocioT(
                    id=2,
                    nombre="Otro",
                    giro="café",
                    config_json={"pin_sobre_monto": 100000} if protegido else {},
                )
            )
            s.flush()
        s.add(db.LugarT(id=1, negocio_id=negocio_id, nombre="M1", plano_x=0, plano_y=0))
        s.add(db.ClienteT(id=1, telefono_e164="+525500000099", verificado_en=datetime.now(UTC)))
        s.add(
            db.ProductoT(
                id=1, negocio_id=negocio_id, nombre="Cena", tipo="plato", precio_base=250000
            )
        )
        s.flush()
        s.add(db.SesionT(id=1, lugar_id=1, estado="CUENTA_PEDIDA", abierta_en=abierta_en or datetime.now(UTC)))
        s.flush()
        if with_participant:
            s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
            s.add(
                db.CargoT(
                    sesion_id=1,
                    producto_id=1,
                    cantidad=1,
                    precio_unitario_congelado=250000,
                    asignado_a=["1"],
                )
            )
        s.commit()


@pytest.fixture
def cobro_overrides():
    from app.routers import cobros as cobros_router
    from app.services.pey.fake import FakePey

    overrides = app.dependency_overrides
    overrides[cobros_router.get_session] = overrides[get_session]
    overrides[cobros_router.get_pey] = lambda: FakePey()
    yield
    overrides.pop(cobros_router.get_session, None)
    overrides.pop(cobros_router.get_pey, None)


def test_confirmed_large_charge_succeeds_with_amount(client, cobro_overrides):
    _seed_cobro(client.engine)
    login(client, telefono=OPERADOR)
    assert client.post("/auth/personal/confirmar", json={"pin": PIN}).status_code == 200
    r = client.post("/sesiones/1/cobrar")
    assert r.status_code == 200, r.text
    assert r.json()["cobros"][0]["monto"] == 250000


def test_large_charge_without_staff_identity_is_401(client, cobro_overrides, monkeypatch):
    monkeypatch.setenv("STAFF_AUTH", "0")
    get_settings.cache_clear()
    _seed_cobro(client.engine)
    assert client.post("/sesiones/1/cobrar").status_code == 401


def test_pin_policy_uses_the_sessions_business(client, cobro_overrides):
    _seed_cobro(client.engine, negocio_id=2)  # business 2 has no threshold: no PIN needed
    login(client, telefono=OPERADOR)  # staff of business 1
    r = client.post("/sesiones/1/cobrar")
    assert r.status_code != 403 or "PIN" not in r.text


def test_session_without_participants_keeps_422(client, cobro_overrides):
    _seed_cobro(client.engine, with_participant=False)
    login(client, telefono=OPERADOR)
    assert client.post("/sesiones/1/cobrar").status_code == 422


def test_cross_business_charge_is_403(client, cobro_overrides):
    _seed_cobro(client.engine, negocio_id=2, protegido=True)
    login(client, telefono=OPERADOR)  # staff of business 1, session of protected business 2
    r = client.post("/sesiones/1/cobrar")
    assert r.status_code == 403
    assert "otro negocio" in r.text


def test_prior_day_session_keeps_409_without_staff_cookie(client, cobro_overrides, monkeypatch):
    from datetime import UTC, datetime, timedelta

    monkeypatch.setenv("STAFF_AUTH", "0")
    get_settings.cache_clear()
    _seed_cobro(client.engine, abierta_en=datetime.now(UTC) - timedelta(days=2))
    assert client.post("/sesiones/1/cobrar").status_code == 409
