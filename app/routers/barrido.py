import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app import db
from app.config import get_settings
from app.routers.reconcile import get_pey, get_session
from app.services import barrido as service
from app.services.pey.client import PeyClient

log = logging.getLogger(__name__)
PERIOD_SECONDS = 60
SWEEP_HOUR = 3  # America/Mexico_City: after the business day closes


def _run_once(last_sweep_day: str | None) -> str | None:
    settings = get_settings()
    if not settings.pey_api_key:
        return last_sweep_day
    pey = PeyClient(settings.pey_api_key, settings.pey_base_url)
    service.reintentar(pey)
    local = datetime.now(UTC).astimezone(service.TZ)
    today = local.date().isoformat()
    if local.hour >= SWEEP_HOUR and last_sweep_day != today:
        with Session(db.get_engine()) as session:
            service.barrer(session, pey)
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


@router.post("/internal/barrido")
def barrido(
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object, Depends(get_pey)],
) -> dict:
    resultado = service.barrer(session, pey)
    resultado.update(service.reintentar(pey))
    return resultado
