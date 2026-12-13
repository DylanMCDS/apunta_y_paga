from functools import lru_cache
from typing import Annotated

import qrcode
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app import db
from app.config import get_settings
from app.schemas import Cobro
from app.services import cobros as service
from app.services.pey.client import PeyClient
from app.services.pey.fake import FakePey

router = APIRouter()


@lru_cache(maxsize=1)
def demo_pey() -> FakePey:
    """One FakePey per process, so its charges persist across requests (DEMO_MODE only)."""
    return FakePey()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


def get_pey():
    """Real client when PEY_API_KEY is set (even in DEMO_MODE). Without a key: the shared
    Fake when DEMO_MODE is on (its responses are flagged demo_data), else 503."""
    settings = get_settings()
    if settings.pey_api_key:
        return PeyClient(settings.pey_api_key, settings.pey_base_url)
    if settings.demo_mode:
        return demo_pey()
    raise HTTPException(status_code=503, detail="pey no configurado")


class CobrarBody(BaseModel):
    participante_ids: list[int] | None = None


class CobrarResponse(BaseModel):
    cobros: list[Cobro]
    fallidos: list[int]
    demo_data: bool = False  # True when the charges come from the Fake (DEMO_MODE, no key)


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
        demo_data=isinstance(pey, FakePey),
    )


class ReissueResponse(BaseModel):
    cobro: Cobro
    qr_url: str | None = None
    qr_modules: list[str] | None = None
    demo_data: bool = False


@router.post("/api/sesiones/{sesion_id}/cobros/{participante_id}/qr", include_in_schema=False)
@router.post("/sesiones/{sesion_id}/cobros/{participante_id}/qr")
def reissue_as_qr(
    sesion_id: int,
    participante_id: int,
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object, Depends(get_pey)],
) -> ReissueResponse:
    """«No me llegó»: the push share becomes a CoDi QR (the push reference is dropped)."""
    try:
        result = service.reissue_as_qr(session, sesion_id, participante_id, pey)
    except service.CobroRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    modules = None
    if result.qr_url:
        qr = qrcode.QRCode(border=4)
        qr.add_data(result.qr_url)
        modules = ["".join("1" if cell else "0" for cell in row) for row in qr.get_matrix()]
    return ReissueResponse(
        cobro=Cobro.model_validate(result.cobro.model_dump()),
        qr_url=result.qr_url,
        qr_modules=modules,
        demo_data=isinstance(pey, FakePey),
    )
