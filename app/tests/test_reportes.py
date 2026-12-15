"""APY-091: the daily close (corte) from the ledger only. Fake data only (demo_data)."""

from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.routers import reportes as router
from app.routers.webhooks import get_session
from app.services import reportes
from app.services.staff_auth import Principal
from app.services.whatsapp.commands import Context, dispatch
from app.services.whatsapp.commands import corte as corte_command
from app.services.whatsapp.fake import FakeWhatsApp

FECHA = date(2026, 12, 14)
NOON = datetime(2026, 12, 14, 18, 0, tzinfo=UTC)  # 12:00 in Mexico City
DUENO = "+5215500000099"


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.NegocioT(id=2, nombre="Otro", giro="cafe"))
        s.add(db.LugarT(id=1, negocio_id=1, nombre="Mesa 1", plano_x=0, plano_y=0))
        s.add(db.LugarT(id=2, negocio_id=2, nombre="Mesa A", plano_x=0, plano_y=0))
        s.add(db.PersonalT(id=1, negocio_id=1, nombre="Ana", rol="dueño", telefono=DUENO))
        s.add(db.PersonalT(id=2, negocio_id=1, nombre="Beto", rol="operador", telefono="+5215500000002"))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=2500))
        s.add(db.ProductoT(id=2, negocio_id=1, nombre="Refresco", tipo="bebida", precio_base=2000))
        s.commit()
        yield s
    engine.dispose()


def pay(s, n, monto, metodo, when=NOON, *, por=None, propina=0, lugar=1, estado="PAGADA"):
    """One paid session with one paid cobro and its ledger row."""
    s.add(db.SesionT(id=n, lugar_id=lugar, estado=estado, abierta_en=when, pagada_en=when))
    s.add(db.ClienteT(id=n, telefono_e164=f"+52155000100{n:02d}"))
    s.commit()
    s.add(db.ParticipanteT(id=n, sesion_id=n, cliente_id=n))
    s.commit()
    s.add(
        db.CobroT(
            id=n, sesion_id=n, participante_id=n, monto=monto, propina=propina, metodo=metodo,
            estado="PAGADO", idempotency_key=f"k{n}", pagado_en=when, creado_por_personal_id=por,
        )
    )
    s.commit()
    s.add(db.MovimientoT(cobro_id=n, tipo="cobro_pagado", monto=monto + propina, actor="pey"))
    s.commit()


def test_corte_totals_match_ledger(session):
    pay(session, 1, 10000, "codi_push")
    pay(session, 2, 5000, "link", propina=500)
    pay(session, 3, 99900, "codi_push", when=NOON - timedelta(days=1))  # yesterday: not in the corte
    pay(session, 4, 7000, "codi_push", lugar=2)  # another business: never counted
    session.add(db.CargoT(sesion_id=1, producto_id=1, cantidad=4, precio_unitario_congelado=2500))
    session.add(db.CargoT(sesion_id=2, producto_id=2, cantidad=2, precio_unitario_congelado=2000))
    session.commit()
    c = reportes.corte(session, 1, FECHA)
    ledger = sum(
        session.exec(
            select(db.MovimientoT.monto)
            .join(db.CobroT, db.CobroT.id == db.MovimientoT.cobro_id)
            .where(db.CobroT.id.in_((1, 2)), db.MovimientoT.tipo == "cobro_pagado")
        )
    )
    assert c["ventas_cents"] == ledger == 15500
    assert c["sesiones"] == 2
    assert c["ticket_promedio_cents"] == 7750
    assert c["propinas_cents"] == 500
    assert c["top_productos"][0] == {"producto": "Taco", "cantidad": 4, "ventas_cents": 10000}
    assert reportes.corte(session, 1, FECHA - timedelta(days=1))["ventas_cents"] == 99900


def test_split_by_method_percentages(session):
    pay(session, 1, 5000, "codi_push")
    pay(session, 2, 3000, "link")
    pay(session, 3, 2000, "efectivo", por=1)
    por = reportes.corte(session, 1, FECHA)["por_metodo"]
    assert por["codi"] == {"monto_cents": 5000, "pct": 50.0}
    assert por["tarjeta"] == {"monto_cents": 3000, "pct": 30.0}
    assert por["efectivo"] == {"monto_cents": 2000, "pct": 20.0}
    assert por["terminal"] == {"monto_cents": 0, "pct": 0.0}


def test_per_employee_cash_total(session):
    pay(session, 1, 1500, "efectivo", por=2)
    pay(session, 2, 500, "efectivo", por=2)
    pay(session, 3, 4000, "terminal", por=1)
    pay(session, 4, 9000, "codi_push")
    session.add(db.AuditoriaT(negocio_id=1, actor="Beto", accion="cargo.cancelado", detalle={}, creado_en=NOON))
    session.add(db.AuditoriaT(negocio_id=1, actor="Beto", accion="cargo.cancelado", detalle={}, creado_en=NOON))
    session.add(db.AuditoriaT(negocio_id=1, actor="Ana", accion="cargo.cancelado", detalle={}, creado_en=NOON - timedelta(days=1)))
    session.commit()
    por = {e["nombre"]: e for e in reportes.corte(session, 1, FECHA)["empleados"]}
    assert por["Beto"]["efectivo_cents"] == 2000 and por["Beto"]["cancelaciones"] == 2
    assert por["Ana"]["terminal_cents"] == 4000 and por["Ana"]["cancelaciones"] == 0


def test_owner_command_corte_replies_summary(session):
    pay(session, 1, 12345, "codi_push")
    reply = corte_command.responder(session, DUENO, "corte por favor", NOON)
    assert "$123.45" in reply and "Ventas" in reply
    assert "solo" in corte_command.responder(session, "+5215500000002", "corte", NOON).lower()  # an operator
    assert corte_command.responder(session, "+5215599999999", "corte", NOON) is None  # a stranger: not our business
    assert corte_command.responder(session, DUENO, "hola", NOON) is None
    # through the bot dispatcher too, when the owner happens to sit in an open table
    cliente = session.exec(select(db.ClienteT)).first()
    ctx = Context(session, DUENO, "corte", cliente, session.get(db.ParticipanteT, 1), session.get(db.SesionT, 1), session.get(db.LugarT, 1))
    assert "Ventas" in dispatch(ctx)


def test_closing_summary_goes_to_managers_once_a_day(session):
    pay(session, 1, 12345, "codi_push")
    session.get(db.NegocioT, 1).config_json = {"corte_whatsapp": True}
    session.commit()
    wa = FakeWhatsApp()
    assert corte_command.enviar_cierre(session, wa, 1, FECHA) == 1
    assert [to for to, _ in wa.sent] == [DUENO]  # the operator is not a manager
    assert corte_command.enviar_cierre(session, wa, 1, FECHA) == 0  # same day: not again
    assert len(wa.sent) == 1


def test_closing_summary_is_off_unless_the_owner_asked(session):
    wa = FakeWhatsApp()
    assert corte_command.enviar_cierre(session, wa, 1, FECHA) == 0 and wa.sent == []


@pytest.fixture
def api(session):
    app = FastAPI()
    app.include_router(router.router)
    app.dependency_overrides[get_session] = lambda: session
    pay(session, 1, 12345, "codi_push")
    return app


@pytest.mark.parametrize(
    ("rol", "negocio", "status"),
    [("dueño", 1, 200), ("encargado", 1, 200), ("operador", 1, 403), ("dueño", 2, 403)],
)
def test_endpoint_is_for_managers_of_that_business(api, rol, negocio, status):
    api.dependency_overrides[router.current_staff] = lambda: Principal(1, negocio, rol)
    r = TestClient(api).get("/reportes/corte", params={"negocio_id": 1, "fecha": FECHA.isoformat()})
    assert r.status_code == status
    if status == 200:
        assert r.json()["ventas_cents"] == 12345


def test_endpoint_rejects_a_bad_date(api):
    api.dependency_overrides[router.current_staff] = lambda: Principal(1, 1, "dueño")
    assert TestClient(api).get("/reportes/corte", params={"negocio_id": 1, "fecha": "ayer"}).status_code == 422
