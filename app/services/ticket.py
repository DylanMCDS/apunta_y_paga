"""APY-018: the ticket of a paid table. Frozen prices only; money is integer cents."""

import logging

from sqlmodel import Session, select

from app import db
from app.services.pago_manual import codi_discount

PAID = {"PAGADA", "CERRADA"}

log = logging.getLogger(__name__)


class NotPaid(Exception):
    pass


class NoSesion(Exception):
    pass


class NoCobro(Exception):
    pass


def build_ticket(session: Session, sesion_id: int, participante_id: int | None = None) -> dict:
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        raise NoSesion(sesion_id)
    if sesion.estado not in PAID:
        raise NotPaid(sesion.estado)
    lugar = session.get(db.LugarT, sesion.lugar_id)
    negocio = session.get(db.NegocioT, lugar.negocio_id)
    cargos = session.exec(
        select(db.CargoT).where(db.CargoT.sesion_id == sesion_id).order_by(db.CargoT.id)
    ).all()
    lineas = []
    for c in cargos:
        producto = session.get(db.ProductoT, c.producto_id)
        lineas.append(
            {
                "producto_id": c.producto_id,
                "nombre": producto.nombre if producto else f"Producto {c.producto_id}",
                "cantidad": c.cantidad,
                "precio_unitario_cents": c.precio_unitario_congelado,
                "subtotal_cents": c.cantidad * c.precio_unitario_congelado,
            }
        )
    cobros = session.exec(
        select(db.CobroT)
        .where(db.CobroT.sesion_id == sesion_id, db.CobroT.estado == "PAGADO")
        .order_by(db.CobroT.id)
    ).all()
    subtotal = sum(line["subtotal_cents"] for line in lineas)
    propina = sum(c.propina for c in cobros)
    # APY-134: only the discount still standing on paid cobros (a share that left CoDi nets to 0).
    descuento = codi_discount(session, [c.id for c in cobros])
    mi_parte = None
    if participante_id is not None:
        mine = [c for c in cobros if c.participante_id == participante_id]
        if mine:
            mi_parte = {
                "participante_id": participante_id,
                "monto_cents": mine[-1].monto,
                "propina_cents": mine[-1].propina,
            }
    out = {
        "sesion_id": sesion_id,
        "negocio": negocio.nombre,
        "lugar": lugar.nombre,
        "estado": sesion.estado,
        "lineas": lineas,
        "subtotal_cents": subtotal,
        "propina_cents": propina,
        "total_cents": subtotal + propina - descuento,
        "referencias": [c.pey_referencia for c in cobros if c.pey_referencia],
        "mi_parte": mi_parte,
    }
    if descuento > 0:  # absent without a CoDi discount: the ticket does not change for others
        out["descuento_codi"] = {"etiqueta": "Descuento CoDi", "monto_cents": descuento}
    return out


def mi_cobro(session: Session, sesion_id: int, participante_id: int, pey=None) -> dict:
    """The participant's own cobro, before and after PAGADO: what the waiting hero shows."""
    cobro = session.exec(
        select(db.CobroT)
        .where(db.CobroT.sesion_id == sesion_id, db.CobroT.participante_id == participante_id)
        .order_by(db.CobroT.id)
    ).all()
    if not cobro:
        raise NoCobro(participante_id)
    c = cobro[-1]
    sesion = session.get(db.SesionT, sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id)
    negocio = session.get(db.NegocioT, lugar.negocio_id)
    out = {
        "participante_id": participante_id,
        "estado": c.estado,
        "metodo": c.metodo,
        "monto_cents": c.monto,
        "propina_cents": c.propina,
        "negocio": negocio.nombre,
    }
    if c.metodo in ("codi_qr", "link"):  # the payload lives at pey: look it up, never invent it
        out["qr_url"] = out["link_url"] = None
        if pey is not None and c.pey_referencia:
            try:
                charge = pey.get_charge(c.pey_referencia)
                out["qr_url"], out["link_url"] = charge.qr_url, charge.link_url
            except Exception:  # noqa: BLE001 - lookup unavailable: the screen asks the waiter
                log.warning("pey lookup failed for cobro %s", c.id)
    return out
