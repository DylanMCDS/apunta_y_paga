"""APY-013: POST /sesiones/{id}/pedir-cuenta (split + tip). Fake data only (demo_data)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import db
from app.main import app
from app.routers import cuenta
from app.services import realtime


@pytest.fixture
def env():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.SesionT(id=1, lugar_id=4, estado="ABIERTA", abierta_en=datetime.now(UTC)))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=9200))
        for i, tel in ((1, "+5215500000001"), (2, "+5215500000002")):
            s.add(db.ClienteT(id=i, telefono_e164=tel, verificado_en=datetime.now(UTC)))
        s.commit()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.add(db.ParticipanteT(id=2, sesion_id=1, cliente_id=2))
        s.add(db.CargoT(sesion_id=1, producto_id=1, cantidad=2, precio_unitario_congelado=9200))
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[cuenta.get_session] = override
    yield engine
    app.dependency_overrides.clear()


def pedir(body=None, sesion=1):
    return TestClient(app).post(f"/sesiones/{sesion}/pedir-cuenta", json=body)


def test_pedir_cuenta_moves_session_to_cuenta_pedida(env):
    sub = realtime.subscribe("negocio:1")
    try:
        r = pedir({"propina_pct": 10})
        assert r.status_code == 200
        with Session(env) as s:
            sesion = s.get(db.SesionT, 1)
            assert sesion.estado == "CUENTA_PEDIDA" and sesion.propina_pct == 10
        event = sub.queue.get_nowait()
        assert event["tipo"] == "cuenta_pedida" and event["topic"] == "negocio:1"
    finally:
        sub.close()


def test_split_two_with_10pct_tip_gives_101_20_each(env):
    body = pedir({"propina_pct": 10}).json()
    assert body["total"] == 18400 and body["propina"] == 1840
    assert sorted(body["partes"].values()) == [10120, 10120]
    assert sum(body["partes"].values()) == 20240


def test_second_request_is_refused(env):
    assert pedir({"propina_pct": 10}).status_code == 200
    assert pedir({"propina_pct": 10}).status_code == 409
    assert pedir(sesion=99).status_code == 404


def test_preview_shows_amounts_without_moving_the_session(env):
    r = TestClient(app).get("/sesiones/1/cuenta?propina_pct=10")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 18400 and body["propina"] == 1840
    assert sorted(body["partes"].values()) == [10120, 10120]
    with Session(env) as s:
        assert s.get(db.SesionT, 1).estado == "ABIERTA"
    assert TestClient(app).get("/sesiones/99/cuenta").status_code == 404


def test_browser_routes_live_under_api_prefix(env):
    # The web client always calls /api/...; the unprefixed paths alone gave 404/405 in the browser.
    client = TestClient(app)
    r = client.get("/api/sesiones/1/cuenta?propina_pct=10")
    assert r.status_code == 200 and r.json()["total"] == 18400
    assert client.post("/api/sesiones/1/pedir-cuenta", json={"propina_pct": 10}).status_code == 200
    assert client.post("/api/sesiones/1/pedir-cuenta", json={"propina_pct": 10}).status_code == 409


def test_por_consumo_rounding_never_gives_a_negative_share(env):
    from types import SimpleNamespace

    from app.services.cuenta import shares

    cargos = [
        SimpleNamespace(cantidad=1, precio_unitario_congelado=5, asignado_a=[2]),
        SimpleNamespace(cantidad=1, precio_unitario_congelado=5, asignado_a=[3]),
    ]
    out = shares(cargos, 10, ["1", "2", "3"], por_consumo=True)
    assert all(v >= 0 for v in out.values())
    assert sum(out.values()) == 11  # 10 + round(10 * 10%)


def test_por_consumo_big_tip_on_tiny_items_stays_non_negative_and_sums(env):
    from types import SimpleNamespace

    from app.services.cuenta import shares

    keys = [str(i) for i in range(1, 7)]
    cargos = [SimpleNamespace(cantidad=1, precio_unitario_congelado=1, asignado_a=[int(k)]) for k in keys]
    for pct in (50, 10, 15, 33):
        out = shares(cargos, pct, keys, por_consumo=True)
        assert all(v >= 1 for v in out.values())
        assert sum(out.values()) == 6 + (6 * pct + 50) // 100


def test_por_consumo_charges_match_the_bill(env):
    from sqlmodel import select

    from app.services.cobros import charge_session
    from app.services.pey.fake import FakePey

    with Session(env) as s:
        cargo = s.exec(select(db.CargoT)).first()
        cargo.asignado_a = [1]
        s.add(cargo)
        s.commit()
    body = pedir({"propina_pct": 10, "modo": "por_consumo"}).json()
    assert body["partes"] == {"1": 20240, "2": 0}
    pey = FakePey()
    with Session(env) as s:
        charge_session(s, 1, pey, None)
    assert sorted(c.amount_cents for c in pey.charges.values()) == [20240]


def test_pedir_cuenta_delivers_cuenta_pedida_to_pending_subscriber_on_loop(env):
    import asyncio

    import httpx

    async def scenario():
        sub = realtime.subscribe("negocio:1")
        try:
            waiter = asyncio.create_task(sub.get())
            await asyncio.sleep(0)
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
                res = await c.post("/sesiones/1/pedir-cuenta", json=None)
            assert res.status_code == 200
            return await asyncio.wait_for(waiter, 2)
        finally:
            sub.close()

    event = asyncio.run(scenario(), debug=True)
    assert event["tipo"] == "cuenta_pedida"
