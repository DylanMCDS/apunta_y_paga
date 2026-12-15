"""APY-092: opt-in history per business, "cuánto gasté", loyalty rewards. Fake data only (demo_data)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.routers import lealtad as router
from app.routers.webhooks import get_session
from app.services import historial
from app.services.staff_auth import Principal
from app.services.whatsapp.fake import FakeWhatsApp

NOW = datetime.now(UTC)
FROM = "5215500000001"  # Meta sends digits without "+"


def inbound(text: str, sender: str = FROM) -> dict:
    msg = {"from": sender, "type": "text", "text": {"body": text}}
    return {"entry": [{"changes": [{"value": {"messages": [msg]}}]}]}


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.SesionT(id=1, lugar_id=4, estado="ABIERTA", abierta_en=NOW))
        s.add(db.ClienteT(id=1, telefono_e164="+5215500000001", nombre_opcional="Ana", verificado_en=NOW))
        s.add(db.ClienteT(id=2, telefono_e164="+5215500000002", nombre_opcional="Luis", verificado_en=NOW))
        s.commit()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.add(db.ParticipanteT(id=2, sesion_id=1, cliente_id=2))
        s.commit()
        yield s
    engine.dispose()


def visita(s, n, cliente_id, monto, when=NOW, propina=0, estado="CERRADA"):
    """A finished visit: one session of Mesa 4 with the client's paid cobro."""
    s.add(db.SesionT(id=n, lugar_id=4, estado=estado, abierta_en=when, pagada_en=when))
    s.commit()
    s.add(db.ParticipanteT(id=n * 10, sesion_id=n, cliente_id=cliente_id))
    s.commit()
    s.add(
        db.CobroT(
            id=n, sesion_id=n, participante_id=n * 10, monto=monto, propina=propina, metodo="codi_push",
            estado="PAGADO", idempotency_key=f"k{n}", pagado_en=when,
        )
    )
    s.commit()


def say(session, text, sender=FROM):
    [(_, reply)] = FakeWhatsApp().handle_inbound(session, inbound(text, sender))
    return reply


def regla(s, cada=5, recompensa="un postre gratis"):
    n = s.get(db.NegocioT, 1)
    n.config_json = {"lealtad": {"cada": cada, "recompensa": recompensa}}
    s.add(n)
    s.commit()


def test_spent_this_month_counts_only_own_tickets(session):
    historial.consentir(session, 1, 1)
    visita(session, 10, 1, 5000)
    visita(session, 11, 1, 2500, propina=500)
    visita(session, 12, 1, 9000, when=NOW - timedelta(days=35))  # an older month
    visita(session, 13, 2, 7000)  # somebody else's ticket at the same table
    assert historial.gastado_mes(session, 1, 1, NOW) == 8000
    assert "$80.00" in say(session, "¿cuánto gasté este mes?")


def test_other_people_question_is_refused(session):
    historial.consentir(session, 1, 1)
    historial.consentir(session, 2, 1)
    visita(session, 10, 1, 5000)
    visita(session, 13, 2, 7000)
    for pregunta in (
        "cuánto gastó Luis este mes",
        "cuánto gastó +5215500000002",
        "cuánto gastó mi esposa",
        "mándame los tickets de Luis",
    ):
        reply = say(session, pregunta)
        assert "solo" in reply.lower() and "$" not in reply, pregunta


def test_my_tickets_lists_only_mine(session):
    historial.consentir(session, 1, 1)
    visita(session, 10, 1, 5000)
    visita(session, 13, 2, 7000)
    reply = say(session, "mis tickets")
    assert "$50.00" in reply and "$70.00" not in reply


def test_fifth_visit_announces_reward(session):
    historial.consentir(session, 1, 1)
    regla(session, cada=5)
    for n in range(10, 14):
        visita(session, n, 1, 1000)
        assert historial.registrar_visita(session, n, NOW) == []  # visits 1..4: nothing yet
    visita(session, 14, 1, 1000)
    [premio] = historial.registrar_visita(session, 14, NOW)
    assert premio["cliente_id"] == 1 and premio["visitas"] == 5
    assert "5ª" in premio["mensaje"] and "postre gratis" in premio["mensaje"]
    assert historial.anuncio_recompensa(session, 1, 1) == premio["mensaje"]
    assert historial.registrar_visita(session, 14, NOW) == []  # the same visit is never counted twice
    assert session.exec(select(db.ClienteNegocioT)).one().visitas == 5


def test_staff_sees_the_reward_before_the_visit_is_paid(session):
    historial.consentir(session, 1, 1)
    historial.consentir(session, 2, 1)
    regla(session, cada=3)
    for n in (10, 11):
        visita(session, n, 1, 1000)
        historial.registrar_visita(session, n, NOW)
    [proximo] = historial.proximas_recompensas(session, 1)
    assert (proximo["nombre"], proximo["visitas"]) == ("Ana", 3) and "postre gratis" in proximo["recompensa"]


def test_no_history_without_consent(session):
    visita(session, 10, 1, 5000)
    assert historial.registrar_visita(session, 10, NOW) == []
    assert session.exec(select(db.ClienteNegocioT)).all() == []  # nothing stored
    historial.consentir(session, 2, 1, acepta=False)
    visita(session, 13, 2, 7000)
    historial.registrar_visita(session, 13, NOW)
    assert session.exec(select(db.ClienteNegocioT)).one().visitas == 0
    reply = say(session, "¿cuánto gasté este mes?")
    assert "$" not in reply and "historial" in reply.lower()  # asks for the consent instead of answering


@pytest.fixture
def api(session):
    app = FastAPI()
    app.include_router(router.router)
    app.dependency_overrides[get_session] = lambda: session
    return app


@pytest.mark.parametrize(("rol", "negocio", "status"), [("dueño", 1, 200), ("operador", 1, 403), ("dueño", 2, 403)])
def test_only_managers_of_the_business_set_the_rule(api, rol, negocio, status):
    api.dependency_overrides[router.current_staff] = lambda: Principal(1, negocio, rol)
    r = TestClient(api).put(
        "/negocio/lealtad", params={"negocio_id": 1}, json={"cada": 5, "recompensa": "un café"}
    )
    assert r.status_code == status
    if status == 200:
        got = TestClient(api).get("/negocio/lealtad", params={"negocio_id": 1}).json()
        assert got == {"cada": 5, "recompensa": "un café"}


def test_rule_is_validated(api):
    api.dependency_overrides[router.current_staff] = lambda: Principal(1, 1, "dueño")
    r = TestClient(api).put("/negocio/lealtad", params={"negocio_id": 1}, json={"cada": 0, "recompensa": "x"})
    assert r.status_code == 422
