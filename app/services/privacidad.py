"""Privacy rules (IDEA.md §6.8, §16.4): ARCO erasure and purge of participation when a session closes."""

from datetime import UTC, datetime

from sqlmodel import Session, select

from app import db


# charges whose money moved: the business must keep these tickets
RETENIDOS = ("PAGADO", "DEVUELTO", "EN_DISPUTA")


# a sent charge is still in flight: pey may confirm it, so its reference must survive until settled
EN_VUELO = ("ENVIADO",)


def _with_cobro(session: Session, participante_id: int) -> bool:
    """True when the participant owns a paid ticket (what the owner reports as kept)."""
    return (
        session.exec(
            select(db.CobroT.id).where(
                db.CobroT.participante_id == participante_id, db.CobroT.estado.in_(RETENIDOS)  # type: ignore[attr-defined]
            )
        ).first()
        is not None
    )


def _purge_participation(session: Session, participantes: list[db.ParticipanteT]) -> None:
    """Purge per charge: paid tickets and in-flight charges stay; the rest goes. The link stays while a charge does."""
    keep = RETENIDOS + EN_VUELO
    for participante in participantes:
        quedan = False
        for cobro in session.exec(select(db.CobroT).where(db.CobroT.participante_id == participante.id)).all():
            if cobro.estado in keep:
                quedan = True
            else:
                session.delete(cobro)
        if not quedan:
            session.delete(participante)


def cerrar_sesion(session: Session, sesion_id: int) -> None:
    """Close a session: purge its participant–table links and drop history nobody agreed to keep."""
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        return
    lugar = session.get(db.LugarT, sesion.lugar_id)
    participantes = list(
        session.exec(select(db.ParticipanteT).where(db.ParticipanteT.sesion_id == sesion_id)).all()
    )
    for participante in participantes:
        historial = session.exec(
            select(db.ClienteNegocioT).where(
                db.ClienteNegocioT.cliente_id == participante.cliente_id,
                db.ClienteNegocioT.negocio_id == lugar.negocio_id,
            )
        ).first()
        if historial is not None and not historial.acepta_historial:
            session.delete(historial)
    _purge_participation(session, participantes)
    sesion.estado = "CERRADA"
    sesion.cerrada_en = datetime.now(UTC)
    session.add(sesion)
    session.commit()


def borrar_cliente(session: Session, cliente_id: int) -> dict:
    """ARCO cancellation: erase number, nickname, history and links; keep only paid tickets."""
    cliente = session.get(db.ClienteT, cliente_id)
    if cliente is None:
        return {"conservado": []}
    for historial in session.exec(
        select(db.ClienteNegocioT).where(db.ClienteNegocioT.cliente_id == cliente_id)
    ).all():
        session.delete(historial)
    participantes = list(
        session.exec(select(db.ParticipanteT).where(db.ParticipanteT.cliente_id == cliente_id)).all()
    )
    conserva = any(_with_cobro(session, p.id) for p in participantes)
    _purge_participation(session, participantes)
    # the row stays only as an anonymous anchor for those tickets; the phone is unique and not null
    cliente.telefono_e164 = f"borrado-{cliente.id}"
    cliente.nombre_opcional = None
    cliente.verificado_en = None
    cliente.acepta_whatsapp = None
    session.add(cliente)
    session.commit()
    return {"conservado": ["tickets"] if conserva else []}

