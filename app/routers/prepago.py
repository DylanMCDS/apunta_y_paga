"""APY-096: prepago de bar. Staff endpoints under /negocio/ (guarded by the staff middleware).

Fail closed: no principal -> 401; a principal of another negocio -> 403; money movements
(closing a tab) and the modo_prepago switch -> dueño or encargado only.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services import alertas
from app.services import prepago as service
from app.services.staff_auth import MANAGERS

router = APIRouter(tags=["prepago"])
Db = Annotated[Session, Depends(get_session)]


def get_staff(request: Request):
    """The authenticated staff set by the staff middleware (APY-047); None when absent."""
    return getattr(request.state, "staff", None)


class ModoIn(BaseModel):
    activo: bool


class TabIn(BaseModel):
    cobro_id: int


class CargoIn(BaseModel):
    monto: int


def _principal(staff, negocio_id: int, managers: bool = False) -> str:
    if staff is None:
        raise HTTPException(status_code=401, detail="inicia sesión")
    if getattr(staff, "negocio_id", None) != negocio_id:
        raise HTTPException(status_code=403, detail="negocio ajeno")
    if managers and getattr(staff, "rol", None) not in MANAGERS:
        raise HTTPException(status_code=403, detail="solo dueño o encargado")
    return f"personal:{staff.personal_id}"


def _refused(error: service.PrepagoRefused) -> HTTPException:
    return HTTPException(status_code=error.status, detail=error.detail)


@router.put("/negocio/{negocio_id}/prepago/modo")
def modo(negocio_id: int, body: ModoIn, session: Db, staff=Depends(get_staff)) -> dict:  # noqa: B008
    actor = _principal(staff, negocio_id, managers=True)
    try:
        activo = service.fijar_modo(session, negocio_id, body.activo, actor)
    except service.PrepagoRefused as error:
        raise _refused(error)
    return {"modo_prepago": activo}


@router.post("/negocio/{negocio_id}/sesiones/{sesion_id}/prepago/tab")
def abrir_tab(
    negocio_id: int, sesion_id: int, body: TabIn, session: Db, staff=Depends(get_staff)  # noqa: B008
) -> dict:
    actor = _principal(staff, negocio_id)
    try:
        service.abrir_tab(session, negocio_id, sesion_id, body.cobro_id, actor, alertas.now_utc())
        return service.estado_tab(session, negocio_id, sesion_id)
    except service.PrepagoRefused as error:
        raise _refused(error)


@router.get("/negocio/{negocio_id}/sesiones/{sesion_id}/prepago/tab")
def estado(negocio_id: int, sesion_id: int, session: Db, staff=Depends(get_staff)) -> dict:  # noqa: B008
    _principal(staff, negocio_id)
    try:
        return service.estado_tab(session, negocio_id, sesion_id)
    except service.PrepagoRefused as error:
        raise _refused(error)


@router.post("/negocio/{negocio_id}/sesiones/{sesion_id}/prepago/cargos")
def cargar(
    negocio_id: int, sesion_id: int, body: CargoIn, session: Db, staff=Depends(get_staff)  # noqa: B008
) -> dict:
    actor = _principal(staff, negocio_id)
    try:
        restante = service.registrar_cargo_en_tab(
            session, negocio_id, sesion_id, body.monto, actor, alertas.now_utc()
        )
    except service.PrepagoRefused as error:
        raise _refused(error)
    return {"restante": restante}


@router.get("/negocio/{negocio_id}/sesiones/{sesion_id}/prepago/decision")
def decision(
    negocio_id: int,
    sesion_id: int,
    monto: int,
    session: Db,
    cobro_id: int | None = None,
    staff=Depends(get_staff),  # noqa: B008
) -> dict:
    _principal(staff, negocio_id)
    try:
        resultado = service.puede_aceptar(session, negocio_id, sesion_id, monto, cobro_id)
    except service.PrepagoRefused as error:
        raise _refused(error)
    return {"ok": resultado.ok, "estado": resultado.estado, "motivo": resultado.motivo}


@router.post("/negocio/{negocio_id}/sesiones/{sesion_id}/prepago/cierre")
def cerrar(negocio_id: int, sesion_id: int, session: Db, staff=Depends(get_staff)) -> dict:  # noqa: B008
    _principal(staff, negocio_id, managers=True)
    try:
        return service.cerrar_tab(
            session, negocio_id, sesion_id, staff.personal_id, alertas.now_utc()
        )
    except service.PrepagoRefused as error:
        raise _refused(error)
