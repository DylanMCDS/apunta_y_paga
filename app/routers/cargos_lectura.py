"""APY-057: GET /sesiones/{id}/cargos, the table's lines with who consumed each (read side of APY-038)."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException
from sqlmodel import Session, col, select

from app import db
from app.routers.asignacion import get_session, get_staff
from app.services import mesa

router = APIRouter()


@router.get("/api/sesiones/{sesion_id}/cargos")
@router.get("/sesiones/{sesion_id}/cargos")
def leer_cargos(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    staff_negocio_id: Annotated[int | None, Depends(get_staff)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        raise HTTPException(404, "Mesa no encontrada")
    lugar = session.get(db.LugarT, sesion.lugar_id)
    staff = staff_negocio_id is not None and staff_negocio_id == lugar.negocio_id
    if not staff:
        yo = mesa.participante_of(session, sesion_id, mesa.read_cookie(apy_cliente))
        if yo is None or yo.estado != "activo":
            raise HTTPException(403, "No participas en esta mesa")
    gente = session.exec(
        select(db.ParticipanteT, db.ClienteT)
        .join(db.ClienteT, col(db.ClienteT.id) == col(db.ParticipanteT.cliente_id))
        .where(db.ParticipanteT.sesion_id == sesion_id, db.ParticipanteT.estado == "activo")
        .order_by(col(db.ParticipanteT.id))
    ).all()
    rows = session.exec(
        select(db.CargoT, db.ProductoT)
        .join(db.ProductoT, col(db.ProductoT.id) == col(db.CargoT.producto_id))
        .where(db.CargoT.sesion_id == sesion_id, col(db.CargoT.cancelado_en).is_(None))
        .order_by(col(db.CargoT.id))
    ).all()
    return {
        "estado": sesion.estado,
        "participantes": [
            {"id": p.id, "nombre": c.nombre_opcional or f"Persona {p.id}"} for p, c in gente
        ],
        "lineas": [
            {
                "id": cargo.id,
                "nombre": prod.nombre,
                "cantidad": cargo.cantidad,
                "subtotal_cents": cargo.cantidad * cargo.precio_unitario_congelado,
                "asignado_a": list(cargo.asignado_a or []),
            }
            for cargo, prod in rows
        ],
    }
