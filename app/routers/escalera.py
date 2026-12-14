import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app import db
from app.config import get_settings
from app.routers.cobros import get_pey, get_session
from app.schemas import Cobro
from app.services import escalera as service
from app.services import mesa, staff_auth
from app.services.pey import llaves
from app.services.pey.fake import FakePey
from app.services.whatsapp import get_whatsapp

log = logging.getLogger(__name__)
PERIOD_SECONDS = 30  # how often the timer looks for pushes past ESCALERA_TIMER_S


def _run_once() -> None:
    with Session(db.get_engine()) as session:
        # per business key first, the global PEY_API_KEY as fallback (None: nothing to ask pey)
        service.escalate_due(
            session, whatsapp=get_whatsapp(), pey_for=lambda negocio_id: llaves.get_pey(session, negocio_id)
        )


@asynccontextmanager
async def lifespan(_app):
    async def loop():
        while True:
            await asyncio.sleep(PERIOD_SECONDS)
            try:
                await asyncio.to_thread(_run_once)
            except Exception:
                log.exception("escalera timer round failed")

    task = asyncio.create_task(loop())
    try:
        yield
    finally:
        task.cancel()


router = APIRouter(lifespan=lifespan)


class LinkResponse(BaseModel):
    cobro: Cobro | None = None
    link_url: str
    enviado_por_whatsapp: bool = False
    demo_data: bool = False


@router.post("/sesiones/{sesion_id}/cobros/{participante_id}/link")
def escalate_to_link(
    sesion_id: int,
    participante_id: int,
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object, Depends(get_pey)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
    apy_staff: Annotated[str | None, Cookie()] = None,
) -> LinkResponse:
    """The push expired or was refused: the same share becomes a hosted link."""
    if get_settings().staff_auth:
        sesion = session.get(db.SesionT, sesion_id)
        participante = session.get(db.ParticipanteT, participante_id)
        if sesion is None or participante is None or participante.sesion_id != sesion_id:
            raise HTTPException(status_code=404, detail="no hay cobro para esta persona")
        if not _may_see_share(session, sesion, participante, apy_cliente, apy_staff):
            raise HTTPException(status_code=403, detail="este cobro no es tuyo")
    try:
        out = service.escalate(session, sesion_id, participante_id, pey, get_whatsapp())
    except service.EscaleraRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    if not out.link_url:
        raise HTTPException(status_code=409, detail="el link ya se emitió; pídele al mesero")
    return LinkResponse(
        cobro=Cobro.model_validate(out.cobro.model_dump()),
        link_url=out.link_url,
        enviado_por_whatsapp=out.sent_whatsapp,
        demo_data=isinstance(pey, FakePey),
    )


def _may_see_share(
    session: Session,
    sesion: db.SesionT,
    participante: db.ParticipanteT,
    apy_cliente: str | None,
    apy_staff: str | None,
) -> bool:
    """Staff of the session's business, or the customer who owns the share."""
    principal = staff_auth.read_session(apy_staff)
    if principal is not None:
        lugar = session.get(db.LugarT, sesion.lugar_id)
        return lugar.negocio_id == principal.negocio_id
    cliente_id = mesa.read_cookie(apy_cliente)
    return cliente_id is not None and participante.cliente_id == cliente_id


def _may_see_link(
    session: Session, cobro: db.CobroT, apy_cliente: str | None, apy_staff: str | None
) -> bool:
    sesion = session.get(db.SesionT, cobro.sesion_id)
    participante = session.get(db.ParticipanteT, cobro.participante_id)
    if sesion is None or participante is None:
        return False
    return _may_see_share(session, sesion, participante, apy_cliente, apy_staff)


@router.get("/cobros/{cobro_id}/link")
def get_link(
    cobro_id: int,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
    apy_staff: Annotated[str | None, Cookie()] = None,
) -> LinkResponse:
    cobro = session.get(db.CobroT, cobro_id)
    if cobro is None or cobro.metodo != "link":
        raise HTTPException(status_code=404, detail="no hay link para este cobro")
    # Enforced whenever staff auth is on (production); the open demo/dev mode keeps the old behaviour.
    if get_settings().staff_auth and not _may_see_link(session, cobro, apy_cliente, apy_staff):
        raise HTTPException(status_code=403, detail="este link no es tuyo")
    url = service.link_url(cobro)
    if url is None or cobro.estado != "ENVIADO":
        raise HTTPException(status_code=409, detail="el link ya no está disponible")
    return LinkResponse(cobro=Cobro.model_validate(cobro.model_dump()), link_url=url)
