"""APY-052: llamar mesero, "se fueron sin pagar" alerts and disputes. Fake data only (demo_data)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.main import app
from app.routers import alertas
from app.services import alertas as service
from app.services import realtime

T0 = datetime(2026, 12, 13, 20, 0, tzinfo=UTC)  # frozen clock
CONFIG = {"alertas": {"cuenta_pedida_min": 10, "paginas_cerradas_min": 5, "sin_actividad_min": 20, "limite_consumo": 50000}}


@pytest.fixture
def env():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria", config_json=CONFIG))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.SesionT(id=1, lugar_id=4, estado="ABIERTA", abierta_en=T0 - timedelta(hours=1)))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=9200))
        s.add(db.ClienteT(id=1, telefono_e164="+5215500000001", verificado_en=T0))
        s.commit()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.add(db.CargoT(sesion_id=1, producto_id=1, cantidad=2, precio_unitario_congelado=9200))
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[alertas.get_session] = override
    app.dependency_overrides[alertas.get_staff] = lambda: 1
    service.reset_presence()
    yield engine
    app.dependency_overrides.clear()


def tipos(engine) -> list[str]:
    with Session(engine) as s:
        return sorted(a.tipo for a in s.exec(select(db.AlertaT)))


def test_llamar_publishes_alert(env):
    sub = realtime.subscribe("negocio:1")
    try:
        r = TestClient(app).post("/sesiones/1/llamar", json={"motivo": "más servilletas"})
        assert r.status_code == 201
        event = sub.queue.get_nowait()
        assert event["tipo"] == "alerta" and event["topic"] == "negocio:1"
        assert event["detalle"]["motivo"] == "más servilletas"
    finally:
        sub.close()
    assert tipos(env) == ["llamar_mesero"]
    assert TestClient(app).post("/sesiones/99/llamar", json={}).status_code == 404


def test_unpaid_after_asking_raises_alert(env):
    with Session(env) as s:
        sesion = s.get(db.SesionT, 1)
        sesion.estado, sesion.cuenta_pedida_en = "CUENTA_PEDIDA", T0
        s.add(sesion)
        s.commit()
        assert service.scan(s, T0 + timedelta(minutes=9)) == []
        raised = service.scan(s, T0 + timedelta(minutes=11))
        assert [a.tipo for a in raised] == ["pidio_cuenta_sin_pagar"]
        assert service.scan(s, T0 + timedelta(minutes=12)) == []  # one open alert per signal


def test_all_pages_closed_with_balance_raises_alert(env):
    service.presence_open(1, T0 - timedelta(minutes=30))
    service.presence_open(1, T0 - timedelta(minutes=30))
    service.presence_close(1, T0)
    with Session(env) as s:
        assert service.scan(s, T0 + timedelta(minutes=10)) == []  # one page is still open
        service.presence_close(1, T0 + timedelta(minutes=10))
        assert service.scan(s, T0 + timedelta(minutes=14)) == []
        raised = service.scan(s, T0 + timedelta(minutes=16))
        assert "paginas_cerradas_con_saldo" in [a.tipo for a in raised]


def test_session_over_limite_consumo_raises_alert(env):
    with Session(env) as s:
        s.add(db.CargoT(sesion_id=1, producto_id=1, cantidad=4, precio_unitario_congelado=9200))
        s.commit()
        service.touch(1, T0)
        raised = service.scan(s, T0 + timedelta(minutes=1))
        assert [a.tipo for a in raised] == ["limite_consumo"]


def test_atender_marks_alert_and_needs_staff(env):
    client = TestClient(app)
    client.post("/sesiones/1/llamar", json={})
    r = client.post("/alertas/1/atender")
    assert r.status_code == 200
    with Session(env) as s:
        assert s.get(db.AlertaT, 1).atendida_en is not None
    app.dependency_overrides[alertas.get_staff] = lambda: None
    assert client.post("/alertas/1/atender").status_code == 403


def test_dispute_condonar_writes_ajuste(env):
    client = TestClient(app)
    assert client.post("/sesiones/1/disputa", json={"motivo": "se fue sin pagar"}).status_code == 200
    with Session(env) as s:
        assert s.get(db.SesionT, 1).estado == "EN_DISPUTA"
    assert client.post("/sesiones/1/resolver", json={"resolucion": "condonar"}).status_code == 200
    with Session(env) as s:
        movimientos = list(s.exec(select(db.MovimientoT)))
        assert [(m.tipo, m.monto, m.actor) for m in movimientos] == [("ajuste", 18400, "staff:1")]
        assert s.get(db.SesionT, 1).estado == "PAGADA"
        acciones = [a.accion for a in s.exec(select(db.AuditoriaT))]
        assert "sesion.disputa" in acciones and "sesion.resolver.condonar" in acciones
    assert client.post("/sesiones/1/resolver", json={"resolucion": "perdida"}).status_code == 409


def test_resolver_refused_while_a_payment_is_in_flight(env):
    client = TestClient(app)
    assert client.post("/sesiones/1/disputa", json={"motivo": "se fue"}).status_code == 200
    with Session(env) as s:
        s.add(db.CobroT(sesion_id=1, participante_id=1, monto=18400, metodo="codi", estado="ENVIADO", idempotency_key="k1"))
        s.commit()
    assert client.post("/sesiones/1/resolver", json={"resolucion": "condonar"}).status_code == 409
    with Session(env) as s:
        assert list(s.exec(select(db.MovimientoT))) == []
        assert s.get(db.SesionT, 1).estado == "EN_DISPUTA"


def test_llamar_requires_membership_of_the_session(env):
    from app.services import mesa

    app.dependency_overrides[alertas.get_staff] = lambda: None  # a customer, not staff
    with Session(env) as s:
        s.add(db.ClienteT(id=2, telefono_e164="+5215500000002", verificado_en=T0))
        s.commit()
    anon = TestClient(app).post("/sesiones/1/llamar", json={})
    stranger = TestClient(app, cookies={"apy_cliente": mesa.sign_cookie(2)}).post("/sesiones/1/llamar", json={})
    assert anon.status_code == 401 and stranger.status_code == 403
    assert tipos(env) == []
    member = TestClient(app, cookies={"apy_cliente": mesa.sign_cookie(1)}).post("/sesiones/1/llamar", json={})
    assert member.status_code == 201
    assert tipos(env) == ["llamar_mesero"]
