"""APY-049: participant approval endpoints. Host = customer cookie; staff = staff cookie of the same negocio."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException
from sqlmodel import Session

from app.routers.mesa import get_session
from app.services import mesa, staff_auth
from app.services import participantes as service

router = APIRouter(tags=["participantes"])


def _out(participante) -> dict:
    return {"participante_id": participante.id, "estado": participante.estado}


def _staff_negocio(token: str | None) -> int | None:
    principal = staff_auth.read_session(token)
    return principal.negocio_id if principal else None


def _call(fn, *args):
    try:
        return fn(*args)
    except service.Refused as exc:
        raise HTTPException(exc.status, exc.detail) from exc


@router.post("/sesiones/{sesion_id}/unirse")
@router.post("/api/sesiones/{sesion_id}/unirse", include_in_schema=False)
def unirse(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    cliente_id = mesa.read_cookie(apy_cliente)
    if cliente_id is None:
        raise HTTPException(401, "Verifica tu teléfono primero")
    return _out(_call(service.unirse, session, sesion_id, cliente_id))


@router.get("/sesiones/{sesion_id}/participantes")
@router.get("/api/sesiones/{sesion_id}/participantes", include_in_schema=False)
def listar(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
    apy_staff: Annotated[str | None, Cookie()] = None,
) -> dict:
    cliente_id = mesa.read_cookie(apy_cliente)
    negocio_id = _staff_negocio(apy_staff)
    if cliente_id is None and negocio_id is None:
        raise HTTPException(403, "Solo el anfitrión o el personal ven la lista")
    return {"participantes": _call(service.listar, session, sesion_id, cliente_id, negocio_id)}


def _decide(aprobar: bool):
    def endpoint(
        sesion_id: int,
        pid: int,
        session: Annotated[Session, Depends(get_session)],
        apy_cliente: Annotated[str | None, Cookie()] = None,
        apy_staff: Annotated[str | None, Cookie()] = None,
    ) -> dict:
        cliente_id = mesa.read_cookie(apy_cliente)
        negocio_id = _staff_negocio(apy_staff)
        if cliente_id is None and negocio_id is None:
            raise HTTPException(401, "Inicia sesión")
        return _out(_call(service.decidir, session, sesion_id, pid, aprobar, cliente_id, negocio_id))

    return endpoint


for _accion, _aprobar in (("aprobar", True), ("rechazar", False)):
    _fn = _decide(_aprobar)
    router.post(f"/sesiones/{{sesion_id}}/participantes/{{pid}}/{_accion}")(_fn)
    router.post(f"/api/sesiones/{{sesion_id}}/participantes/{{pid}}/{_accion}", include_in_schema=False)(_fn)


@router.post("/sesiones/{sesion_id}/participantes/{pid}/remover")
@router.post("/api/sesiones/{sesion_id}/participantes/{pid}/remover", include_in_schema=False)
def remover(
    sesion_id: int,
    pid: int,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
    apy_staff: Annotated[str | None, Cookie()] = None,
) -> dict:
    cliente_id = mesa.read_cookie(apy_cliente)
    negocio_id = _staff_negocio(apy_staff)
    if cliente_id is None and negocio_id is None:
        raise HTTPException(401, "Inicia sesión")
    return _out(_call(service.remover, session, sesion_id, pid, cliente_id, negocio_id))
