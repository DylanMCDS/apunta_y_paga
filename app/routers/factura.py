"""APY-093: POST /sesiones/{id}/factura. Customer identity from the apy_cliente cookie.

Body optional: the four fiscal fields (asked once, then stored encrypted); omitted = use stored.
"""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services import mesa
from app.services.factura import servicio
from app.services.factura.datos import DatosInvalidos, validar
from app.services.factura.pac import PacNoConfigurado, get_pac
from app.services.pey.llaves import LlavesError

router = APIRouter(tags=["factura"])


class FacturaIn(BaseModel):
    rfc: str
    razon_social: str
    regimen_fiscal: str
    cp: str


@router.post("/sesiones/{sesion_id}/factura")
def emitir_factura(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    body: FacturaIn | None = None,
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    cliente_id = mesa.read_cookie(apy_cliente)
    if cliente_id is None:
        raise HTTPException(status_code=401, detail="Identifícate para facturar")
    fiscal = None
    if body is not None:
        try:
            fiscal = validar(body.rfc, body.razon_social, body.regimen_fiscal, body.cp)
        except DatosInvalidos as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
    try:
        return servicio.facturar(session, sesion_id, cliente_id, get_pac(), fiscal)
    except servicio.FacturaRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from e
    except LlavesError as e:
        raise HTTPException(status_code=503, detail="Cifrado de datos fiscales no configurado") from e
    except PacNoConfigurado as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
