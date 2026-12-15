"""APY-074: ticket by WhatsApp once per paid cobro, then a 1-5 star request. Money is integer cents."""

import logging

from sqlmodel import Session, col, select

from app import db
from app.services.whatsapp.port import public_link

log = logging.getLogger(__name__)

ASK = "¿Cómo estuvo todo? Responde con una calificación de 1 a 5 estrellas (por ejemplo: 5)."


def _pesos(cents: int) -> str:
    return f"${cents // 100:,}.{cents % 100:02d}"


def _ticket_text(session: Session, cobro: db.CobroT) -> str:
    sesion = session.get(db.SesionT, cobro.sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id)
    negocio = session.get(db.NegocioT, lugar.negocio_id)
    lines = [f"Ticket de {negocio.nombre} · {lugar.nombre}"]
    cargos = session.exec(
        select(db.CargoT).where(db.CargoT.sesion_id == sesion.id, col(db.CargoT.cancelado_en).is_(None))
    ).all()
    for c in cargos:
        # An unassigned charge is shared by the whole table.
        if c.asignado_a and cobro.participante_id not in [int(a) for a in c.asignado_a]:
            continue
        producto = session.get(db.ProductoT, c.producto_id)
        lines.append(f"{c.cantidad} × {producto.nombre if producto else 'Producto'}")
    lines += [
        f"Tu parte: {_pesos(cobro.monto)}",
        f"Propina: {_pesos(cobro.propina)}",
        f"Total: {_pesos(cobro.monto + cobro.propina)}",
    ]
    if cobro.pey_referencia:
        lines.append(f"Referencia CoDi: {cobro.pey_referencia}")
    link = public_link(f"/pago/{sesion.id}")
    if link:
        lines.append(f"Ticket: {link}")
    return "\n".join(lines)


def enviar_ticket(session: Session, cobro: db.CobroT, wa) -> bool:
    """Send the ticket of a PAGADO cobro, once. Never without the customer's opt-in. Caller commits."""
    participante = session.get(db.ParticipanteT, cobro.participante_id)
    cliente = session.get(db.ClienteT, participante.cliente_id) if participante else None
    if cliente is None or cliente.acepta_whatsapp is not True:
        return False
    if session.exec(select(db.NotificacionT).where(db.NotificacionT.cobro_id == cobro.id)).first():
        return False
    sesion = session.get(db.SesionT, cobro.sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id)
    wa.send_message(cliente.telefono_e164, _ticket_text(session, cobro))
    session.add(db.NotificacionT(cobro_id=cobro.id, cliente_id=cliente.id, negocio_id=lugar.negocio_id))
    session.flush()  # the unique cobro_id is what makes a retried webhook a no-op
    wa.send_message(cliente.telefono_e164, ASK)
    return True


def calificar(
    session: Session, cliente_id: int, estrellas: int, comentario: str | None = None, wa=None
) -> str:
    """4-5 stars: the business Google review link. 1-3: a comment private to the owner."""
    if not 1 <= estrellas <= 5:
        return "Responde con un número del 1 al 5."
    nota = session.exec(
        select(db.NotificacionT)
        .where(db.NotificacionT.cliente_id == cliente_id, db.NotificacionT.calificada.is_(False))
        .order_by(col(db.NotificacionT.id).desc())
    ).first()
    if nota is None:
        return "No tenemos una visita pendiente por calificar."
    nota.calificada = True
    session.add(nota)
    if estrellas >= 4:
        session.commit()
        negocio = session.get(db.NegocioT, nota.negocio_id)
        url = (negocio.config_json or {}).get("google_resena_url") if negocio else None
        if url:
            return f"¡Gracias! Cuéntale a otros cómo te fue aquí: {url}"
        return "¡Gracias por tu calificación!"
    session.add(
        db.ResenaT(
            negocio_id=nota.negocio_id, cliente_id=cliente_id, estrellas=estrellas, comentario=comentario
        )
    )
    session.commit()
    return "Gracias por contarnos. Lo vamos a revisar para mejorar."


def resenas(session: Session, negocio_id: int) -> list[dict]:
    rows = session.exec(
        select(db.ResenaT).where(db.ResenaT.negocio_id == negocio_id).order_by(col(db.ResenaT.id).desc())
    ).all()
    return [
        {"id": r.id, "estrellas": r.estrellas, "comentario": r.comentario, "creada_en": r.creada_en}
        for r in rows
    ]
