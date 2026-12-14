"""APY-038: who consumed which cargo (feeds the "por consumo" split)."""

from sqlmodel import Session, select

from app import db
from app.services import ledger

# Sessions where the bill can still change; from COBRANDO on the amounts are charged.
EDITABLE = {"ABIERTA", "CUENTA_PEDIDA"}


class AsignacionRefused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def asignar(
    session: Session,
    cargo_id: int,
    participante_ids: list[int],
    *,
    cliente_id: int | None,
    staff_negocio_id: int | None = None,
) -> list[int]:
    cargo = session.get(db.CargoT, cargo_id)
    if cargo is None:
        raise AsignacionRefused(404, "Cargo no encontrado")
    sesion = session.get(db.SesionT, cargo.sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id)
    # Staff counts only for the business that owns this table.
    if staff_negocio_id is not None and staff_negocio_id != lugar.negocio_id:
        raise AsignacionRefused(403, "El personal no pertenece a este negocio")
    staff = staff_negocio_id is not None
    activos = {
        p.id: p
        for p in session.exec(
            select(db.ParticipanteT).where(
                db.ParticipanteT.sesion_id == cargo.sesion_id,
                db.ParticipanteT.estado == "activo",
            )
        )
    }
    yo = next((p.id for p in activos.values() if p.cliente_id == cliente_id), None)
    if not staff and yo is None:
        raise AsignacionRefused(403, "No participas en esta mesa")
    nuevos = list(dict.fromkeys(participante_ids))
    if any(i not in activos for i in nuevos):
        raise AsignacionRefused(403, "Participante de otra mesa")
    actuales = list(cargo.asignado_a or [])
    # A participant only toggles themselves: everyone else stays exactly as it was.
    solo_yo = [i for i in nuevos if i != yo] == [i for i in actuales if i != yo]
    if not staff and not solo_yo:
        raise AsignacionRefused(403, "Solo puedes marcar o desmarcar tu propio consumo")
    if sesion.estado not in EDITABLE:
        raise AsignacionRefused(409, "La cuenta ya no admite cambios")
    cargo.asignado_a = nuevos
    session.add(cargo)
    session.commit()
    ledger.publish_all(
        [
            (
                lugar.negocio_id,
                sesion.id,
                sesion.estado,
                "cuenta_actualizada",
                {"cargo_id": cargo_id, "participante_ids": nuevos},
            )
        ]
    )
    return nuevos
