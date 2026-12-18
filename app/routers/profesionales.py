"""APY-098: the professional per service, the commission % per professional and GET /reportes/comisiones.

Staff only: any staff tags a cargo with the professional who did it; managers (dueño, encargado) set
the commission %; any staff reads the report of their own business."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.config import get_settings
from app.routers.webhooks import get_session
from app.services import profesionales as service
from app.services import reportes
from app.services.staff_auth import MANAGERS

Db = Annotated[Session, Depends(get_session)]
router = APIRouter(tags=["profesionales"])


class TagIn(BaseModel):
    personal_id: int


class ComisionIn(BaseModel):
    porcentaje: int = Field(ge=0, le=100)


def current_staff(request: Request):
    """The authenticated staff set by the staff middleware (APY-047); None when absent."""
    return getattr(request.state, "staff", None)


def _sin_principal(staff) -> None:
    if staff is None and get_settings().staff_auth:
        raise HTTPException(status_code=401, detail="inicia sesión")


def _refused(error: service.ProfesionalRefused) -> HTTPException:
    return HTTPException(status_code=error.status, detail=error.detail)


@router.post("/cargos/{cargo_id}/profesional")
def etiquetar(cargo_id: int, body: TagIn, session: Db, staff=Depends(current_staff)) -> dict:  # noqa: B008
    """Names the professional who performed the cargo; a cargo of another business is refused."""
    _sin_principal(staff)
    negocio = staff.negocio_id if staff is not None else service.negocio_de_cargo(session, cargo_id)
    if negocio is None:
        raise HTTPException(status_code=404, detail="cargo no encontrado")
    try:
        service.tag_cargo(session, negocio, cargo_id, body.personal_id)
    except service.ProfesionalRefused as error:
        raise _refused(error) from error
    session.commit()
    return {"cargo_id": cargo_id, "personal_id": body.personal_id}


@router.put("/negocio/profesionales/{personal_id}/comision")
def comision(personal_id: int, body: ComisionIn, session: Db, staff=Depends(current_staff)) -> dict:  # noqa: B008
    """Managers set a professional's commission %, 0 to 100 of the services he or she performed."""
    _sin_principal(staff)
    if staff is not None and getattr(staff, "rol", None) not in MANAGERS:
        raise HTTPException(status_code=403, detail="solo el dueño o el encargado fija comisiones")
    negocio = staff.negocio_id if staff is not None else service.negocio_de_personal(session, personal_id)
    if negocio is None:
        raise HTTPException(status_code=404, detail="profesional no encontrado")
    try:
        service.set_comision(session, negocio, personal_id, body.porcentaje)
    except service.ProfesionalRefused as error:
        raise _refused(error) from error
    session.commit()
    return {"personal_id": personal_id, "porcentaje": body.porcentaje}


@router.get("/reportes/comisiones")
def reporte(
    negocio_id: int, session: Db, fecha: date | None = None, staff=Depends(current_staff)  # noqa: B008
) -> dict:
    """Commission and tips per professional for one local day; a principal reads only its own business."""
    _sin_principal(staff)
    if staff is not None and getattr(staff, "negocio_id", None) != negocio_id:
        raise HTTPException(status_code=403, detail="negocio ajeno")
    return service.comisiones(session, negocio_id, fecha or reportes.hoy())
