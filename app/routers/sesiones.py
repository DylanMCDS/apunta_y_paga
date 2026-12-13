"""APY-050: POST /sesiones/{id}/liberar."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app import db
from app.services import sesiones as service

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


@router.post("/api/sesiones/{sesion_id}/liberar")
@router.post("/sesiones/{sesion_id}/liberar")
async def liberar(
    sesion_id: int, session: Annotated[Session, Depends(get_session)]
) -> dict:
    # async so the realtime publish runs on the event loop thread
    try:
        return service.liberar(session, sesion_id)
    except service.SesionRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
