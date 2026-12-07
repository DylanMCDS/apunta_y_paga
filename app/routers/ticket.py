from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services import ticket

router = APIRouter(tags=["ticket"])


@router.get("/api/sesiones/{sesion_id}/ticket", include_in_schema=False)  # the web client calls /api/*
@router.get("/sesiones/{sesion_id}/ticket")
def get_ticket(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    participante_id: int | None = None,
) -> dict:
    try:
        return ticket.build_ticket(session, sesion_id, participante_id)
    except ticket.NoSesion:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    except ticket.NotPaid:
        raise HTTPException(
            status_code=403, detail="El ticket está disponible hasta que se pague la cuenta"
        )


@router.get("/api/sesiones/{sesion_id}/mi-cobro", include_in_schema=False)
@router.get("/sesiones/{sesion_id}/mi-cobro")
def get_mi_cobro(
    sesion_id: int, participante_id: int, session: Annotated[Session, Depends(get_session)]
) -> dict:
    try:
        return ticket.mi_cobro(session, sesion_id, participante_id)
    except ticket.NoCobro:
        raise HTTPException(status_code=404, detail="Este participante no tiene cobro en esta sesión")
