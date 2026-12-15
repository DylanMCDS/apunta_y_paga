"""Refund a paid cobro (idea §9.2, §14 PAGADO -> DEVUELTO).

pey's public API has no refund route (docs/spikes/pey-codi.md): the business returns the
money through its bank and the app records it, with a notice to staff.
"""

from dataclasses import dataclass

from sqlmodel import Session, func, select

from app import db
from app.schemas.v2 import COBRO_V2
from app.services import auditoria, ledger

AVISO_MANUAL = (
    "pey no devuelve pagos: devuelve el dinero desde tu banco o terminal; "
    "esta devolución queda registrada."
)


class DevolucionRefused(ValueError):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status


@dataclass
class Devolucion:
    cobro: db.CobroT
    monto: int
    restante: int
    manual: bool
    aviso: str


def refund(
    session: Session, cobro_id: int, monto: int, *, negocio_id: int, personal_id: int
) -> Devolucion:
    cobro = session.get(db.CobroT, cobro_id)
    if cobro is None:
        raise DevolucionRefused(404, "cobro no encontrado")
    # Lock the session row: two refunds of one cobro must not both fit under the paid amount.
    sesion = session.exec(
        select(db.SesionT)
        .join(db.LugarT)
        .where(db.SesionT.id == cobro.sesion_id, db.LugarT.negocio_id == negocio_id)
        .with_for_update()
    ).one_or_none()
    if sesion is None:
        raise DevolucionRefused(404, "cobro no encontrado")
    session.refresh(cobro)
    if cobro.estado != "PAGADO":
        raise DevolucionRefused(409, "solo se devuelve un cobro pagado")
    if monto <= 0:
        raise DevolucionRefused(422, "el monto debe ser mayor a cero")

    pagado = cobro.monto + cobro.propina
    devuelto = session.exec(
        select(func.coalesce(func.sum(db.MovimientoT.monto), 0)).where(
            db.MovimientoT.cobro_id == cobro.id, db.MovimientoT.tipo == "devolucion"
        )
    ).one()
    restante = pagado - devuelto - monto
    if restante < 0:
        raise DevolucionRefused(409, "no se puede devolver más de lo pagado")

    actor = f"personal:{personal_id}"
    session.add(
        db.MovimientoT(cobro_id=cobro.id, tipo="devolucion", monto=monto, actor=actor)
    )
    if restante == 0:
        if "DEVUELTO" not in COBRO_V2[cobro.estado]:
            raise DevolucionRefused(409, "el cobro no se puede devolver")
        cobro.estado = "DEVUELTO"
        session.add(cobro)
    detalle = {
        "cobro_id": cobro.id,
        "participante_id": cobro.participante_id,
        "monto": monto,
        "restante": restante,
        "manual": True,
    }
    auditoria.registrar(session, negocio_id, actor, "cobro_devuelto", detalle)
    events = [(negocio_id, sesion.id, cobro.estado, "cobro_devuelto", detalle)]
    session.commit()
    ledger.publish_all(events)
    session.refresh(cobro)
    return Devolucion(cobro, monto, restante, True, AVISO_MANUAL)
