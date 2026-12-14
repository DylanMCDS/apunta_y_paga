"""POST /sesiones/{id}/mover and /sesiones/{id}/unir: staff moves or merges tables (APY-051)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import Session

from app import db
from app.services import staff_auth
from app.services.mover import MoverRefused, mover, unir

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


def current_staff(request: Request):
    """The staff principal: set by the middleware on staff paths, else read from the staff cookie."""
    return getattr(request.state, "staff", None) or staff_auth.read_session(
        request.cookies.get(staff_auth.COOKIE)
    )


Db = Annotated[Session, Depends(get_session)]
Staff = Annotated[object, Depends(current_staff)]


class MoverBody(BaseModel):
    lugar_id: int = Field(gt=0)


class UnirBody(BaseModel):
    sesion_id: int = Field(gt=0)


def _out(sesion: db.SesionT) -> dict:
    return {"id": sesion.id, "lugar_id": sesion.lugar_id, "estado": sesion.estado}


def _staff(staff) -> object:
    # Fail closed: no staff principal, no move.
    if staff is None:
        raise HTTPException(status_code=403, detail="Solo el personal del negocio")
    return staff


@router.post("/api/sesiones/{sesion_id}/mover", include_in_schema=False)
@router.post("/sesiones/{sesion_id}/mover")
def mover_sesion(sesion_id: int, body: MoverBody, session: Db, staff: Staff) -> dict:
    staff = _staff(staff)
    try:
        sesion = mover(
            session,
            sesion_id,
            body.lugar_id,
            negocio_id=staff.negocio_id,
            actor=f"personal:{staff.personal_id}",
        )
    except MoverRefused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))
    return _out(sesion)


@router.post("/api/sesiones/{sesion_id}/unir", include_in_schema=False)
@router.post("/sesiones/{sesion_id}/unir")
def unir_sesiones(sesion_id: int, body: UnirBody, session: Db, staff: Staff) -> dict:
    staff = _staff(staff)
    try:
        sesion = unir(
            session,
            sesion_id,
            body.sesion_id,
            negocio_id=staff.negocio_id,
            actor=f"personal:{staff.personal_id}",
        )
    except MoverRefused as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc))
    return _out(sesion)
