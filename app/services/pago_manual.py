"""Record a staff payment against a local share with no outstanding pey request."""

from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import func
from sqlmodel import Session, select, update

from app import db
from app.services import auditoria, cuenta, descuento_codi, ledger
from app.services.states import transition_sesion


class PagoManualRefused(ValueError):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status


def codi_discount(session: Session, cobro_ids: list[int]) -> int:
    """CoDi discount (cents) the ledger still counts on these cobros; reversals net it out."""
    total = session.exec(
        select(func.coalesce(func.sum(db.MovimientoT.monto), 0)).where(
            db.MovimientoT.cobro_id.in_(cobro_ids),
            db.MovimientoT.tipo == "ajuste",
            db.MovimientoT.actor == descuento_codi.ACTOR,
        )
    ).one()
    return int(total)


def reverse_codi_discount(session: Session, cobro_id: int, descuento: int) -> None:
    """APY-134: the share leaves CoDi, so its discount no longer applies. Caller commits."""
    if descuento > 0:
        session.add(
            db.MovimientoT(
                cobro_id=cobro_id, tipo="ajuste", monto=-descuento, actor=descuento_codi.ACTOR
            )
        )


def mark_paid(
    session: Session,
    cobro_id: int,
    metodo: Literal["efectivo", "terminal"],
    *,
    negocio_id: int,
    personal_id: int,
) -> db.CobroT:
    cobro = session.get(db.CobroT, cobro_id)
    if cobro is None:
        raise PagoManualRefused(404, "cobro no encontrado")
    sesion = session.exec(
        select(db.SesionT)
        .join(db.LugarT)
        .where(db.SesionT.id == cobro.sesion_id, db.LugarT.negocio_id == negocio_id)
        .with_for_update()
    ).one_or_none()
    if sesion is None:
        raise PagoManualRefused(404, "cobro no encontrado")
    if cobro.estado == "PAGADO":
        raise PagoManualRefused(409, "el cobro ya está pagado")
    if sesion.estado not in ("COBRANDO", "PARCIAL"):
        raise PagoManualRefused(409, "la sesión no está cobrando")

    otro_activo = session.exec(
        select(db.CobroT.id).where(
            db.CobroT.sesion_id == sesion.id,
            db.CobroT.participante_id == cobro.participante_id,
            db.CobroT.id != cobro_id,
            db.CobroT.estado.in_(("CREADO", "ENVIADO", "PAGADO")),
        )
    ).first()
    if otro_activo is not None:
        # One active cobro per participant (idea §9.2): never pay a share twice.
        raise PagoManualRefused(409, "el participante tiene otro cobro activo")

    if cobro.estado == "ENVIADO":
        # The pey port cannot cancel a request: recording cash now could charge twice.
        raise PagoManualRefused(
            409, "hay una solicitud de pey pendiente: espera a que expire o se rechace"
        )

    now = datetime.now(UTC)
    estado_previo = cobro.estado
    # APY-134: cash and terminal are not CoDi, so a share that carried the CoDi discount pays full.
    descuento = codi_discount(session, [cobro_id])
    bruto = cobro.monto + descuento
    # A local share (CREADO, never sent) or a pey request that can no longer be paid
    # (EXPIRADO, RECHAZADO, ERROR) becomes PAGADO on the same row, so every settlement
    # path (ledger included) sees one cobro per participant.
    claimed = session.exec(
        update(db.CobroT)
        .where(
            db.CobroT.id == cobro_id,
            db.CobroT.estado == estado_previo,
            db.CobroT.estado.in_(("CREADO", "EXPIRADO", "RECHAZADO", "ERROR")),
        )
        .where((db.CobroT.estado != "CREADO") | db.CobroT.pey_referencia.is_(None))
        .values(
            estado="PAGADO",
            metodo=metodo,
            monto=bruto,
            pagado_en=now,
            creado_por_personal_id=personal_id,
        )
    )
    if claimed.rowcount != 1:
        raise PagoManualRefused(409, "el cobro no se puede marcar pagado")

    actor = f"personal:{personal_id}"
    reverse_codi_discount(session, cobro.id, descuento)
    monto = bruto + cobro.propina
    detalle = {
        "cobro_id": cobro.id,
        "participante_id": cobro.participante_id,
        "metodo": metodo,
    }
    if estado_previo != "CREADO":
        detalle["estado_previo"] = estado_previo
    session.add(
        db.MovimientoT(cobro_id=cobro.id, tipo="cobro_pagado", monto=monto, actor=actor)
    )
    auditoria.registrar(
        session, negocio_id, actor, "cobro_pagado", {**detalle, "monto": monto}
    )

    pagados = select(db.CobroT.participante_id).where(
        db.CobroT.sesion_id == sesion.id, db.CobroT.estado == "PAGADO"
    )
    pendientes = set(
        session.exec(
            select(db.ParticipanteT.id).where(
                db.ParticipanteT.sesion_id == sesion.id,
                db.ParticipanteT.estado == "activo",
                db.ParticipanteT.id.not_in(pagados),
            )
        )
    )
    if pendientes:
        cuenta_actual = cuenta.previa(
            session, sesion.id, sesion.propina_pct, sesion.modo_division
        )
        # Older sessions may have cobros without the item rows used to split the bill.
        if cuenta_actual["total"]:
            cobrables = set(
                session.exec(
                    select(db.CobroT.participante_id).where(
                        db.CobroT.sesion_id == sesion.id,
                        db.CobroT.participante_id.in_(pendientes),
                        db.CobroT.estado.in_(("CREADO", "ENVIADO")),
                        db.CobroT.monto + db.CobroT.propina > 0,
                    )
                )
            )
            pendientes = cobrables | {
                pid for pid in pendientes if cuenta_actual["partes"][str(pid)] > 0
            }
    if not pendientes:
        sesion.estado = transition_sesion(sesion.estado, "PAGADA")
        sesion.pagada_en = now
    elif sesion.estado == "COBRANDO":
        sesion.estado = transition_sesion(sesion.estado, "PARCIAL")

    events = [
        (negocio_id, sesion.id, "PAGADO", "cobro_pagado", detalle),
        (
            negocio_id,
            sesion.id,
            sesion.estado,
            "mesa.actualizada",
            {"lugar_id": sesion.lugar_id},
        ),
    ]
    session.commit()
    ledger.publish_all(events)
    session.refresh(cobro)
    return cobro
