import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app import db
from app.config import get_settings
from app.routers.reconcile import get_session
from app.services import barrido as service
from app.services.pey import llaves
from app.services.pey.client import PeyClient

log = logging.getLogger(__name__)
PERIOD_SECONDS = 60


def _run_once(last_sweep_day: str | None) -> str | None:
    settings = get_settings()
    # business-key-only deployments have no global key: the sweep still runs per business
    pey = PeyClient(settings.pey_api_key, settings.pey_base_url) if settings.pey_api_key else None
    local = datetime.now(UTC).astimezone(service.TZ)
    today = local.date().isoformat()
    with Session(db.get_engine()) as session:
        if pey is not None:
            service.reintentar(pey, session=session)
        if local.hour >= service.SWEEP_HOUR and last_sweep_day != today:
            service.barrer(session, pey, pey_for=lambda negocio_id: llaves.get_pey(session, negocio_id))
            return today
    return last_sweep_day


@asynccontextmanager
async def lifespan(_app):
    async def loop():
        last: str | None = None
        while True:
            await asyncio.sleep(PERIOD_SECONDS)
            try:
                last = await asyncio.to_thread(_run_once, last)
            except Exception:
                log.exception("barrido round failed")

    task = asyncio.create_task(loop())
    try:
        yield
    finally:
        task.cancel()


router = APIRouter(lifespan=lifespan)


def get_pey():
    """The global client when configured, else None: per-business keys resolve inside the sweep."""
    settings = get_settings()
    if not settings.pey_api_key:
        return None
    return PeyClient(settings.pey_api_key, settings.pey_base_url)


@router.post("/internal/barrido")
def barrido(
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object | None, Depends(get_pey)],
) -> dict:
    resultado = service.reintentar(pey, session=session) if pey is not None else {}
    resultado.update(service.barrer(session, pey, pey_for=lambda negocio_id: llaves.get_pey(session, negocio_id)))
    return resultado
