from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import plano as plano_router
from app.services import staff_auth
from app.services.plano import (
    PlanoRefused,
    asignar_personal,
    crear_lugar,
    desactivar_lugar,
    guardar_plano,
)
from app.services.staff_auth import Principal


def seed(session: Session) -> None:
    session.add(
        db.NegocioT(
            id=1, nombre="Taquería", giro="taquería", config_json={"demo_data": True}
        )
    )
    session.add(db.NegocioT(id=2, nombre="Otro", giro="bar"))
    session.add(db.LugarT(id=1, negocio_id=1, nombre="Mesa 1", plano_x=10, plano_y=10))
    session.add(db.LugarT(id=2, negocio_id=1, nombre="Mesa 2", plano_x=20, plano_y=10))
    session.add(db.LugarT(id=9, negocio_id=2, nombre="Barra", plano_x=0, plano_y=0))
    session.add(db.LetreroT(qr_token="t-1", lugar_id=1, marker_id=0))
    session.add(db.LetreroT(qr_token="t-2", lugar_id=2, marker_id=1))
    session.add(
        db.LetreroT(qr_token="t-old", lugar_id=2, marker_id=2, revocado_en=None)
    )
    session.add(db.LetreroT(qr_token="t-9", lugar_id=9, marker_id=3))
    session.add(db.PersonalT(id=1, negocio_id=1, nombre="Ana", rol="encargado"))
    session.add(db.PersonalT(id=2, negocio_id=1, nombre="Beto", rol="operador"))
    session.add(db.PersonalT(id=7, negocio_id=2, nombre="Ajeno", rol="operador"))
    session.add(db.SesionT(id=1, lugar_id=1, estado="COBRANDO"))
    session.commit()


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        seed(s)
        yield s
    engine.dispose()


DATOS = {"nombre": "Terraza 1", "tipo": "mesa", "x": 40, "y": 25, "radio": 3}


def test_create_place_creates_letrero_with_unique_marker(session):
    lugar = crear_lugar(session, 1, DATOS, actor="personal:1")

    assert (lugar.nombre, lugar.tipo, lugar.plano_x, lugar.plano_y, lugar.radio) == (
        "Terraza 1",
        "mesa",
        40,
        25,
        3,
    )
    letrero = session.exec(
        select(db.LetreroT).where(db.LetreroT.lugar_id == lugar.id)
    ).one()
    # 0, 1, 2 are taken in this business; marker 3 belongs to another business
    assert letrero.marker_id == 3
    assert len(letrero.qr_token) >= 24
    otro = crear_lugar(session, 1, {**DATOS, "nombre": "Terraza 2"}, actor="personal:1")
    otro_letrero = session.exec(
        select(db.LetreroT).where(db.LetreroT.lugar_id == otro.id)
    ).one()
    assert otro_letrero.marker_id == 4
    assert otro_letrero.qr_token != letrero.qr_token
    assert session.exec(
        select(db.AuditoriaT).where(db.AuditoriaT.accion == "lugar_creado")
    ).all()


def test_delete_refused_with_open_session(session):
    with pytest.raises(PlanoRefused) as err:
        desactivar_lugar(session, 1, 1, actor="personal:1")

    assert err.value.status == 409
    assert session.get(db.LugarT, 1).activo is True

    desactivar_lugar(session, 1, 2, actor="personal:1")
    assert session.get(db.LugarT, 2).activo is False
    vivos = session.exec(
        select(db.LetreroT).where(
            db.LetreroT.lugar_id == 2, db.LetreroT.revocado_en.is_(None)
        )
    ).all()
    assert vivos == []


def test_plano_stores_cashier_position(session):
    guardar_plano(
        session,
        1,
        {"caja": {"x": 5, "y": 95}, "rotacion": 90, "ancho": 120, "alto": 80},
        actor="personal:1",
    )

    config = session.get(db.NegocioT, 1).config_json
    assert config["plano"] == {
        "caja": {"x": 5, "y": 95},
        "rotacion": 90,
        "ancho": 120,
        "alto": 80,
    }
    assert config["demo_data"] is True  # the rest of the config is kept


def test_staff_assignment_is_saved(session):
    asignar_personal(session, 1, 2, [1, 2], actor="personal:1")

    assert session.get(db.NegocioT, 1).config_json["asignaciones"] == {"2": [1, 2]}
    with pytest.raises(PlanoRefused) as err:
        asignar_personal(
            session, 1, 2, [7], actor="personal:1"
        )  # staff of another business
    assert err.value.status == 422
    with pytest.raises(PlanoRefused) as err:
        asignar_personal(
            session, 1, 9, [1], actor="personal:1"
        )  # place of another business
    assert err.value.status == 404


# --- HTTP ---


@pytest.fixture
def http(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        seed(s)

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[plano_router.get_session] = override
    monkeypatch.setattr(get_settings(), "session_secret", token_urlsafe(32))
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


def client_as(rol: str, negocio_id: int = 1) -> TestClient:
    cookie = staff_auth.sign_session(Principal(1, negocio_id, rol))
    return TestClient(app, cookies={staff_auth.COOKIE: cookie})


def test_lugares_and_plano_endpoints(http):
    c = client_as("encargado")
    creado = c.post("/negocio/lugares", json=DATOS)
    lugar_id = creado.json()["id"]
    editado = c.patch(f"/api/negocio/lugares/{lugar_id}", json={"x": 50, "radio": 4})
    plano = c.put(
        "/negocio/plano",
        json={"caja": {"x": 1, "y": 2}, "rotacion": 0, "ancho": 100, "alto": 60},
    )
    asignado = c.put(
        f"/negocio/lugares/{lugar_id}/personal", json={"personal_ids": [2]}
    )
    borrado = c.delete(f"/negocio/lugares/{lugar_id}")
    ocupado = c.delete("/negocio/lugares/1")

    assert creado.status_code == 201, creado.text
    assert creado.json()["marker_id"] == 3
    assert (editado.status_code, editado.json()["x"], editado.json()["radio"]) == (
        200,
        50,
        4,
    )
    assert plano.status_code == 200, plano.text
    assert asignado.status_code == 200, asignado.text
    assert borrado.status_code == 200
    assert ocupado.status_code == 409


def test_operador_and_anonymous_cannot_edit_places(http):
    anon = TestClient(app).post("/negocio/lugares", json=DATOS)
    operador = client_as("operador").post("/negocio/lugares", json=DATOS)
    ajeno = client_as("dueño", negocio_id=2).patch("/negocio/lugares/1", json={"x": 1})

    assert anon.status_code == 401
    assert operador.status_code == 403
    assert ajeno.status_code == 404
    with Session(http) as s:
        assert len(s.exec(select(db.LugarT)).all()) == 3
        assert s.get(db.LugarT, 1).plano_x == 10
