from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services import mapa, notificaciones

router = APIRouter(tags=["resenas"])


# The web client prefixes every call with /api, so both paths serve the same handler.
@router.get("/negocio/resenas")
@router.get("/api/negocio/resenas")
def get_resenas(request: Request, session: Annotated[Session, Depends(get_session)]) -> list[dict]:
    staff = getattr(request.state, "staff", None)
    negocio_id = staff.negocio_id if staff else mapa.primer_negocio_id(session)
    if negocio_id is None:
        raise HTTPException(status_code=404, detail="No hay negocio")
    return notificaciones.resenas(session, negocio_id)
