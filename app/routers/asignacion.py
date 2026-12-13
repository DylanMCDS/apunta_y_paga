"""APY-038: PATCH /cargos/{id}/asignacion."""

import hmac
import os
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app import db
from app.services import asignacion as service
from app.services import mesa

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


def get_staff(authorization: Annotated[str | None, Header()] = None) -> bool:
    """Interim staff check until APY-047 (staff auth) overrides this dependency: a bearer token
    equal to the STAFF_API_TOKEN environment variable. Unset or empty means nobody is staff."""
    expected = os.environ.get("STAFF_API_TOKEN", "")
    scheme, _, token = (authorization or "").partition(" ")
    return bool(expected) and scheme.lower() == "bearer" and hmac.compare_digest(token, expected)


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
    staff: Annotated[bool, Depends(get_staff)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> AsignacionResponse:
    # async so the publish to realtime queues runs on the event loop thread
    try:
        ids = service.asignar(
            session,
            cargo_id,
            body.participante_ids,
            cliente_id=mesa.read_cookie(apy_cliente),
            staff=staff,
        )
    except service.AsignacionRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    return AsignacionResponse(cargo_id=cargo_id, participante_ids=ids)
