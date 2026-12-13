"""APY-013: the customer asks for the bill."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from app import db
from app.services import cuenta as service

router = APIRouter()

Modo = Literal["partes_iguales", "por_consumo", "uno_paga", "monto_libre"]


def get_session():
    with Session(db.get_engine()) as session:
        yield session


class PedirCuentaBody(BaseModel):
    propina_pct: int = Field(default=10, ge=0, le=100)
    modo: Modo = "partes_iguales"
    pagador_id: int | None = None  # uno_paga: who pays total + tip
    montos: dict[str, int] | None = None  # monto_libre: cents per participant id; the host pays the rest


class CuentaResponse(BaseModel):
    total: int
    propina: int
    partes: dict[str, int]
    negocio: str = ""
    lugar: str = ""


def _montos(texto: str) -> dict[str, int]:
    try:
        return {k: int(v) for k, v in (p.split(":") for p in texto.split(",") if p)}
    except ValueError:
        raise HTTPException(status_code=422, detail="montos inválidos")


@router.get("/api/sesiones/{sesion_id}/cuenta")
@router.get("/sesiones/{sesion_id}/cuenta")
def previa_cuenta(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    propina_pct: int = 10,
    modo: Modo = "partes_iguales",
    pagador_id: int | None = None,
    montos: str = "",  # monto_libre: "2:5000,3:3000"
) -> CuentaResponse:
    try:
        r = service.previa(session, sesion_id, max(0, min(propina_pct, 100)), modo, pagador_id, _montos(montos))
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
        r = service.pedir_cuenta(session, sesion_id, b.propina_pct, b.modo, b.pagador_id, b.montos)
    except service.CuentaRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    return CuentaResponse(**r)
