"""APY-064: GET /reportes/popularidad (staff path: guarded by the staff middleware) and the refresh job."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import Session

from app import db
from app.config import get_settings
from app.routers.webhooks import get_session
from app.services import popularidad as service

log = logging.getLogger(__name__)
PERIOD_SECONDS = 300  # aggregates are recomputed every few minutes, with or without traffic
Db = Annotated[Session, Depends(get_session)]


def ahora() -> datetime:
    return datetime.now(UTC)


def _refrescar() -> None:
    with Session(db.get_engine()) as session:
        service.refrescar_todos(session, ahora())


@asynccontextmanager
async def lifespan(_app):
    async def loop():
        while True:
            await asyncio.sleep(PERIOD_SECONDS)
            try:
                await asyncio.to_thread(_refrescar)
            except Exception:
                log.exception("popularidad refresh failed")

    task = asyncio.create_task(loop())
    try:
        yield
    finally:
        task.cancel()


router = APIRouter(tags=["reportes"], lifespan=lifespan)


def current_staff(request: Request):
    """The authenticated staff set by the staff middleware (APY-047); None when absent."""
    return getattr(request.state, "staff", None)


@router.get("/reportes/popularidad")
def reporte(negocio_id: int, session: Db, staff=Depends(current_staff)) -> list[dict]:  # noqa: B008
    """A principal only reads its own business; with STAFF_AUTH on, no principal means no report."""
    if staff is None and get_settings().staff_auth:
        raise HTTPException(status_code=401, detail="inicia sesión")
    if staff is not None and getattr(staff, "negocio_id", None) != negocio_id:
        raise HTTPException(status_code=403, detail="negocio ajeno")
    return service.popularidad(session, negocio_id, ahora())
