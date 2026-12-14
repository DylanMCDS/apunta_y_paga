"""POST /cobros/{id}/marcar-pagado: staff records a cash or own-terminal payment (APY-053)."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlmodel import Session

from app import db
from app.services.pago_manual import PagoManualRefused, mark_paid

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


def current_staff(request: Request):
    """The staff principal set by the staff middleware (APY-047); None when absent."""
    return getattr(request.state, "staff", None)


class MarcarPagado(BaseModel):
    metodo: Literal["efectivo", "terminal"]


@router.post("/api/cobros/{cobro_id}/marcar-pagado", include_in_schema=False)
@router.post("/cobros/{cobro_id}/marcar-pagado")
def marcar_pagado(
    cobro_id: int,
    body: MarcarPagado,
    session: Annotated[Session, Depends(get_session)],
    staff: Annotated[object, Depends(current_staff)],
) -> dict:
    # Fail closed: only an authenticated staff member, and only for their own business.
    if staff is None:
        raise HTTPException(status_code=403, detail="Solo el personal del negocio")
    try:
        cobro = mark_paid(
            session,
            cobro_id,
            body.metodo,
            negocio_id=staff.negocio_id,
            personal_id=staff.personal_id,
        )
    except PagoManualRefused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))
    return {
        "id": cobro.id,
        "estado": cobro.estado,
        "metodo": cobro.metodo,
        "monto": cobro.monto,
        "propina": cobro.propina,
        "reemplaza_a_cobro_id": cobro.reemplaza_a_cobro_id,
    }
