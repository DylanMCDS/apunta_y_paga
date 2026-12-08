from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services import mapa

router = APIRouter(tags=["mapa"])


# The web client prefixes every call with /api, so both paths serve the same handler.
@router.get("/negocio/mapa")
@router.get("/api/negocio/mapa")
def get_mapa(session: Annotated[Session, Depends(get_session)]) -> dict:
    negocio_id = mapa.primer_negocio_id(session)
    if negocio_id is None:
        raise HTTPException(status_code=404, detail="No hay negocio")
    return mapa.build_mapa(session, negocio_id)
