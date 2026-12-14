from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlmodel import Session, select

from app import db
from app.routers.mesa import get_session
from app.services import mesa, staff_auth
from app.services.staff_auth import Principal

router = APIRouter()


class Login(BaseModel):
    telefono: str
    pin: str


def require_staff(*roles: str):
    """Dependency factory: the logged-in staff Principal, optionally restricted to `roles`."""
    allowed = roles or staff_auth.ROLES

    def dependency(request: Request) -> Principal:
        principal = getattr(request.state, "staff", None) or staff_auth.read_session(
            request.cookies.get(staff_auth.COOKIE)
        )
        if principal is None:
            raise HTTPException(401, "Inicia sesión como personal")
        if principal.rol not in allowed:
            raise HTTPException(403, "Tu rol no puede hacer esto")
        return principal

    return dependency


def require_participant(sesion_id: int):
    """Resolve the active participant of `sesion_id` from the customer cookie; 401/403 otherwise."""

    def dependency(
        session: Annotated[Session, Depends(get_session)],
        apy_cliente: Annotated[str | None, Cookie()] = None,
    ) -> db.ParticipanteT:
        cliente_id = mesa.read_cookie(apy_cliente)
        if cliente_id is None:
            raise HTTPException(401, "Verifica tu teléfono primero")
        participante = session.exec(
            select(db.ParticipanteT).where(
                db.ParticipanteT.sesion_id == sesion_id,
                db.ParticipanteT.cliente_id == cliente_id,
                db.ParticipanteT.estado == "activo",
            )
        ).first()
        if participante is None:
            raise HTTPException(403, "No participas en esta mesa")
        return participante

    return dependency


@router.post("/auth/personal/login")
@router.post("/api/auth/personal/login", include_in_schema=False)
def login(
    body: Login,
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, str]:
    telefono = staff_auth.normalize_phone(body.telefono)
    ip = request.client.host if request.client else "?"
    keys = [f"tel:{telefono}", f"ip:{ip}"]
    if staff_auth.is_locked(keys):
        raise HTTPException(429, "Demasiados intentos. Espera unos minutos.")
    personal = session.exec(
        select(db.PersonalT).where(
            db.PersonalT.telefono == telefono, db.PersonalT.activo
        )
    ).first()
    ok = staff_auth.verify_pin(body.pin, personal.pin_hash if personal else None)
    if not ok or personal is None or personal.id is None:
        staff_auth.record_failure(keys)
        raise HTTPException(401, "Teléfono o PIN incorrecto")
    token = staff_auth.sign_session(
        Principal(personal.id, personal.negocio_id, personal.rol)
    )
    if token is None:
        raise HTTPException(503, "Falta SESSION_SECRET en el servidor")
    staff_auth.clear_failures(keys)
    response.set_cookie(
        staff_auth.COOKIE,
        token,
        max_age=staff_auth.TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )
    return {"nombre": personal.nombre, "rol": personal.rol}


@router.post("/auth/personal/logout")
@router.post("/api/auth/personal/logout", include_in_schema=False)
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(staff_auth.COOKIE)
    return {"ok": True}
