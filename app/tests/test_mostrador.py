"""APY-070: modo mostrador (queue). Fake data only (demo_data)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine, select

from app import db
from app.main import app
from app.routers import cobros, webhooks
from app.services import mesa, mostrador
from app.services.pey.fake import FakePey


def seed(engine, dinamico=None):
    cfg = {"mostrador": {"qr_dinamico_s": dinamico}} if dinamico else {}
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="Tacos Don Pepe", giro="puesto", config_json=cfg))
        s.add(db.LugarT(id=1, negocio_id=1, nombre="Mostrador", plano_x=0, plano_y=0, tipo="mostrador"))
        s.add(db.LetreroT(qr_token="mostrador-1", lugar_id=1, marker_id=1))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=2000))
        for i in (1, 2, 3):
            s.add(
                db.ClienteT(
                    id=i,
                    telefono_e164=f"+521550000000{i}",
                    nombre_opcional=f"Cli{i}",
                    verificado_en=datetime.now(UTC),
                )
            )
        s.add(db.ClienteT(id=4, telefono_e164="+5215500000004"))  # never verified
        s.commit()


@pytest.fixture
def env():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    db.init_db(engine)
    seed(engine)

    def override():
        with Session(engine) as s:
            yield s

    fake = FakePey()
    app.dependency_overrides[webhooks.get_session] = override
    app.dependency_overrides[cobros.get_pey] = lambda: fake
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


def client_for(cliente_id):
    c = TestClient(app)
    c.cookies.set(mesa.COOKIE, mesa.sign_cookie(cliente_id))
    return c


def scan(cliente_id, codigo=None):
    return client_for(cliente_id).post(
        "/api/mostrador/escanear", json={"qr_token": "mostrador-1", "codigo": codigo}
    )


def test_scan_joins_queue_with_position(env):
    assert scan(1).json()["mensaje"] == "Eres el #1"
    assert scan(2).json()["mensaje"] == "Eres el #2"
    assert scan(3).json()["posicion"] == 3
    assert scan(2).json()["posicion"] == 2  # scanning again does not duplicate the entry
    assert scan(4).status_code == 401  # unverified phone
    assert TestClient(app).post(
        "/api/mostrador/escanear", json={"qr_token": "mostrador-1"}
    ).status_code == 401


def test_dynamic_qr_expires(env, monkeypatch):
    with Session(env) as s:
        s.get(db.NegocioT, 1).config_json = {"mostrador": {"qr_dinamico_s": 30}}
        s.commit()
    monkeypatch.setattr(mostrador, "_now", lambda: 1000.0)
    shown = TestClient(app).get("/api/negocio/mostrador/qr").json()
    assert shown["codigo"] and 0 < shown["expira_en_s"] <= 30
    assert scan(1).status_code == 410  # no code
    assert scan(1, "xxxxxxxx").status_code == 410
    assert scan(1, shown["codigo"]).status_code == 200
    monkeypatch.setattr(mostrador, "_now", lambda: 1031.0)
    assert scan(2, shown["codigo"]).status_code == 410  # rotated


def test_queue_lists_in_arrival_order(env):
    for i in (3, 1, 2):
        scan(i)
    http = TestClient(app)
    names = [f["nombre"] for f in http.get("/api/negocio/fila").json()["fila"]]
    assert names == ["Cli3", "Cli1", "Cli2"]
    with Session(env) as s:  # Cli2's order is ready: it goes first
        sesion = s.exec(
            select(db.SesionT).join(db.ParticipanteT, db.ParticipanteT.sesion_id == db.SesionT.id).where(
                db.ParticipanteT.cliente_id == 2
            )
        ).one()
        sesion.estado = "CUENTA_PEDIDA"
        s.commit()
    fila = http.get("/api/negocio/fila").json()["fila"]
    assert [f["nombre"] for f in fila] == ["Cli2", "Cli3", "Cli1"]
    assert fila[0]["listo"] is True and fila[1]["listo"] is False


def test_charging_a_turn_uses_normal_cobro(env):
    sid = scan(1).json()["sesion_id"]
    scan(2)
    with Session(env) as s:
        s.add(db.CargoT(sesion_id=sid, producto_id=1, cantidad=2, precio_unitario_congelado=2000))
        s.commit()
    http = TestClient(app)
    r = http.post(f"/api/negocio/fila/{sid}/cobrar")
    assert r.status_code == 200, r.text
    assert len(r.json()["cobros"]) == 1
    with Session(env) as s:
        cobro = s.exec(select(db.CobroT)).one()
        assert cobro.sesion_id == sid and cobro.monto == 4000
        assert cobro.idempotency_key.startswith(f"sesion-{sid}-participante-")
        s.get(db.SesionT, sid).estado = "PAGADA"  # webhook settled it: the customer is served
        s.commit()
    assert [f["nombre"] for f in http.get("/api/negocio/fila").json()["fila"]] == ["Cli2"]
    assert http.post("/api/negocio/fila/999/cobrar").status_code == 404
