"""APY-073: WhatsApp commands cuenta / pagar / mesero / ayuda. Fake data only (demo_data)."""

from datetime import UTC, datetime

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.services import realtime
from app.services.whatsapp.fake import FakeWhatsApp

FROM = "5215500000001"  # Meta sends digits without "+"
STRANGER = "5215500000099"
BASE = "https://apunta.example.com"


def inbound(text: str, sender: str = FROM) -> dict:
    msg = {"from": sender, "type": "text", "text": {"body": text}}
    return {"entry": [{"changes": [{"value": {"messages": [msg]}}]}]}


@pytest.fixture
def session(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", BASE)
    get_settings.cache_clear()
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(eng)
    with Session(eng) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.LetreroT(qr_token="tok-mesa4", lugar_id=4, marker_id=4))
        s.add(db.SesionT(id=1, lugar_id=4, estado="ABIERTA", abierta_en=datetime.now(UTC)))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=9200))
        for i, tel in ((1, "+5215500000001"), (2, "+5215500000002")):
            s.add(db.ClienteT(id=i, telefono_e164=tel, verificado_en=datetime.now(UTC)))
        s.commit()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.add(db.ParticipanteT(id=2, sesion_id=1, cliente_id=2))
        s.add(db.CargoT(sesion_id=1, producto_id=1, cantidad=2, precio_unitario_congelado=9200))
        s.commit()
        yield s
    get_settings.cache_clear()


def say(session, text: str, sender: str = FROM) -> str:
    [(to, reply)] = FakeWhatsApp().handle_inbound(session, inbound(text, sender))
    assert to == "+" + sender
    return reply


@pytest.mark.parametrize("text", ["cuenta", "¿Cuánto llevamos?", "CUENTA"])
def test_cuenta_replies_live_bill_with_absolute_link(session, text):
    reply = say(session, text)
    assert "Taco" in reply and "184.00" in reply
    assert f"{BASE}/l/tok-mesa4" in reply
    assert session.get(db.SesionT, 1).estado == "ABIERTA"  # reading the bill changes nothing


def test_la_cuenta_requests_bill_and_map_blinks(session):
    sub = realtime.subscribe("negocio:1")
    try:
        reply = say(session, "La cuenta, por favor")
        assert session.get(db.SesionT, 1).estado == "CUENTA_PEDIDA"
        event = sub.queue.get_nowait()
        assert event["tipo"] == "cuenta_pedida" and event["topic"] == "negocio:1"
        assert f"{BASE}/pago/1" in reply
    finally:
        sub.close()


def test_pagar_replies_share_and_pago_link(session):
    reply = say(session, "pagar")
    assert "92.00" in reply  # 18400 split in two, no tip by default
    assert f"{BASE}/pago/1" in reply


def test_mesero_raises_alert(session):
    reply = say(session, "mesero")
    alerts = session.exec(select(db.AlertaT)).all()
    assert [a.tipo for a in alerts] == ["llamar_mesero"]
    assert "mesero" in reply.lower()
    say(session, "Mesero")  # already waiting: no flood
    assert len(session.exec(select(db.AlertaT)).all()) == 1


def test_sender_without_session_gets_help(session):
    reply = say(session, "cuenta", STRANGER)
    assert "QR" in reply
    assert session.get(db.SesionT, 1).estado == "ABIERTA"
    assert not session.exec(select(db.AlertaT)).all()


def test_ayuda_lists_commands(session):
    reply = say(session, "ayuda")
    for word in ("cuenta", "pagar", "mesero"):
        assert word in reply
