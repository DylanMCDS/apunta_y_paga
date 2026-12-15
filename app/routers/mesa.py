from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services import mesa

router = APIRouter(tags=["mesa"])

INDEX = Path(__file__).resolve().parents[2] / "web" / "dist" / "index.html"


class Verificar(BaseModel):
    qr_token: str
    telefono: str | None = None  # omitted by a returning customer: the cookie identifies them
    codigo: str | None = None
    consentimiento: bool = False
    nickname: str | None = None


@router.get("/api/l/{qr_token}")
def open_table(
    qr_token: str,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    letrero = mesa.active_letrero(session, qr_token)
    if letrero is None:
        raise HTTPException(status_code=404, detail="Letrero no válido")
    return mesa.table_info(session, letrero, mesa.read_cookie(apy_cliente))


@router.get("/l/{qr_token}", include_in_schema=False)
def table_page(
    qr_token: str,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
):
    """A browser gets the web app; an API client asking for JSON gets the table."""
    table = open_table(qr_token, session, apy_cliente)  # unknown or revoked token: 404, also for browsers
    if "text/html" in request.headers.get("accept", "") and INDEX.is_file():
        return FileResponse(INDEX)
    return table


@router.post("/auth/otp/verificar", include_in_schema=False)  # path as written in the task
@router.post("/api/auth/otp/verificar")
def verify_otp(
    body: Verificar,
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    from app.db import ClienteT  # local: keeps the change inside verify_otp
    from app.routers.otp import get_captcha
    from app.services import otp

    # Resolved by hand (honoring overrides): a Depends() would edit the module header, outside this task's region.
    captcha = request.app.dependency_overrides.get(get_captcha, get_captcha)()

    letrero = mesa.active_letrero(session, body.qr_token)
    if letrero is None:
        raise HTTPException(status_code=404, detail="Letrero no válido")
    if not body.consentimiento:
        raise HTTPException(status_code=400, detail="Acepta el aviso de privacidad")
    known = session.get(ClienteT, mesa.read_cookie(apy_cliente) or 0)
    if known is not None and known.verificado_en is not None and body.codigo is None:
        phone = known.telefono_e164  # returning customer: the signed cookie skips the OTP
    else:
        phone = mesa.normalize_phone(body.telefono or "")
        if phone is None:
            raise HTTPException(status_code=400, detail="Número no válido")
        try:
            valid = otp.check(phone, body.codigo, captcha, request.headers.get("x-captcha-token"))
        except otp.CaptchaRequired:
            raise HTTPException(status_code=403, detail="Resuelve el captcha para continuar") from None
        if not valid:
            raise HTTPException(status_code=400, detail="Código incorrecto")
    cliente, participante = mesa.join(session, letrero, phone, body.nickname)
    response.set_cookie(
        mesa.COOKIE,
        mesa.sign_cookie(cliente.id),
        max_age=60 * 60 * 12,
        httponly=True,
        samesite="lax",
    )
    return {
        **mesa.table_info(session, letrero, cliente.id),
        "participante_id": participante.id,
        "nombre": cliente.nombre_opcional,
        "verificado": True,
        "demo_data": not otp.provider_configured(),  # the simulated OTP is labeled
    }
