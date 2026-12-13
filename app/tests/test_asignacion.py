"""APY-038: PATCH /cargos/{id}/asignacion. Fake data only (demo_data)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import db
from app.main import app
from app.routers import asignacion, cuenta
from app.services import mesa, realtime


@pytest.fixture
def env():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.LugarT(id=5, negocio_id=1, nombre="Mesa 5", plano_x=2, plano_y=1))
        s.add(db.SesionT(id=1, lugar_id=4, estado="ABIERTA", abierta_en=datetime.now(UTC)))
        s.add(db.SesionT(id=2, lugar_id=5, estado="ABIERTA", abierta_en=datetime.now(UTC)))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco al pastor", tipo="plato", precio_base=4000))
        s.add(db.ProductoT(id=2, negocio_id=1, nombre="Cerveza", tipo="bebida", precio_base=6000))
        for i in (1, 2, 3):
            s.add(db.ClienteT(id=i, telefono_e164=f"+521550000000{i}", verificado_en=datetime.now(UTC)))
        s.commit()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))  # Ana
        s.add(db.ParticipanteT(id=2, sesion_id=1, cliente_id=2))  # Luis
        s.add(db.ParticipanteT(id=3, sesion_id=2, cliente_id=3))  # other table
        s.add(db.CargoT(id=1, sesion_id=1, producto_id=1, cantidad=4, precio_unitario_congelado=4000))
        s.add(db.CargoT(id=2, sesion_id=1, producto_id=2, cantidad=2, precio_unitario_congelado=6000))
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[asignacion.get_session] = override
    app.dependency_overrides[cuenta.get_session] = override
    yield engine
    app.dependency_overrides.clear()


def patch(cargo_id, ids, cliente_id=None):
    client = TestClient(app)
    if cliente_id is not None:
        client.cookies.set("apy_cliente", mesa.sign_cookie(cliente_id))
    return client.patch(f"/cargos/{cargo_id}/asignacion", json={"participante_ids": ids})


def asignado(engine, cargo_id):
    with Session(engine) as s:
        return s.get(db.CargoT, cargo_id).asignado_a


def test_participant_marks_own_cargo(env):
    sub = realtime.subscribe("sesion:1")
    try:
        r = patch(1, [1], cliente_id=1)
        assert r.status_code == 200
        assert asignado(env, 1) == [1]
        event = sub.queue.get_nowait()
        assert event["tipo"] == "cuenta_actualizada" and event["topic"] == "sesion:1"
    finally:
        sub.close()
    # Luis may add himself without removing Ana, and unmark himself again
    assert patch(1, [1, 2], cliente_id=2).status_code == 200
    assert asignado(env, 1) == [1, 2]
    assert patch(1, [1], cliente_id=2).status_code == 200
    assert asignado(env, 1) == [1]
    # but a participant cannot assign someone else
    assert patch(1, [1, 2], cliente_id=1).status_code == 403
    assert patch(1, [], cliente_id=2).status_code == 403
    assert asignado(env, 1) == [1]
    # no cookie, no way in
    assert patch(1, [1]).status_code == 403
    # staff may set any participant of the session
    app.dependency_overrides[asignacion.get_staff] = lambda: True
    assert patch(1, [2]).status_code == 200
    assert asignado(env, 1) == [2]


def test_por_consumo_split_follows_assignments(env):
    assert patch(1, [1], cliente_id=1).status_code == 200  # Ana: the 4 pastor (16000)
    assert patch(2, [2], cliente_id=2).status_code == 200  # Luis: the rest (12000)
    r = TestClient(app).get("/sesiones/1/cuenta", params={"modo": "por_consumo", "propina_pct": 10})
    body = r.json()
    assert body["partes"]["1"] != body["partes"]["2"]
    assert body["partes"] == {"1": 17600, "2": 13200}
    assert sum(body["partes"].values()) == body["total"] + body["propina"] == 28000 + 2800
    # an unassigned item still splits equally
    with Session(env) as s:
        s.add(db.CargoT(id=3, sesion_id=1, producto_id=2, cantidad=1, precio_unitario_congelado=1000))
        s.commit()
    body = TestClient(app).get(
        "/sesiones/1/cuenta", params={"modo": "por_consumo", "propina_pct": 0}
    ).json()
    assert body["partes"] == {"1": 16500, "2": 12500}


def test_assignment_refused_after_cobrando(env):
    with Session(env) as s:
        sesion = s.get(db.SesionT, 1)
        sesion.estado = "COBRANDO"
        s.add(sesion)
        s.commit()
    assert patch(1, [1], cliente_id=1).status_code == 409
    assert asignado(env, 1) == []


def test_cannot_assign_in_other_session(env):
    # a participant of table 5 cannot touch table 4's cargo
    assert patch(1, [3], cliente_id=3).status_code == 403
    # staff cannot assign a participant from another session either
    app.dependency_overrides[asignacion.get_staff] = lambda: True
    assert patch(1, [3]).status_code == 403
    assert asignado(env, 1) == []


def test_staff_token_works_through_the_shipped_route(env, monkeypatch):
    monkeypatch.setenv("STAFF_API_TOKEN", "demo-staff-token")
    client = TestClient(app)
    url, body = "/cargos/1/asignacion", {"participante_ids": [2]}
    assert client.patch(url, json=body).status_code == 403
    bad = {"Authorization": "Bearer nope"}
    assert client.patch(url, json=body, headers=bad).status_code == 403
    good = {"Authorization": "Bearer demo-staff-token"}
    assert client.patch(url, json=body, headers=good).status_code == 200
    assert asignado(env, 1) == [2]


def test_without_staff_token_configured_nobody_is_staff(env, monkeypatch):
    monkeypatch.delenv("STAFF_API_TOKEN", raising=False)
    r = TestClient(app).patch(
        "/cargos/1/asignacion", json={"participante_ids": [1]}, headers={"Authorization": "Bearer "}
    )
    assert r.status_code == 403
