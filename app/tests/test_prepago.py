"""APY-096: prepago de bar (modo_prepago): pedido espera pago, depósito abre tab con límite, cierre y staff-only. Fake data only (demo_data)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.main import app
from app.routers import prepago as router
from app.services import prepago as service
from app.services.staff_auth import Principal

T0 = datetime(2026, 12, 14, 21, 0, tzinfo=UTC)  # frozen clock
DUENO = Principal(personal_id=1, negocio_id=1, rol="dueño")
OPERADOR = Principal(personal_id=2, negocio_id=1, rol="operador")
AJENO = Principal(personal_id=3, negocio_id=2, rol="dueño")


@pytest.fixture
def env():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="Bar Norte", giro="bar", config_json={"modo_prepago": True}))
        s.add(db.NegocioT(id=2, nombre="Bar Sur", giro="bar", config_json={"modo_prepago": True}))
        s.add(db.LugarT(id=1, negocio_id=1, nombre="Barra 1", plano_x=1, plano_y=1, tipo="barra"))
        s.add(db.LugarT(id=2, negocio_id=2, nombre="Barra 9", plano_x=1, plano_y=1, tipo="barra"))
        s.add(db.ClienteT(id=1, telefono_e164="+5215500000001", verificado_en=T0))
        s.commit()
        s.add(db.SesionT(id=1, lugar_id=1, estado="ABIERTA", abierta_en=T0))
        s.add(db.SesionT(id=2, lugar_id=2, estado="ABIERTA", abierta_en=T0))
        s.commit()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.commit()
        s.add(db.CobroT(id=1, sesion_id=1, participante_id=1, monto=50000, metodo="efectivo",
                        estado="PAGADO", idempotency_key="dep-1", pagado_en=T0))
        s.add(db.CobroT(id=2, sesion_id=1, participante_id=1, monto=9200, metodo="efectivo",
                        estado="ENVIADO", idempotency_key="ped-2"))
        s.commit()
    yield engine


def client_as(engine, staff):
    def session_override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[router.get_session] = session_override
    app.dependency_overrides[router.get_staff] = lambda: staff
    return TestClient(app)


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    app.dependency_overrides.clear()


def test_prepaid_order_waits_for_payment(env):
    with Session(env) as s:
        espera = service.puede_aceptar(s, 1, 1, 9200, cobro_id=2)
        assert espera.ok is False
        assert espera.estado == "espera_pago"
        assert service.puede_aceptar(s, 1, 1, 9200).ok is False  # no cobro, no tab: waits

        cobro = s.get(db.CobroT, 2)
        cobro.estado = "PAGADO"
        s.add(cobro)
        s.commit()
        pagado = service.puede_aceptar(s, 1, 1, 9200, cobro_id=2)
        assert pagado.ok is True
        assert pagado.estado == "aceptable"


def test_deposit_sets_tab_limit(env):
    with Session(env) as s:
        with pytest.raises(service.PrepagoRefused) as no_pagado:
            service.abrir_tab(s, 1, 1, cobro_id=2, actor="personal:1", now=T0)
        assert no_pagado.value.status == 409  # an unpaid cobro opens no tab

        service.abrir_tab(s, 1, 1, cobro_id=1, actor="personal:1", now=T0)
        estado = service.estado_tab(s, 1, 1)
        assert estado["limite"] == 50000
        assert estado["consumido"] == 0
        assert estado["restante"] == 50000

        with pytest.raises(service.PrepagoRefused) as duplicado:
            service.abrir_tab(s, 1, 1, cobro_id=1, actor="personal:1", now=T0)
        assert duplicado.value.status == 409  # one tab per session


def test_limit_blocks_new_cargos_and_alerts(env):
    with Session(env) as s:
        service.abrir_tab(s, 1, 1, cobro_id=1, actor="personal:1", now=T0)
        assert service.registrar_cargo_en_tab(s, 1, 1, 30000, "personal:1", T0) == 20000

        with pytest.raises(service.PrepagoRefused) as tope:
            service.registrar_cargo_en_tab(s, 1, 1, 25000, "personal:1", T0)
        assert tope.value.status == 409
        assert service.estado_tab(s, 1, 1)["consumido"] == 30000  # the refused cargo left no trace
        assert service.puede_aceptar(s, 1, 1, 25000).estado == "limite_alcanzado"

        assert service.registrar_cargo_en_tab(s, 1, 1, 20000, "personal:1", T0) == 0  # limit reached
        with pytest.raises(service.PrepagoRefused):
            service.registrar_cargo_en_tab(s, 1, 1, 1000, "personal:1", T0)

    with Session(env) as s:
        alertas = s.exec(select(db.AlertaT).where(db.AlertaT.tipo == "limite_tab_prepago")).all()
        assert len(alertas) == 1  # one open alert, not one per refused attempt
        assert alertas[0].sesion_id == 1
        assert alertas[0].negocio_id == 1
        assert alertas[0].atendida_en is None


def test_remaining_deposit_is_refunded_at_close(env):
    with Session(env) as s:
        service.abrir_tab(s, 1, 1, cobro_id=1, actor="personal:1", now=T0)
        service.registrar_cargo_en_tab(s, 1, 1, 32000, "personal:1", T0)
        cierre = service.cerrar_tab(s, 1, 1, personal_id=1, now=T0)
        assert cierre["consumido"] == 32000
        assert cierre["devolucion"] == 18000
        assert cierre["saldo_a_cobrar"] == 0

    with Session(env) as s:
        devoluciones = s.exec(
            select(db.MovimientoT).where(db.MovimientoT.cobro_id == 1, db.MovimientoT.tipo == "devolucion")
        ).all()
        assert [m.monto for m in devoluciones] == [18000]
        assert service.estado_tab(s, 1, 1)["cerrado"] is True
        with pytest.raises(service.PrepagoRefused):
            service.cerrar_tab(s, 1, 1, personal_id=1, now=T0)  # closing twice is refused
        with pytest.raises(service.PrepagoRefused):
            service.registrar_cargo_en_tab(s, 1, 1, 100, "personal:1", T0)  # closed tab takes no cargos


def test_business_without_modo_prepago_is_unaffected(env):
    with Session(env) as s:
        negocio = s.get(db.NegocioT, 1)
        negocio.config_json = {}
        s.add(negocio)
        s.commit()

        decision = service.puede_aceptar(s, 1, 1, 999999)
        assert decision.ok is True
        assert decision.estado == "aceptable"
        with pytest.raises(service.PrepagoRefused):
            service.abrir_tab(s, 1, 1, cobro_id=1, actor="personal:1", now=T0)

    with Session(env) as s:
        assert s.exec(select(service.TabPrepagoT)).all() == []
        assert s.exec(select(db.AlertaT)).all() == []


def test_staff_only_authorization(env):
    tab_path = "/negocio/1/sesiones/1/prepago/tab"

    assert client_as(env, None).get(tab_path).status_code == 401  # anonymous

    assert client_as(env, AJENO).get(tab_path).status_code == 403  # staff of another business

    operador = client_as(env, OPERADOR)
    assert operador.put("/negocio/1/prepago/modo", json={"activo": False}).status_code == 403
    assert operador.post("/negocio/1/sesiones/1/prepago/cierre").status_code == 403  # money: managers only

    dueno = client_as(env, DUENO)
    assert dueno.post(tab_path, json={"cobro_id": 1}).status_code == 200
    assert dueno.post("/negocio/1/sesiones/1/prepago/cargos", json={"monto": 1000}).status_code == 200
    assert dueno.get(tab_path).json()["restante"] == 49000
    assert dueno.post("/negocio/1/sesiones/1/prepago/cierre").status_code == 200
