import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import Session

from app import db
from app.config import get_settings
from app.services import reconcile as service
from app.services.pey.client import PeyClient

log = logging.getLogger(__name__)
PERIOD_SECONDS = 60


def get_session():
    with Session(db.get_engine()) as session:
        yield session


def get_pey():
    """The real client only; tests wire the Fake through dependency_overrides."""
    settings = get_settings()
    if not settings.pey_api_key:
        raise HTTPException(status_code=503, detail="pey no configurado")
    return PeyClient(settings.pey_api_key, settings.pey_base_url)


def _run_once() -> None:
    settings = get_settings()
    if not settings.pey_api_key:
        return
    with Session(db.get_engine()) as session:
        service.reconcile(
            session, PeyClient(settings.pey_api_key, settings.pey_base_url)
        )


@asynccontextmanager
async def lifespan(_app):
    async def loop():
        while True:
            await asyncio.sleep(PERIOD_SECONDS)
            try:
                await asyncio.to_thread(_run_once)
            except Exception:
                log.exception("reconciliation round failed")

    task = asyncio.create_task(loop())
    try:
        yield
    finally:
        task.cancel()


router = APIRouter(lifespan=lifespan)


@router.post("/internal/reconciliar")
def reconciliar(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object, Depends(get_pey)],
) -> dict:
    staff = getattr(request.state, "staff", None)
    return service.reconcile(
        session, pey, scope_negocio_id=staff.negocio_id if staff else None
    )
