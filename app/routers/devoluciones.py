"""POST /cobros/{id}/devolver: owner/manager refunds a paid cobro (APY-080)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app import db
from app.routers.staff_auth import require_staff
from app.services.devoluciones import DevolucionRefused, refund

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


current_staff = require_staff()


class Devolver(BaseModel):
    monto: int


@router.post("/api/cobros/{cobro_id}/devolver", include_in_schema=False)
@router.post("/cobros/{cobro_id}/devolver")
def devolver(
    cobro_id: int,
    body: Devolver,
    session: Annotated[Session, Depends(get_session)],
    staff: Annotated[object, Depends(current_staff)],
) -> dict:
    # Fail closed: only an authenticated staff member, and only for their own business.
    if staff is None:
        raise HTTPException(status_code=403, detail="Solo el personal del negocio")
    try:
        result = refund(
            session,
            cobro_id,
            body.monto,
            negocio_id=staff.negocio_id,
            personal_id=staff.personal_id,
        )
    except DevolucionRefused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))
    return {
        "id": result.cobro.id,
        "estado": result.cobro.estado,
        "monto": result.monto,
        "restante": result.restante,
        "manual": result.manual,
        "aviso": result.aviso,
    }
