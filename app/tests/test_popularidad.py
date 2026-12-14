"""APY-064: popularity engine (labels earned by sales, smoothing, cold start, same-hour trend). Fake data only (demo_data)."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import db
from app.main import app
from app.routers import popularidad as router
from app.services import popularidad as service

LOCAL = ZoneInfo("America/Mexico_City")
NOW = datetime(2026, 12, 14, 15, 0, tzinfo=LOCAL).astimezone(UTC)  # frozen clock: 15:00 local
FUEGO, ALZA, SEMANA, CASA, NUEVO = (
    "🔥 Lo más pedido hoy",
    "📈 En aumento hoy",
    "🗓️ Lo más vendido de la semana",
    "⭐ Recomendado de la casa",
    "✨ Nuevo",
)


def local(days_ago: int, hour: int) -> datetime:
    day = (NOW.astimezone(LOCAL) - timedelta(days=days_ago)).replace(hour=hour, minute=0)
    return day.astimezone(UTC)


@pytest.fixture
def env():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=1, negocio_id=1, nombre="Mesa 1", plano_x=1, plano_y=1))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=9200))
        s.add(db.ProductoT(id=2, negocio_id=1, nombre="Cerveza", tipo="bebida", precio_base=6000))
        s.add(db.ProductoT(id=3, negocio_id=1, nombre="Flan", tipo="postre", precio_base=5000, destacado_casa=True))
        s.commit()
    yield engine


def sell(engine, producto_id: int, cantidad: int, when: datetime) -> None:
    with Session(engine) as s:
        sesion = db.SesionT(lugar_id=1, abierta_en=when)
        s.add(sesion)
        s.commit()
        s.add(db.CargoT(sesion_id=sesion.id, producto_id=producto_id, cantidad=cantidad, precio_unitario_congelado=1000))
        s.commit()


def ranking(engine) -> dict[int, dict]:
    with Session(engine) as s:
        return {r["producto_id"]: r for r in service.popularidad(s, 1, NOW)}


def test_one_sale_today_does_not_earn_top_label(env):
    sell(env, 1, 1, local(0, 10))
    assert FUEGO not in ranking(env)[1]["etiquetas"]


def test_smoothing_prefers_prior_with_few_sales(env):
    sell(env, 1, 1, local(0, 10))
    p = ranking(env)[1]["participacion"]
    prior = 1 / 3
    assert p == pytest.approx((1 + service.M * prior) / (1 + service.M))
    assert p < 0.5  # a single sale is not 100 % of the preference


def test_cold_start_uses_featured_items(env):
    r = ranking(env)
    assert CASA in r[3]["etiquetas"]
    assert FUEGO not in r[3]["etiquetas"]  # a house pick is never disguised as best seller
    assert all(FUEGO not in x["etiquetas"] for x in r.values())
    with Session(env) as s:
        assert service.popularidad(s, 1, NOW)[0]["producto_id"] == 3  # featured first


def test_trend_compares_same_hour_band(env):
    sell(env, 1, 4, local(1, 10))  # yesterday inside the band (<= 15h)
    sell(env, 1, 20, local(1, 21))  # yesterday after the band: must not count
    sell(env, 1, 8, local(0, 10))
    r = ranking(env)[1]
    assert (r["hoy"], r["ayer"]) == (8, 4)
    assert r["tendencia"] == pytest.approx(1.0)
    assert ALZA in r["etiquetas"]


def test_enough_sales_earn_top_label_and_week_label(env):
    sell(env, 2, service.MIN_VENTAS_TOP, local(0, 11))
    sell(env, 1, 6, local(2, 12))
    r = ranking(env)
    assert FUEGO in r[2]["etiquetas"]
    assert SEMANA in r[1]["etiquetas"] or SEMANA in r[2]["etiquetas"]


def test_cancelled_charges_do_not_count_and_new_label(env):
    sell(env, 1, 3, local(0, 10))
    with Session(env) as s:
        c = s.query(db.CargoT).first()
        c.cancelado_en = NOW
        s.add(c)
        p = s.get(db.ProductoT, 2)
        p.nuevo_hasta = NOW + timedelta(days=3)
        s.add(p)
        s.commit()
    r = ranking(env)
    assert r[1]["hoy"] == 0
    assert NUEVO in r[2]["etiquetas"]


def test_endpoint_returns_ranking_and_recomputes_aggregates(env, monkeypatch):
    monkeypatch.setattr(router, "ahora", lambda: NOW)
    sell(env, 1, 2, local(0, 10))

    def override():
        with Session(env) as s:
            yield s

    app.dependency_overrides[router.get_session] = override
    try:
        res = TestClient(app).get("/reportes/popularidad", params={"negocio_id": 1})
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 200
    assert {x["producto_id"] for x in res.json()} == {1, 2, 3}
    with Session(env) as s:
        assert s.query(db.CargoT).count() == 1
        assert s.query(service.VentaAgregadaT).count() >= 1
