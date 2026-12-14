"""APY-124: a WhatsApp join goes through participantes.join_by_phone (approval rules). Fake data only."""

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.services import participantes
from app.services.whatsapp import port

HOST = "5215500000001"
GUEST = "5215500000002"


def payload(text: str, sender: str) -> dict:
    msg = {"from": sender, "type": "text", "text": {"body": text}}
    return {"entry": [{"changes": [{"value": {"messages": [msg]}}]}]}


@pytest.fixture
def session():
    eng = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(eng)
    with Session(eng) as s:
        s.add(
            db.NegocioT(
                id=1, nombre="El Fogón", giro="taqueria", config_json={"requiere_aprobacion": True}
            )
        )
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.LetreroT(qr_token="tok-mesa4", lugar_id=4, marker_id=4))
        s.commit()
        yield s


def estados(session: Session) -> dict[str, str]:
    rows = session.exec(
        select(db.ClienteT.telefono_e164, db.ParticipanteT.estado).where(
            db.ParticipanteT.cliente_id == db.ClienteT.id
        )
    ).all()
    return dict(rows)


def test_whatsapp_join_is_pending_until_host_approves(session):
    port.process_inbound(session, payload("tok-mesa4", HOST))
    port.process_inbound(session, payload("tok-mesa4", GUEST))
    assert estados(session) == {"+" + HOST: "activo", "+" + GUEST: "pendiente"}


def test_whatsapp_join_uses_join_by_phone(session, monkeypatch):
    calls = []
    real = participantes.join_by_phone

    def spy(sess, lugar_id, phone):
        calls.append((lugar_id, phone))
        return real(sess, lugar_id, phone)

    monkeypatch.setattr(participantes, "join_by_phone", spy)
    port.process_inbound(session, payload("tok-mesa4", HOST))
    assert calls == [(4, "+" + HOST)]


@pytest.mark.parametrize("estado", ["rechazado", "removido"])
def test_whatsapp_rejoin_after_reject_or_remove_is_not_welcomed(session, estado):
    port.process_inbound(session, payload("tok-mesa4", HOST))
    port.process_inbound(session, payload("tok-mesa4", GUEST))
    guest = session.exec(
        select(db.ParticipanteT)
        .join(db.ClienteT, db.ClienteT.id == db.ParticipanteT.cliente_id)
        .where(db.ClienteT.telefono_e164 == "+" + GUEST)
    ).one()
    guest.estado = estado
    session.add(guest)
    session.commit()
    ((_, text),) = port.process_inbound(session, payload("tok-mesa4", GUEST))
    assert "Ya estás en la mesa" not in text
    assert estados(session)["+" + GUEST] == estado
