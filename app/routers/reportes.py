"""APY-091: GET /reportes/corte (owner or manager only) and the closing-time WhatsApp job."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import Session

from app import db
from app.config import get_settings
from app.routers.webhooks import get_session
from app.services import reportes as service
from app.services.staff_auth import MANAGERS
from app.services.whatsapp import get_whatsapp
from app.services.whatsapp.commands import corte as whatsapp_corte

log = logging.getLogger(__name__)
PERIOD_SECONDS = 300  # the closing summary is due once the configured hour has passed
Db = Annotated[Session, Depends(get_session)]


def _enviar_cierres() -> None:
    with Session(db.get_engine()) as session:
        whatsapp_corte.enviar_cierres_vencidos(session, get_whatsapp(), datetime.now(UTC))


@asynccontextmanager
async def lifespan(_app):
    async def loop():
        while True:
            await asyncio.sleep(PERIOD_SECONDS)
            try:
                await asyncio.to_thread(_enviar_cierres)
            except Exception:
                log.exception("closing summary failed")

    task = asyncio.create_task(loop())
    try:
        yield
    finally:
        task.cancel()


router = APIRouter(tags=["reportes"], lifespan=lifespan)


def current_staff(request: Request):
    """The authenticated staff set by the staff middleware (APY-047); None when absent."""
    return getattr(request.state, "staff", None)


@router.get("/reportes/corte")
def corte(
    negocio_id: int, session: Db, fecha: date | None = None, staff=Depends(current_staff)  # noqa: B008
) -> dict:
    """Owners and managers read their own business only; with STAFF_AUTH on, no principal means no report."""
    if staff is None and get_settings().staff_auth:
        raise HTTPException(status_code=401, detail="inicia sesión")
    if staff is not None and getattr(staff, "negocio_id", None) != negocio_id:
        raise HTTPException(status_code=403, detail="negocio ajeno")
    if staff is not None and getattr(staff, "rol", None) not in MANAGERS:
        raise HTTPException(status_code=403, detail="solo el dueño o el encargado ve el corte")
    return service.corte(session, negocio_id, fecha or service.hoy())
