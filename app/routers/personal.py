from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlmodel import Session, select

from app import db
from app.routers.mesa import get_session
from app.routers.staff_auth import require_staff
from app.services import personal as service
from app.services import staff_auth
from app.services.staff_auth import Principal

router = APIRouter(tags=["personal"])

Db = Annotated[Session, Depends(get_session)]


def _fresh(who: Principal, session: Session, needs_owner: bool) -> Principal:
    """The cookie only proves who logged in; role and active flag come from the database."""
    row = session.get(db.PersonalT, who.personal_id)
    if row is None or not row.activo or row.negocio_id != who.negocio_id:
        raise HTTPException(status_code=401, detail="sesión inválida")
    if needs_owner and row.rol != "dueño":
        raise HTTPException(status_code=403, detail="solo el dueño")
    return who


def _owner(
    who: Annotated[Principal, Depends(require_staff("dueño"))], session: Db
) -> Principal:
    return _fresh(who, session, True)


def _any_staff(
    who: Annotated[Principal, Depends(require_staff())], session: Db
) -> Principal:
    return _fresh(who, session, False)


Owner = Annotated[Principal, Depends(_owner)]
AnyStaff = Annotated[Principal, Depends(_any_staff)]


class Persona(BaseModel):
    id: int
    nombre: str
    telefono: str | None
    rol: str


class Invitacion(BaseModel):
    nombre: str
    telefono: str
    rol: str = "operador"
    pin: str


class Cambio(BaseModel):
    nombre: str | None = None
    rol: str | None = None
    pin: str | None = None


class Confirmar(BaseModel):
    pin: str


def _out(p: db.PersonalT) -> Persona:
    assert p.id is not None
    return Persona(id=p.id, nombre=p.nombre, telefono=p.telefono, rol=p.rol)


def _run(fn, *args):
    try:
        return fn(*args)
    except service.PersonalError as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


@router.get("/negocio/personal")
@router.get("/api/negocio/personal", include_in_schema=False)
def listar(who: Owner, session: Db) -> list[Persona]:
    return [_out(p) for p in service.list_personal(session, who.negocio_id)]


@router.post("/negocio/personal", status_code=201)
@router.post("/api/negocio/personal", status_code=201, include_in_schema=False)
def invitar(body: Invitacion, who: Owner, session: Db) -> Persona:
    return _out(
        _run(
            service.invite,
            session,
            who.negocio_id,
            body.nombre,
            body.telefono,
            body.rol,
            body.pin,
        )
    )


@router.patch("/negocio/personal/{personal_id}")
@router.patch("/api/negocio/personal/{personal_id}", include_in_schema=False)
def cambiar(personal_id: int, body: Cambio, who: Owner, session: Db) -> Persona:
    return _out(
        _run(
            service.update,
            session,
            who.negocio_id,
            personal_id,
            body.nombre,
            body.rol,
            body.pin,
        )
    )


@router.delete("/negocio/personal/{personal_id}")
@router.delete("/api/negocio/personal/{personal_id}", include_in_schema=False)
def quitar(personal_id: int, who: Owner, session: Db) -> dict[str, bool]:
    _run(service.deactivate, session, who.negocio_id, personal_id)
    return {"ok": True}


@router.get("/auth/personal/negocio")
@router.get("/api/auth/personal/negocio", include_in_schema=False)
def nombre_negocio(session: Db) -> dict[str, str]:
    """Public: the business name shown on the PIN pad (the first business, as the map does)."""
    negocio = session.exec(select(db.NegocioT).order_by(db.NegocioT.id)).first()
    return {"nombre": negocio.nombre if negocio else "Apunta y Cobra"}


@router.get("/auth/personal/pin-requerido")
@router.get("/api/auth/personal/pin-requerido", include_in_schema=False)
def pin_requerido(
    monto_cents: int,
    who: AnyStaff,
    session: Db,
    apy_pin_ok: Annotated[str | None, Cookie()] = None,
) -> dict[str, bool]:
    negocio = session.get(db.NegocioT, who.negocio_id)
    return {
        "requerido": service.needs_pin(negocio, monto_cents),
        "confirmado": service.read_confirmation(apy_pin_ok) == who.personal_id,
    }


@router.post("/auth/personal/confirmar")
@router.post("/api/auth/personal/confirmar", include_in_schema=False)
def confirmar(
    body: Confirmar,
    who: AnyStaff,
    request: Request,
    response: Response,
    session: Db,
) -> dict[str, bool]:
    ip = request.client.host if request.client else "?"
    keys = [f"pin:{who.personal_id}", f"ip:{ip}"]
    if staff_auth.is_locked(keys):
        raise HTTPException(429, "Demasiados intentos. Espera unos minutos.")
    persona = session.get(db.PersonalT, who.personal_id)
    if (
        persona is None
        or not persona.activo
        or not staff_auth.verify_pin(body.pin, persona.pin_hash)
    ):
        staff_auth.record_failure(keys)
        raise HTTPException(401, "PIN incorrecto")
    token = service.sign_confirmation(who.personal_id)
    if token is None:
        raise HTTPException(503, "Falta SESSION_SECRET en el servidor")
    staff_auth.clear_failures(keys)
    response.set_cookie(
        service.CONFIRM_COOKIE,
        token,
        max_age=service.CONFIRM_TTL,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )
    return {"ok": True}
