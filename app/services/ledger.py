"""Applies a confirmed pey payment: cobro ENVIADO -> PAGADO, append-only movimiento, sesion state."""

import logging

from sqlmodel import Session, select

from app import db
from app.services import realtime
from app.services.pey.webhook import Payment
from app.services.states import InvalidTransition, transition_cobro, transition_sesion


def _publish(
    negocio_id: int, sesion_id: int, estado: str, tipo: str, detalle: dict
) -> None:
    for topic in (f"sesion:{sesion_id}", f"negocio:{negocio_id}"):
        realtime.publish(
            topic,
            {
                "tipo": tipo,
                "topic": topic,
                "sesion_id": sesion_id,
                "estado": estado,
                "detalle": detalle,
            },
        )


def apply_payment(
    session: Session, negocio_id: int, payment: Payment, wa=None
) -> list[tuple] | None:
    """Mutate the session (caller commits). Returns events to publish after commit, or None."""
    cobro = session.exec(
        select(db.CobroT).where(db.CobroT.pey_referencia == payment.referencia)
    ).first()
    if cobro is None or cobro.estado != "ENVIADO":
        return None
    sesion = session.get(db.SesionT, cobro.sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id)
    if lugar.negocio_id != negocio_id:
        return None
    if payment.amount_cents not in (cobro.monto, cobro.monto + cobro.propina):
        return None
    try:
        cobro.estado = transition_cobro(cobro.estado, "PAGADO")
    except InvalidTransition:
        return None
    session.add(
        db.MovimientoT(
            cobro_id=cobro.id,
            tipo="cobro_pagado",
            monto=payment.amount_cents,
            actor="pey",
        )
    )
    cobros = session.exec(
        select(db.CobroT).where(db.CobroT.sesion_id == sesion.id)
    ).all()
    all_paid = all(
        c.estado == "PAGADO" for c in cobros
    )  # cobro above is already PAGADO
    payer = session.get(db.ParticipanteT, cobro.participante_id)
    if payer is not None and payer.estado == "activo":  # paid: leaves the table (APY-056)
        payer.estado = "inactivo"
        session.add(payer)
    try:  # a ticket that fails to send never blocks the payment
        from app.services import (
            notificaciones,  # local: keeps ledger importable on its own
        )
        from app.services.whatsapp import get_whatsapp

        notificaciones.enviar_ticket(session, cobro, wa or get_whatsapp())
    except Exception:
        logging.getLogger(__name__).exception("ticket for cobro %s not sent", cobro.id)
    # Someone who has not been charged yet (pays their own share later) keeps the session PARCIAL.
    charged = {c.participante_id for c in cobros}
    if all_paid:
        from app.services import mi_parte  # local: mi_parte imports this module
        from app.services.cuenta import shares

        cargos = list(session.exec(select(db.CargoT).where(db.CargoT.sesion_id == sesion.id)))
        keys = [str(i) for i in mi_parte.split_keys(session, sesion.id)]
        owed = shares(cargos, sesion.propina_pct, keys, por_consumo=sesion.modo_division == "por_consumo")
        pending = session.exec(
            select(db.ParticipanteT.id).where(
                db.ParticipanteT.sesion_id == sesion.id,
                db.ParticipanteT.estado == "activo",
                db.ParticipanteT.id.not_in(charged),
            )
        ).all()
        if any(owed.get(str(pid), 0) > 0 for pid in pending):  # zero-share people never block
            all_paid = False
    target = "PAGADA" if all_paid else "PARCIAL"
    events = [
        (
            negocio_id,
            sesion.id,
            "PAGADO",
            "cobro.actualizado",
            {
                "cobro_id": cobro.id,
                "participante_id": cobro.participante_id,
                "metodo": cobro.metodo,
            },
        ),
    ]
    try:
        if sesion.estado == "COBRANDO" and target == "PAGADA":
            sesion.estado = transition_sesion("COBRANDO", "PAGADA")
        elif sesion.estado == "COBRANDO":
            sesion.estado = transition_sesion("COBRANDO", "PARCIAL")
        elif sesion.estado == "PARCIAL" and target == "PAGADA":
            sesion.estado = transition_sesion("PARCIAL", "PAGADA")
    except InvalidTransition:
        pass
    session.add(sesion)
    session.add(cobro)
    events.append(
        (
            negocio_id,
            sesion.id,
            sesion.estado,
            "mesa.actualizada",
            {"lugar_id": lugar.id},
        )
    )
    return events


def publish_all(events: list[tuple]) -> None:
    for e in events:
        _publish(*e)
