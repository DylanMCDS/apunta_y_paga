from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app import db
from app.config import get_settings
from app.schemas import Cobro
from app.services import cobros as service
from app.services.pey.client import PeyClient

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


def get_pey():
    """The real client only; the Fake is wired by tests via dependency_overrides."""
    settings = get_settings()
    if not settings.pey_api_key:
        raise HTTPException(status_code=503, detail="pey no configurado")
    return PeyClient(settings.pey_api_key, settings.pey_base_url)


class CobrarBody(BaseModel):
    participante_ids: list[int] | None = None


class CobrarResponse(BaseModel):
    cobros: list[Cobro]
    fallidos: list[int]


@router.post("/sesiones/{sesion_id}/cobrar")
def cobrar(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object, Depends(get_pey)],
    body: CobrarBody | None = None,
) -> CobrarResponse:
    try:
        result = service.charge_session(
            session, sesion_id, pey, body.participante_ids if body else None
        )
    except service.CobroRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    if not result.cobros:
        raise HTTPException(status_code=502, detail="pey no pudo crear el cobro")
    return CobrarResponse(
        cobros=[Cobro.model_validate(c.model_dump()) for c in result.cobros],
        fallidos=result.fallidos,
    )
