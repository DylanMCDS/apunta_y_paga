from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services import optimizador
from app.services.optimizador import OptimizadorError

router = APIRouter(tags=["sugerencias"])
Db = Annotated[Session, Depends(get_session)]


class PresupuestoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    negocio_id: int
    presupuesto: int = Field(gt=0, description="centavos")
    moneda: str = "MXN"
    personas: int | list[int] = Field(default=1, description="1..20 or distinct ids")
    propina_pct: int = Field(default=0, ge=0, le=100)
    ya_pedido: int = Field(default=0, ge=0)
    preferencias: list[str] = []
    bebida: bool = True
    postre: bool = False
    sesion_id: int | None = None


class ElegirIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo: str
    token: str  # returned by /sugerencias/presupuesto: proves this caller started the suggestion


def _refuse(exc: OptimizadorError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=exc.detail)


@router.post("/sugerencias/presupuesto")
def presupuesto(body: PresupuestoIn, session: Db) -> dict:
    data = body.model_dump()
    negocio_id = data.pop("negocio_id")
    try:
        return optimizador.optimizar(session, negocio_id, **data)
    except OptimizadorError as exc:
        raise _refuse(exc) from exc


@router.post("/sugerencias/{log_id}/elegir")
def elegir(log_id: int, body: ElegirIn, session: Db) -> dict:
    try:
        log = optimizador.elegir_con_token(session, log_id, body.tipo, body.token)
    except OptimizadorError as exc:
        raise _refuse(exc) from exc
    return {"log_id": log.id, "elegida": log.elegida}
