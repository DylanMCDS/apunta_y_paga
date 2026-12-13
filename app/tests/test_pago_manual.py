from typing import Literal

import pytest
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.services import realtime
from app.services.pago_manual import mark_paid


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(db.NegocioT(id=1, nombre="Taquería", giro="taquería"))
        session.add(db.LugarT(id=1, negocio_id=1, nombre="Mesa", plano_x=0, plano_y=0))
        session.add(db.PersonalT(id=1, negocio_id=1, nombre="Operadora"))
        session.add(db.SesionT(id=1, lugar_id=1, estado="COBRANDO"))
        for person_id in (1, 2):
            session.add(db.ClienteT(id=person_id, telefono_e164=f"demo-{person_id}"))
            session.add(
                db.ParticipanteT(id=person_id, sesion_id=1, cliente_id=person_id)
            )
        session.commit()
        yield session
    engine.dispose()


def add_share(session: Session, person_id: int, *, paid: bool = False) -> int:
    session.add(
        db.CobroT(
            id=person_id,
            sesion_id=1,
            participante_id=person_id,
            monto=1500,
            propina=150,
            metodo="codi_push",
            estado="PAGADO" if paid else "CREADO",
            pey_referencia=f"demo-{person_id}" if paid else None,
            idempotency_key=f"share-{person_id}",
        )
    )
    session.commit()
    return person_id


def pay(
    session: Session,
    cobro_id: int,
    metodo: Literal["efectivo", "terminal"] = "efectivo",
):
    return mark_paid(session, cobro_id, metodo, negocio_id=1, personal_id=1)


def test_cash_marks_cobro_paid_and_audits(session):
    cobro_id = add_share(session, 1)
    subscription = realtime.subscribe("negocio:1")
    try:
        cobro = pay(session, cobro_id)
        event = subscription.queue.get_nowait()
    finally:
        subscription.close()

    assert cobro is not None
    assert event["tipo"] == "cobro_pagado"
    assert event["detalle"]["cobro_id"] == cobro.id
    assert (cobro.estado, cobro.metodo, cobro.creado_por_personal_id) == (
        "PAGADO",
        "efectivo",
        1,
    )
    assert cobro.pagado_en is not None
    move = session.exec(select(db.MovimientoT)).one()
    assert (move.cobro_id, move.tipo, move.monto, move.actor) == (
        cobro.id,
        "cobro_pagado",
        1650,
        "personal:1",
    )
    audit = session.exec(select(db.AuditoriaT)).one()
    assert (audit.negocio_id, audit.actor, audit.accion) == (
        1,
        "personal:1",
        "cobro_pagado",
    )
    assert audit.detalle["cobro_id"] == cobro.id
    assert audit.detalle["metodo"] == "efectivo"
    assert session.get(db.SesionT, 1).estado == "PARCIAL"


def test_already_paid_cobro_is_refused(session):
    cobro_id = add_share(session, 1, paid=True)

    with pytest.raises(ValueError, match="ya está pagado"):
        pay(session, cobro_id, "terminal")

    assert session.get(db.CobroT, cobro_id).metodo == "codi_push"
    assert session.exec(select(db.MovimientoT)).all() == []
    assert session.exec(select(db.AuditoriaT)).all() == []


def test_session_paid_when_last_share_is_cash(session):
    add_share(session, 1, paid=True)
    pay(session, add_share(session, 2))

    sesion = session.get(db.SesionT, 1)
    assert sesion.estado == "PAGADA"
    assert sesion.pagada_en is not None


def test_zero_balance_participant_does_not_keep_session_open(session):
    sesion = session.get(db.SesionT, 1)
    sesion.modo_division = "por_consumo"
    session.add(
        db.CargoT(
            sesion_id=1,
            producto_id=1,
            cantidad=1,
            precio_unitario_congelado=1500,
            asignado_a=[1],
        )
    )
    pay(session, add_share(session, 1))

    assert session.get(db.SesionT, 1).estado == "PAGADA"
    assert session.get(db.CobroT, 2) is None
