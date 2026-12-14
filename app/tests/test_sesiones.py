"""APY-050: liberar mesa (PAGADA -> CERRADA), auto-close and idle discard. Fake data only (demo_data)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.main import app
from app.routers import sesiones
from app.services import realtime
from app.services import sesiones as service
from app.services import staff_auth
from app.config import get_settings

NOW = datetime(2026, 12, 13, 20, 0, 0, tzinfo=UTC)


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret-not-real")
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(
            db.ProductoT(
                id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=9200
            )
        )
        s.add(db.ClienteT(id=1, telefono_e164="+5215500000001", verificado_en=NOW))
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[sesiones.get_session] = override
    yield engine
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def sesion(
    engine,
    estado,
    *,
    pagada_hace=None,
    abierta_hace=1,
    con_cargo=True,
    pagado=True,
    id=1,
):
    with Session(engine) as s:
        s.add(
            db.SesionT(
                id=id,
                lugar_id=4,
                estado=estado,
                abierta_en=NOW - timedelta(minutes=abierta_hace),
                pagada_en=NOW - timedelta(minutes=pagada_hace)
                if pagada_hace is not None
                else None,
            )
        )
        s.commit()
        s.add(db.ParticipanteT(sesion_id=id, cliente_id=1))
        s.commit()
        pid = s.exec(
            select(db.ParticipanteT.id).where(db.ParticipanteT.sesion_id == id)
        ).first()
        if con_cargo:
            s.add(
                db.CargoT(
                    sesion_id=id,
                    producto_id=1,
                    cantidad=1,
                    precio_unitario_congelado=9200,
                )
            )
        if pagado and con_cargo:
            s.add(
                db.CobroT(
                    sesion_id=id,
                    participante_id=pid,
                    monto=9200,
                    metodo="codi",
                    estado="PAGADO",
                    idempotency_key=f"k{id}",
                )
            )
        s.commit()


def staff_client(negocio_id=1):
    c = TestClient(app)
    cookie = staff_auth.sign_session(staff_auth.Principal(1, negocio_id, "encargado"))
    c.cookies.set(staff_auth.COOKIE, cookie)
    return c


def estado(engine, id=1):
    with Session(engine) as s:
        return s.get(db.SesionT, id).estado


def test_liberar_closes_paid_session(env):
    sesion(env, "PAGADA", pagada_hace=1)
    sub = realtime.subscribe("negocio:1")
    try:
        r = staff_client().post("/sesiones/1/liberar")
        assert r.status_code == 200
        assert estado(env) == "CERRADA"
        with Session(env) as s:
            assert s.get(db.SesionT, 1).cerrada_en is not None
        tipos = []
        while not sub.queue.empty():
            tipos.append(sub.queue.get_nowait()["tipo"])
        assert "mesa_liberada" in tipos
    finally:
        sub.close()


def test_liberar_refused_with_balance(env):
    sesion(env, "PAGADA", pagada_hace=1, pagado=False)
    r = staff_client().post("/sesiones/1/liberar")
    assert r.status_code == 409
    assert estado(env) == "PAGADA"


def test_paid_session_auto_closes_after_delay(env):
    sesion(env, "PAGADA", pagada_hace=11)
    sesion(env, "PAGADA", pagada_hace=2, id=2)
    with Session(env) as s:
        r = service.barrer(s, now=NOW)
    assert r["cerradas"] == [1]
    assert estado(env, 1) == "CERRADA"
    assert estado(env, 2) == "PAGADA"


def test_idle_empty_session_is_discarded(env):
    sesion(env, "ABIERTA", abierta_hace=45, con_cargo=False)
    sesion(env, "ABIERTA", abierta_hace=45, id=2)  # has a cargo: kept
    sesion(env, "ABIERTA", abierta_hace=5, con_cargo=False, id=3)  # recent: kept
    with Session(env) as s:
        r = service.barrer(s, now=NOW)
    assert r["descartadas"] == [1]
    assert estado(env, 1) == "CERRADA"
    assert estado(env, 2) == "ABIERTA"
    assert estado(env, 3) == "ABIERTA"


def test_idle_age_counts_recent_order_and_join(env):
    sesion(env, "ABIERTA", abierta_hace=45, con_cargo=False)  # truly idle
    sesion(env, "ABIERTA", abierta_hace=45, con_cargo=False, id=2)  # recent order
    sesion(env, "ABIERTA", abierta_hace=45, con_cargo=False, id=3)  # a second joined
    with Session(env) as s:
        s.add(db.ClienteT(id=2, telefono_e164="+5215500000002", verificado_en=NOW))
        s.add(db.PedidoT(sesion_id=2, creado_en=NOW - timedelta(minutes=5)))
        s.add(db.ParticipanteT(sesion_id=3, cliente_id=2, estado="pendiente"))
        s.commit()
    with Session(env) as s:
        r = service.barrer(s, now=NOW)
    assert r["descartadas"] == [1]
    assert estado(env, 2) == "ABIERTA"
    assert estado(env, 3) == "ABIERTA"


def test_liberar_requires_staff_of_the_same_business(env):
    sesion(env, "PAGADA", pagada_hace=1)
    assert TestClient(app).post("/sesiones/1/liberar").status_code == 401
    assert TestClient(app).post("/api/sesiones/1/liberar").status_code == 401
    assert staff_client(negocio_id=2).post("/sesiones/1/liberar").status_code == 403
    assert estado(env) == "PAGADA"
