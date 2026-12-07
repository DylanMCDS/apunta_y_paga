"""APY-018: the ticket of a paid table. Frozen prices only; money is integer cents."""

from sqlmodel import Session, select

from app import db

PAID = {"PAGADA", "CERRADA"}


class NotPaid(Exception):
    pass


class NoSesion(Exception):
    pass


def build_ticket(session: Session, sesion_id: int) -> dict:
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
    return {
        "sesion_id": sesion_id,
        "negocio": negocio.nombre,
        "lugar": lugar.nombre,
        "estado": sesion.estado,
        "lineas": lineas,
        "subtotal_cents": subtotal,
        "propina_cents": propina,
        "total_cents": subtotal + propina,
        "referencias": [c.pey_referencia for c in cobros if c.pey_referencia],
    }
