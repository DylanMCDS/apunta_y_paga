from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app import db
from app.routers.cobros import get_pey, get_session
from app.schemas import Cobro
from app.services import escalera as service
from app.services.pey.fake import FakePey
from app.services.whatsapp import get_whatsapp

router = APIRouter()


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
) -> LinkResponse:
    """The push expired or was refused: the same share becomes a hosted link."""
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


@router.get("/cobros/{cobro_id}/link")
def get_link(cobro_id: int, session: Annotated[Session, Depends(get_session)]) -> LinkResponse:
    cobro = session.get(db.CobroT, cobro_id)
    if cobro is None or cobro.metodo != "link":
        raise HTTPException(status_code=404, detail="no hay link para este cobro")
    url = service.link_url(cobro)
    if url is None or cobro.estado != "ENVIADO":
        raise HTTPException(status_code=409, detail="el link ya no está disponible")
    return LinkResponse(cobro=Cobro.model_validate(cobro.model_dump()), link_url=url)
