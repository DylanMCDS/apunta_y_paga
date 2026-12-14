from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlmodel import Session, select

from app import db
from app.config import get_settings
from app.schemas import Cobro
from app.services import cobros as service
from app.services import personal, staff_auth
from app.services.cuenta import shares as split_shares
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


def _require_pin(request: Request, session: Session, sesion_id: int, ids: list[int] | None) -> None:
    """A charge over the session's business `pin_sobre_monto` needs a staff identity of that
    business that confirmed the PIN (cookie apy_pin_ok, from POST /auth/personal/confirmar).
    State and participant validation stays in the service: anything it would refuse returns here."""
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None or sesion.estado not in ("CUENTA_PEDIDA", "COBRANDO"):
        return
    if sesion.abierta_en is None or service._local_day(sesion.abierta_en) != service._local_day(
        datetime.now(UTC)
    ):
        return  # the service refuses it with its own 409
    lugar = session.get(db.LugarT, sesion.lugar_id)
    negocio = session.get(db.NegocioT, lugar.negocio_id) if lugar else None
    if negocio is None or personal.pin_threshold(negocio) is None:
        return
    verificados = {
        pid
        for pid in session.exec(
            select(db.ParticipanteT.id).where(
                db.ParticipanteT.sesion_id == sesion_id,
                db.ParticipanteT.estado == "activo",
                db.ParticipanteT.cliente_id == db.ClienteT.id,
                db.ClienteT.verificado_en != None,
            )
        )
    }
    if ids is not None and (not ids or any(i not in verificados for i in ids)):
        return
    cobrados = verificados if ids is None else set(ids)
    if not cobrados:
        return
    todos = sorted(
        session.exec(
            select(db.ParticipanteT.id).where(
                db.ParticipanteT.sesion_id == sesion_id, db.ParticipanteT.estado == "activo"
            )
        )
    )
    cargos = list(session.exec(select(db.CargoT).where(db.CargoT.sesion_id == sesion_id)))
    parts = split_shares(
        cargos, sesion.propina_pct, [str(i) for i in todos], modo=sesion.modo_division
    )
    total = sum(v for k, v in parts.items() if int(k) in cobrados)
    if not personal.needs_pin(negocio, total):
        return
    who = staff_auth.read_session(request.cookies.get(staff_auth.COOKIE))
    if who is None:
        raise HTTPException(status_code=401, detail="inicia sesión para cobrar este monto")
    if who.negocio_id != negocio.id:
        raise HTTPException(status_code=403, detail="esta sesión es de otro negocio")
    confirmed = personal.read_confirmation(request.cookies.get(personal.CONFIRM_COOKIE))
    if confirmed != who.personal_id:
        raise HTTPException(status_code=403, detail="PIN requerido para este monto")


@router.post("/sesiones/{sesion_id}/cobrar")
def cobrar(
    sesion_id: int,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object, Depends(get_pey)],
    body: CobrarBody | None = None,
) -> CobrarResponse:
    _require_pin(request, session, sesion_id, body.participante_ids if body else None)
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
