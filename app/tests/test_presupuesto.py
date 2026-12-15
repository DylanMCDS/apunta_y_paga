"""APY-090: the live budget ("¿cuánto me queda?"). Fake data only (demo_data)."""

from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.routers import presupuesto as router
from app.services import mesa, presupuesto

NOW = datetime.now(UTC)


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.SesionT(id=1, lugar_id=4, estado="ABIERTA", propina_pct=10, abierta_en=NOW))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="comida", precio_base=5000))
        s.add(db.ProductoT(id=2, negocio_id=1, nombre="Ensalada", tipo="comida", precio_base=3000))
        s.add(db.ProductoT(id=3, negocio_id=1, nombre="Refresco", tipo="bebida", precio_base=1000))
        for i in (1, 2):
            s.add(db.ClienteT(id=i, telefono_e164=f"+521550000000{i}", verificado_en=NOW))
        s.commit()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.add(db.ParticipanteT(id=2, sesion_id=1, cliente_id=2))
        s.commit()
        yield s
    engine.dispose()


def pedido(s, participante_id, estado, producto_id, cantidad=1):
    """A pending pedido has item rows; an accepted one has frozen cargos."""
    p = db.PedidoT(sesion_id=1, participante_id=participante_id, estado=estado)
    s.add(p)
    s.commit()
    if estado in ("ACEPTADO", "EN_PREPARACION", "ENTREGADO"):
        precio = s.get(db.ProductoT, producto_id).precio_base
        s.add(db.CargoT(sesion_id=1, producto_id=producto_id, cantidad=cantidad, precio_unitario_congelado=precio, pedido_id=p.id))
    else:
        s.add(db.PedidoItemT(pedido_id=p.id, producto_id=producto_id, cantidad=cantidad))
    s.commit()


def test_remaining_subtracts_orders_and_tip(session):
    presupuesto.fijar(session, 1, 1, monto=20000, incluye_propina=True, propina_pct=10, personas=1)
    pedido(session, 1, "PENDIENTE", 1)  # 5000, still to be accepted
    pedido(session, 1, "ACEPTADO", 3)  # 1000, frozen
    pedido(session, 1, "RECHAZADO", 1)  # never counts
    pedido(session, 1, "CANCELADO", 1)  # never counts
    pedido(session, 2, "ACEPTADO", 1)  # somebody else's order
    e = presupuesto.estado(session, 1, 1)
    assert e["declarado_cents"] == 20000
    assert e["gastado_cents"] == 6000
    assert e["propina_reservada_cents"] == 600
    assert e["restante_cents"] == 13400


def test_tip_is_not_reserved_when_the_budget_leaves_it_out(session):
    presupuesto.fijar(session, 1, 1, monto=20000, incluye_propina=False, propina_pct=10, personas=1)
    pedido(session, 1, "ACEPTADO", 1)
    e = presupuesto.estado(session, 1, 1)
    assert (e["propina_reservada_cents"], e["restante_cents"]) == (0, 15000)


def test_order_over_budget_is_warned_with_alternative(session):
    presupuesto.fijar(session, 1, 1, monto=6000, incluye_propina=True, propina_pct=10, personas=1)
    r = presupuesto.revisar(session, 1, 1, [{"producto_id": 1, "cantidad": 2}])  # 10000 + 10% tip
    assert r["excede_presupuesto"] is True
    assert r["excedente_cents"] == 5000
    alt = r["alternativa"]
    assert alt and 0 < alt["total"] and alt["total"] + (alt["total"] * 10 + 50) // 100 <= 6000
    assert all(c["producto_id"] in (1, 2, 3) for c in alt["cargos"])
    ok = presupuesto.revisar(session, 1, 1, [{"producto_id": 2, "cantidad": 1}])  # 3000 + 300
    assert ok == {"excede_presupuesto": False, "restante_despues_cents": 2700}


def test_no_budget_means_no_warning(session):
    assert presupuesto.revisar(session, 1, 1, [{"producto_id": 1, "cantidad": 9}]) == {"excede_presupuesto": False}


def test_budget_deleted_on_close(session):
    presupuesto.fijar(session, 1, 1, monto=20000, incluye_propina=True, propina_pct=10, personas=1)
    presupuesto.fijar(session, 1, 2, monto=9000, incluye_propina=True, propina_pct=10, personas=1)
    assert len(session.exec(select(presupuesto.PresupuestoT)).all()) == 2
    sesion = session.get(db.SesionT, 1)
    sesion.estado = "CERRADA"
    session.add(sesion)
    session.commit()
    assert session.exec(select(presupuesto.PresupuestoT)).all() == []


def test_setting_it_again_replaces_it(session):
    presupuesto.fijar(session, 1, 1, monto=20000, incluye_propina=True, propina_pct=10, personas=1)
    presupuesto.fijar(session, 1, 1, monto=8000, incluye_propina=False, propina_pct=0, personas=2)
    [fila] = session.exec(select(presupuesto.PresupuestoT)).all()
    assert (fila.monto, fila.incluye_propina, fila.personas) == (8000, False, 2)


@pytest.fixture
def api(session):
    app = FastAPI()
    app.include_router(router.router)
    app.dependency_overrides[router.get_session] = lambda: session
    return app


def cookie(cliente_id):
    return {mesa.COOKIE: mesa.sign_cookie(cliente_id)}


def test_endpoint_round_trip_is_private_to_the_participant(api):
    c = TestClient(api)
    body = {"monto_cents": 20000, "incluye_propina": True, "propina_pct": 10, "personas": 2}
    assert c.put("/sesiones/1/presupuesto", json=body).status_code == 401  # no identity
    assert c.put("/sesiones/1/presupuesto", json=body, cookies=cookie(1)).status_code == 200
    got = c.get("/sesiones/1/presupuesto", cookies=cookie(1)).json()
    assert got["declarado_cents"] == 20000 and got["restante_cents"] == 20000
    assert c.get("/sesiones/1/presupuesto", cookies=cookie(2)).status_code == 404  # the other one set none
    assert c.get("/sesiones/1/presupuesto", cookies=cookie(99)).status_code == 403  # not at this table


def test_endpoint_checks_an_order_before_it_is_sent(api):
    c = TestClient(api)
    c.put("/sesiones/1/presupuesto", json={"monto_cents": 6000, "propina_pct": 10}, cookies=cookie(1))
    r = c.post("/sesiones/1/presupuesto/revisar", json={"items": [{"producto_id": 1, "cantidad": 2}]}, cookies=cookie(1))
    assert r.status_code == 200 and r.json()["excede_presupuesto"] is True and r.json()["alternativa"]


@pytest.mark.parametrize("body", [{"monto_cents": 0}, {"monto_cents": 100, "propina_pct": 80}, {"monto_cents": 100, "personas": 0}])
def test_endpoint_rejects_nonsense(api, body):
    assert TestClient(api).put("/sesiones/1/presupuesto", json=body, cookies=cookie(1)).status_code == 422


def test_endpoint_deletes_it_on_request(api, session):
    c = TestClient(api)
    c.put("/sesiones/1/presupuesto", json={"monto_cents": 6000}, cookies=cookie(1))
    assert c.delete("/sesiones/1/presupuesto", cookies=cookie(1)).status_code == 204
    assert session.exec(select(presupuesto.PresupuestoT)).all() == []
