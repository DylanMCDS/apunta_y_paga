from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlmodel import Session

from app.routers.staff_auth import require_staff
from app.routers.webhooks import get_session
from app.services import escaneo
from app.services.staff_auth import Principal

router = APIRouter(tags=["escaneos"])
Db = Annotated[Session, Depends(get_session)]
Manager = Depends(require_staff("dueño", "encargado"))


def get_ai_port():
    from app.config import get_settings
    from app.services.ai import get_ai

    return get_ai(get_settings())


class Archivo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str
    tipo: str
    contenido_b64: str


class EscaneoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    archivos: list[Archivo]


def _out(e: escaneo.EscaneoT) -> dict:
    return {"id": e.id, "estado": e.estado, "borrador": e.borrador, "dudas": e.dudas, "error": e.error}


@router.post("/menu/escaneos", status_code=201)
def crear(
    data: EscaneoIn, session: Db, principal: Annotated[Principal, Manager], ai=Depends(get_ai_port)  # noqa: B008
) -> dict:
    try:
        return _out(escaneo.crear_escaneo(session, ai, principal, [a.model_dump() for a in data.archivos]))
    except escaneo.EscaneoRefused as exc:
        raise HTTPException(exc.status, exc.detail) from exc


@router.get("/menu/escaneos/{escaneo_id}")
def ver(escaneo_id: int, session: Db, principal: Annotated[Principal, Manager]) -> dict:
    e = session.get(escaneo.EscaneoT, escaneo_id)
    if e is None or e.negocio_id != principal.negocio_id:
        raise HTTPException(404, "Escaneo no encontrado")
    return _out(e)
