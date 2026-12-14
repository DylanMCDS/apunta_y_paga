"""APY-064: GET /reportes/popularidad (staff path: guarded by the staff middleware)."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services import popularidad as service

router = APIRouter(tags=["reportes"])
Db = Annotated[Session, Depends(get_session)]


def ahora() -> datetime:
    return datetime.now(UTC)


@router.get("/reportes/popularidad")
def reporte(negocio_id: int, session: Db) -> list[dict]:
    return service.popularidad(session, negocio_id, ahora())
