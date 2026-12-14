"""APY-050: POST /sesiones/{id}/liberar."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException
from sqlmodel import Session

from app import db
from app.services import sesiones as service
from app.services import staff_auth

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


@router.post("/api/sesiones/{sesion_id}/liberar")
@router.post("/sesiones/{sesion_id}/liberar")
async def liberar(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    staff_cookie: Annotated[str | None, Cookie(alias=staff_auth.COOKIE)] = None,
) -> dict:
    # async so the realtime publish runs on the event loop thread
    principal = staff_auth.read_session(staff_cookie)
    if principal is None:
        raise HTTPException(status_code=401, detail="Inicia sesión como personal")
    sesion = session.get(db.SesionT, sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id) if sesion else None
    if lugar is not None and lugar.negocio_id != principal.negocio_id:
        raise HTTPException(status_code=403, detail="Esta mesa es de otro negocio")
    try:
        return service.liberar(session, sesion_id)
    except service.SesionRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
