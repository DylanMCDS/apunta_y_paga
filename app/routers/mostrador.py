from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlmodel import Session

from app.routers.cobros import get_pey
from app.routers.staff_auth import require_staff
from app.routers.webhooks import get_session
from app.schemas import Cobro
from app.services import mapa, mesa, mostrador
from app.services.staff_auth import Principal

router = APIRouter(tags=["mostrador"])


class Escanear(BaseModel):
    qr_token: str
    codigo: str | None = None  # the rotating code when the business uses a dynamic QR


class Verificar(Escanear):
    telefono: str | None = None
    otp: str | None = None
    consentimiento: bool = False
    nickname: str | None = None


def _negocio_id(request: Request, session: Session) -> int:
    staff = getattr(request.state, "staff", None)
    negocio_id = staff.negocio_id if staff else mapa.primer_negocio_id(session)
    if negocio_id is None:
        raise HTTPException(status_code=404, detail="No hay negocio")
    return negocio_id


def _raise(e: mostrador.MostradorError):
    raise HTTPException(status_code=e.status, detail=e.detail)


@router.post("/api/mostrador/escanear")
def escanear(
    body: Escanear,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    letrero = mesa.active_letrero(session, body.qr_token)
    if letrero is None:
        raise HTTPException(status_code=404, detail="Letrero no válido")
    cliente_id = mesa.read_cookie(apy_cliente)
    if cliente_id is None:
        raise HTTPException(status_code=401, detail="verifica tu número para entrar a la fila")
    try:
        return mostrador.scan(session, letrero, cliente_id, body.codigo)
    except mostrador.MostradorError as e:
        _raise(e)


@router.post("/api/mostrador/verificar")
def verificar(
    body: Verificar,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    """QR/OTP entry of a counter: verifies the phone like the table flow, then joins the queue."""
    letrero = mesa.active_letrero(session, body.qr_token)
    if letrero is None:
        raise HTTPException(status_code=404, detail="Letrero no válido")
    if not body.consentimiento:
        raise HTTPException(status_code=400, detail="Acepta el aviso de privacidad")
    from app import db

    known = session.get(db.ClienteT, mesa.read_cookie(apy_cliente) or 0)
    if known is not None and known.verificado_en is not None and body.otp is None:
        phone = known.telefono_e164
    else:
        phone = mesa.normalize_phone(body.telefono or "")
        if phone is None:
            raise HTTPException(status_code=400, detail="Número no válido")
        if body.otp != mesa.OTP_DEMO_CODE:
            raise HTTPException(status_code=400, detail="Código incorrecto")
    cliente = mostrador.verificar_cliente(session, phone, body.nickname)
    try:
        out = mostrador.scan(session, letrero, cliente.id, body.codigo)
    except mostrador.MostradorError as e:
        _raise(e)
    response.set_cookie(
        mesa.COOKIE, mesa.sign_cookie(cliente.id), max_age=60 * 60 * 12, httponly=True, samesite="lax"
    )
    return {**out, "verificado": True, "demo_data": True}


@router.post("/api/negocio/mostrador", status_code=201)
def crear_mostrador(
    session: Annotated[Session, Depends(get_session)],
    staff: Annotated[Principal, Depends(require_staff("dueño", "encargado"))],
) -> dict:
    lugar = mostrador.crear_mostrador(session, staff.negocio_id, actor=f"personal:{staff.personal_id}")
    return {"lugar_id": lugar.id, "nombre": lugar.nombre, "tipo": lugar.tipo}


@router.get("/negocio/fila")
@router.get("/api/negocio/fila")
def get_fila(request: Request, session: Annotated[Session, Depends(get_session)]) -> dict:
    return {"fila": mostrador.fila(session, _negocio_id(request, session))}


@router.get("/negocio/mostrador/qr")
@router.get("/api/negocio/mostrador/qr")
def get_qr(request: Request, session: Annotated[Session, Depends(get_session)]) -> dict:
    try:
        return mostrador.current_code(session, _negocio_id(request, session))
    except mostrador.MostradorError as e:
        _raise(e)


@router.post("/negocio/fila/{sesion_id}/cobrar")
@router.post("/api/negocio/fila/{sesion_id}/cobrar")
def cobrar_turno(
    sesion_id: int,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object, Depends(get_pey)],
) -> dict:
    try:
        result = mostrador.cobrar_turno(session, _negocio_id(request, session), sesion_id, pey)
    except mostrador.MostradorError as e:
        _raise(e)
    if not result.cobros:
        raise HTTPException(status_code=502, detail="pey no pudo crear el cobro")
    return {
        "cobros": [Cobro.model_validate(c.model_dump()).model_dump(mode="json") for c in result.cobros],
        "fallidos": result.fallidos,
    }
