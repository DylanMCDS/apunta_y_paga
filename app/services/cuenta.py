"""Step 3: the customer asks for the bill: split + tip, ABIERTA -> CUENTA_PEDIDA."""

from sqlmodel import Session, select

from app import db
from app.services import ledger
from app.services.money import split
from app.services.states import transition_sesion


class CuentaRefused(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


def pedir_cuenta(session: Session, sesion_id: int, propina_pct: int) -> dict:
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        raise CuentaRefused(404, "sesión no encontrada")
    if sesion.estado != "ABIERTA":
        raise CuentaRefused(409, "la cuenta ya fue pedida")
    lugar = session.get(db.LugarT, sesion.lugar_id)
    ids = sorted(
        session.exec(
            select(db.ParticipanteT.id).where(
                db.ParticipanteT.sesion_id == sesion_id,
                db.ParticipanteT.estado == "activo",
            )
        )
    )
    if not ids:
        raise CuentaRefused(422, "no hay participantes en la mesa")
    total = sum(
        c.cantidad * c.precio_unitario_congelado
        for c in session.exec(select(db.CargoT).where(db.CargoT.sesion_id == sesion_id))
    )
    # Same host rule as cobros (first participant takes leftover cents) so amounts match.
    partes = split(total, propina_pct, [str(i) for i in ids], str(ids[0]))
    sesion.estado = transition_sesion(sesion.estado, "CUENTA_PEDIDA")
    sesion.propina_pct = propina_pct
    session.add(sesion)
    session.commit()
    ledger.publish_all(
        [
            (
                lugar.negocio_id,
                sesion_id,
                "CUENTA_PEDIDA",
                "cuenta_pedida",
                {"lugar_id": lugar.id, "total": total, "propina_pct": propina_pct},
            )
        ]
    )
    negocio = session.get(db.NegocioT, lugar.negocio_id)
    return {
        "total": total,
        "propina": sum(partes.values()) - total,
        "partes": partes,
        "negocio": negocio.nombre if negocio else "",
        "lugar": lugar.nombre,
    }
