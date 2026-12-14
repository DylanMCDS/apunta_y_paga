"""Privacy rules (IDEA.md §6.8, §16.4): ARCO erasure and purge of participation when a session closes."""

from datetime import UTC, datetime

from sqlmodel import Session, select

from app import db


# charges whose money moved: the business must keep these tickets
RETENIDOS = ("PAGADO", "DEVUELTO", "EN_DISPUTA")


def _with_cobro(session: Session, participante_id: int) -> bool:
    return (
        session.exec(
            select(db.CobroT.id).where(
                db.CobroT.participante_id == participante_id, db.CobroT.estado.in_(RETENIDOS)  # type: ignore[attr-defined]
            )
        ).first()
        is not None
    )


def _purge_participation(session: Session, participantes: list[db.ParticipanteT]) -> None:
    """Delete participant links; those that own a paid ticket are kept. Open or failed charges go with the link."""
    for participante in participantes:
        if _with_cobro(session, participante.id):
            continue
        for cobro in session.exec(select(db.CobroT).where(db.CobroT.participante_id == participante.id)).all():
            session.delete(cobro)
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

