"""APY-074: ticket by WhatsApp after a paid cobro, star rating, private reviews. Fake data only (demo_data)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import webhooks
from app.services import ledger, notificaciones
from app.services.pey.webhook import Payment
from app.services.whatsapp.fake import FakeWhatsApp

BASE = "https://apunta.example.com"
PHONE = "+5215500000001"
GOOGLE = "https://g.page/r/el-fogon/review"


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", BASE)
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(
            db.NegocioT(
                id=1, nombre="El Fogón", giro="taqueria", config_json={"google_resena_url": GOOGLE}
            )
        )
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.SesionT(id=1, lugar_id=4, estado="COBRANDO"))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=9200))
        s.add(db.ClienteT(id=1, telefono_e164=PHONE, acepta_whatsapp=True))
        s.add(db.ClienteT(id=2, telefono_e164="+5215500000002", acepta_whatsapp=None))
        s.commit()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.add(db.ParticipanteT(id=2, sesion_id=1, cliente_id=2))
        s.add(db.CargoT(sesion_id=1, producto_id=1, cantidad=2, precio_unitario_congelado=9200))
        for pid, ref in ((1, "ref-1"), (2, "ref-2")):
            s.add(
                db.CobroT(
                    id=pid, sesion_id=1, participante_id=pid, monto=9200, propina=920,
                    metodo="codi_push", estado="ENVIADO", pey_referencia=ref,
                    idempotency_key=f"k{pid}",
                )
            )
        s.commit()
        yield s
    get_settings.cache_clear()


def pay(session, cobro_id: int, wa) -> None:
    """The real path: pey confirms the payment and apply_payment mutates the session."""
    ref = session.get(db.CobroT, cobro_id).pey_referencia
    events = ledger.apply_payment(
        session, 1, Payment(referencia=ref, amount_cents=10120), wa=wa
    )
    assert events
    session.commit()


def test_paid_cobro_sends_ticket_once(env):
    wa = FakeWhatsApp()
    pay(env, 1, wa)
    [(to, ticket), (to2, ask)] = wa.sent
    assert to == to2 == PHONE
    for part in ("Taco", "92.00", "9.20", "101.20", "ref-1", f"{BASE}/pago/1"):
        assert part in ticket
    assert "1 a 5" in ask  # the star request follows the ticket
    # The same cobro again (webhook retry) never sends a second ticket.
    assert notificaciones.enviar_ticket(env, env.get(db.CobroT, 1), wa) is False
    assert len(wa.sent) == 2


def test_no_ticket_without_consent(env):
    wa = FakeWhatsApp()
    pay(env, 2, wa)  # cliente 2 never opted in (acepta_whatsapp is None)
    assert wa.sent == []
    assert env.exec(select(db.NotificacionT)).all() == []


def test_high_rating_gets_review_link(env):
    wa = FakeWhatsApp()
    pay(env, 1, wa)
    reply = notificaciones.calificar(env, 1, 5, wa=wa)
    assert GOOGLE in reply
    assert env.exec(select(db.ResenaT)).all() == []  # public reviews live at Google, not here


def test_low_rating_is_private_to_owner(env):
    wa = FakeWhatsApp()
    pay(env, 1, wa)
    reply = notificaciones.calificar(env, 1, 2, "El mesero tardó", wa=wa)
    assert GOOGLE not in reply
    [row] = env.exec(select(db.ResenaT)).all()
    assert (row.negocio_id, row.estrellas, row.comentario) == (1, 2, "El mesero tardó")

    def override():
        yield env

    app.dependency_overrides[webhooks.get_session] = override
    try:
        body = TestClient(app).get("/negocio/resenas").json()
    finally:
        app.dependency_overrides.clear()
    assert [(r["estrellas"], r["comentario"]) for r in body] == [(2, "El mesero tardó")]
