from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import Session

from app.routers import cobros
from app.routers.webhooks import get_session
from app.services import ticket
from app.services.pey.fake import FakePey

router = APIRouter(tags=["ticket"])


def optional_pey(request: Request):
    """The cobros pey (honouring its test override) to look up a QR/link payload.
    None when pey is not configured: mi-cobro still answers, without a payload."""
    get_pey = request.app.dependency_overrides.get(cobros.get_pey, cobros.get_pey)
    try:
        return get_pey()
    except HTTPException:
        return None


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
    sesion_id: int,
    participante_id: int,
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object, Depends(optional_pey)],
) -> dict:
    try:
        cobro = ticket.mi_cobro(session, sesion_id, participante_id, pey)
        return {**cobro, "demo_data": True} if isinstance(pey, FakePey) else cobro
    except ticket.NoCobro:
        raise HTTPException(status_code=404, detail="Este participante no tiene cobro en esta sesión")
