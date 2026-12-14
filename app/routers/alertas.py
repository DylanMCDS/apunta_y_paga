from typing import Annotated, Literal

from fastapi import APIRouter, Cookie, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from app import db
from app.routers.webhooks import get_session
from app.services import alertas as service
from app.services import mesa
from app.services.alertas import AlertaRefused

router = APIRouter()


def get_staff() -> int | None:
    """negocio_id of the authenticated staff member, or None for a customer.

    No staff identity exists until APY-047 (staff auth) lands; it overrides this dependency.
    Until then nobody is staff and the staff-only endpoints answer 403 (fail closed)."""
    return None


Staff = Annotated[int | None, Depends(get_staff)]
Db = Annotated[Session, Depends(get_session)]


def _staff(negocio_id: int | None) -> int:
    if negocio_id is None:
        raise HTTPException(status_code=403, detail="Solo el personal del negocio")
    return negocio_id


def _refused(error: AlertaRefused) -> HTTPException:
    return HTTPException(status_code=error.status, detail=error.detail)


class LlamarBody(BaseModel):
    motivo: Annotated[str, Field(max_length=200)] = ""


class DisputaBody(BaseModel):
    motivo: Annotated[str, Field(min_length=1, max_length=300)]


class ResolverBody(BaseModel):
    resolucion: Literal["cobrar", "condonar", "perdida"]


def _out(alerta: db.AlertaT) -> dict:
    return {
        "id": alerta.id,
        "sesion_id": alerta.sesion_id,
        "tipo": alerta.tipo,
        "creada_en": alerta.creada_en,
        "atendida_en": alerta.atendida_en,
    }


@router.post("/api/sesiones/{sesion_id}/llamar", status_code=201)
@router.post("/sesiones/{sesion_id}/llamar", status_code=201)
def llamar(
    sesion_id: int,
    body: LlamarBody,
    session: Db,
    staff: Staff,
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    if staff is None:  # a customer may only call the waiter for a session they joined
        cliente_id = mesa.read_cookie(apy_cliente)
        if cliente_id is None:
            raise HTTPException(status_code=401, detail="entra a la mesa primero")
        if mesa.participante_of(session, sesion_id, cliente_id) is None:
            raise HTTPException(status_code=403, detail="No eres parte de esta mesa")
    try:
        return _out(service.llamar(session, sesion_id, body.motivo, service.now_utc()))
    except AlertaRefused as error:
        raise _refused(error) from error


@router.get("/api/alertas")
@router.get("/alertas")
def listar(session: Db, staff: Staff) -> list[dict]:
    negocio_id = _staff(staff)
    service.scan(session, service.now_utc())  # the job runs lazily whenever the staff panel asks
    return [_out(a) for a in service.pendientes(session, negocio_id)]


@router.post("/api/alertas/{alerta_id}/atender")
@router.post("/alertas/{alerta_id}/atender")
def atender(alerta_id: int, session: Db, staff: Staff) -> dict:
    try:
        return _out(service.atender(session, _staff(staff), alerta_id, service.now_utc()))
    except AlertaRefused as error:
        raise _refused(error) from error


@router.post("/api/sesiones/{sesion_id}/disputa")
@router.post("/sesiones/{sesion_id}/disputa")
def disputa(sesion_id: int, body: DisputaBody, session: Db, staff: Staff) -> dict:
    negocio_id = _staff(staff)
    try:
        sesion = service.disputar(session, negocio_id, sesion_id, body.motivo, f"staff:{negocio_id}")
    except AlertaRefused as error:
        raise _refused(error) from error
    return {"sesion_id": sesion.id, "estado": sesion.estado}


@router.post("/api/sesiones/{sesion_id}/resolver")
@router.post("/sesiones/{sesion_id}/resolver")
def resolver(sesion_id: int, body: ResolverBody, session: Db, staff: Staff) -> dict:
    negocio_id = _staff(staff)
    try:
        sesion = service.resolver(
            session, negocio_id, sesion_id, body.resolucion, f"staff:{negocio_id}", service.now_utc()
        )
    except AlertaRefused as error:
        raise _refused(error) from error
    return {"sesion_id": sesion.id, "estado": sesion.estado}
