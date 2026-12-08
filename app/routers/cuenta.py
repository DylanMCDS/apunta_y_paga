"""APY-013: the customer asks for the bill."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from app import db
from app.services import cuenta as service

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


class PedirCuentaBody(BaseModel):
    propina_pct: int = Field(default=10, ge=0, le=100)
    modo: Literal["partes_iguales", "por_consumo"] = "partes_iguales"


class CuentaResponse(BaseModel):
    total: int
    propina: int
    partes: dict[str, int]
    negocio: str = ""
    lugar: str = ""


@router.get("/api/sesiones/{sesion_id}/cuenta")
@router.get("/sesiones/{sesion_id}/cuenta")
def previa_cuenta(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    propina_pct: int = 10,
    modo: Literal["partes_iguales", "por_consumo"] = "partes_iguales",
) -> CuentaResponse:
    try:
        r = service.previa(session, sesion_id, max(0, min(propina_pct, 100)), modo)
    except service.CuentaRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    return CuentaResponse(**r)


@router.post("/api/sesiones/{sesion_id}/pedir-cuenta")
@router.post("/sesiones/{sesion_id}/pedir-cuenta")
async def pedir_cuenta(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    body: PedirCuentaBody | None = None,
) -> CuentaResponse:
    # async so the publish to realtime queues runs on the event loop thread
    try:
        b = body or PedirCuentaBody()
        r = service.pedir_cuenta(session, sesion_id, b.propina_pct, b.modo)
    except service.CuentaRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    return CuentaResponse(**r)
