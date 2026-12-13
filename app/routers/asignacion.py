"""APY-038: PATCH /cargos/{id}/asignacion."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app import db
from app.services import asignacion as service
from app.services import mesa

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


def get_staff() -> int | None:
    """negocio_id of the authenticated staff member, or None for a customer.

    No staff identity exists until APY-047 (staff auth) lands; it overrides this dependency with
    the business of the logged-in staff member. Until then nobody is staff (fail closed)."""
    return None


class AsignacionBody(BaseModel):
    participante_ids: list[int]


class AsignacionResponse(BaseModel):
    cargo_id: int
    participante_ids: list[int]


@router.patch("/api/cargos/{cargo_id}/asignacion")
@router.patch("/cargos/{cargo_id}/asignacion")
async def asignar(
    cargo_id: int,
    body: AsignacionBody,
    session: Annotated[Session, Depends(get_session)],
    staff_negocio_id: Annotated[int | None, Depends(get_staff)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> AsignacionResponse:
    # async so the publish to realtime queues runs on the event loop thread
    try:
        ids = service.asignar(
            session,
            cargo_id,
            body.participante_ids,
            cliente_id=mesa.read_cookie(apy_cliente),
            staff_negocio_id=staff_negocio_id,
        )
    except service.AsignacionRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    return AsignacionResponse(cargo_id=cargo_id, participante_ids=ids)
