"""Charge corrections before payment (idea §8.2, §17): cancel a cargo or reduce its quantity."""

from datetime import UTC, datetime

from sqlalchemy import func
from sqlalchemy import update
from sqlmodel import Session, select

from app import db
from app.schemas import SesionEstado
from app.services import auditoria


class CorreccionRefused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def cancelar_cargo(
    session: Session, cargo_id: int, personal_id: int | None, cantidad: int, motivo: str
) -> tuple[int, int, int]:
    """Returns (sesion_id, total_cents, remaining quantity of the cargo)."""
    personal = session.get(db.PersonalT, personal_id) if personal_id else None
    if personal is None or not personal.activo:
        raise CorreccionRefused(403, "Solo el personal puede hacer esto")
    cargo = session.get(db.CargoT, cargo_id)
    if cargo is None:
        raise CorreccionRefused(404, "Cargo no encontrado")
    cuenta = session.get(db.SesionT, cargo.sesion_id)
    lugar = session.get(db.LugarT, cuenta.lugar_id)
    if lugar.negocio_id != personal.negocio_id:
        raise CorreccionRefused(403, "Solo el personal puede hacer esto")
    # APY-129 guard: the state check IS a conditional write, so it takes the write lock even on
    # SQLite (which ignores FOR UPDATE) and holds it until commit. Charging flips the account with
    # the mirror conditional write: whichever runs first makes the other wait or be refused.
    guard = session.execute(
        update(db.SesionT)
        .where(
            db.SesionT.id == cuenta.id,
            db.SesionT.estado.in_([SesionEstado.ABIERTA, SesionEstado.CUENTA_PEDIDA]),
        )
        .values(estado=db.SesionT.estado)
    )
    if guard.rowcount != 1:
        session.rollback()
        raise CorreccionRefused(
            409, "La cuenta ya está en cobro: usa una devolución o un ajuste"
        )
    session.refresh(cargo)
    if cargo.cancelado_en is not None:
        raise CorreccionRefused(409, "El cargo ya fue cancelado")
    if cantidad > cargo.cantidad:
        raise CorreccionRefused(422, "No se puede cancelar más de lo cargado")

    anterior = cargo.cantidad
    if cantidad == cargo.cantidad:
        cargo.cancelado_en = datetime.now(UTC)
        cargo.motivo_cancelacion = motivo
    else:
        cargo.cantidad = anterior - cantidad
    session.add(cargo)
    auditoria.registrar(
        session,
        lugar.negocio_id,
        personal.nombre,
        "cargo.cancelado",
        {
            "cargo_id": cargo.id,
            "sesion_id": cuenta.id,
            "cantidad_cancelada": cantidad,
            "cantidad_anterior": anterior,
            "motivo": motivo,
        },
    )
    session.flush()
    total = session.exec(
        select(func.sum(db.CargoT.cantidad * db.CargoT.precio_unitario_congelado)).where(
            db.CargoT.sesion_id == cuenta.id, db.CargoT.cancelado_en.is_(None)
        )
    ).one()
    session.commit()
    return cuenta.id, total or 0, cargo.cantidad if cargo.cancelado_en is None else 0
