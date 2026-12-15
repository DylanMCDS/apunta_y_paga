from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from app.routers.escaneos import Db, Manager, _out
from app.services import escaneo
from app.services.escaneo import publicar
from app.services.staff_auth import Principal

router = APIRouter(tags=["escaneos"])


class RevisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resolver_duda: int


def _run(fn, *args) -> dict:
    try:
        return _out(fn(*args))
    except escaneo.EscaneoRefused as exc:
        raise HTTPException(exc.status, exc.detail) from exc


@router.patch("/menu/escaneos/{escaneo_id}")
def revisar(
    escaneo_id: int, data: RevisionIn, session: Db, principal: Annotated[Principal, Manager]
) -> dict:
    return _run(publicar.resolver_duda, session, escaneo_id, principal.negocio_id, data.resolver_duda)


@router.post("/menu/escaneos/{escaneo_id}/publicar")
def publicar_escaneo(escaneo_id: int, session: Db, principal: Annotated[Principal, Manager]) -> dict:
    return _run(publicar.publicar, session, escaneo_id, principal.negocio_id, principal.personal_id)


@router.post("/menu/escaneos/{escaneo_id}/descartar")
def descartar_escaneo(escaneo_id: int, session: Db, principal: Annotated[Principal, Manager]) -> dict:
    return _run(publicar.descartar, session, escaneo_id, principal.negocio_id, principal.personal_id)


@router.post("/menu/escaneos/{escaneo_id}/revertir")
def revertir_escaneo(escaneo_id: int, session: Db, principal: Annotated[Principal, Manager]) -> dict:
    return _run(publicar.revertir, session, escaneo_id, principal.negocio_id, principal.personal_id)
