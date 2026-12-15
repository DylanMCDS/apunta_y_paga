"""APY-092: the loyalty rule of a business and the rewards staff see on a table (staff paths)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints
from sqlmodel import Session

from app import db
from app.config import get_settings
from app.routers.webhooks import get_session
from app.services import historial
from app.services.staff_auth import MANAGERS

Db = Annotated[Session, Depends(get_session)]
router = APIRouter(tags=["lealtad"])


class Regla(BaseModel):
    cada: int = Field(ge=1, le=100)
    recompensa: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


def current_staff(request: Request):
    """The authenticated staff set by the staff middleware (APY-047); None when absent."""
    return getattr(request.state, "staff", None)


def _autorizar(staff, negocio_id: int, *, gerente: bool = False) -> None:
    """A principal only touches its own business; with STAFF_AUTH on, no principal means no access."""
    if staff is None and get_settings().staff_auth:
        raise HTTPException(status_code=401, detail="inicia sesión")
    if staff is not None and getattr(staff, "negocio_id", None) != negocio_id:
        raise HTTPException(status_code=403, detail="negocio ajeno")
    if gerente and staff is not None and getattr(staff, "rol", None) not in MANAGERS:
        raise HTTPException(status_code=403, detail="solo el dueño o el encargado")


@router.get("/negocio/lealtad")
def ver_regla(negocio_id: int, session: Db, staff=Depends(current_staff)) -> dict | None:  # noqa: B008
    _autorizar(staff, negocio_id)
    negocio = session.get(db.NegocioT, negocio_id)
    return historial.regla(negocio) if negocio else None


@router.put("/negocio/lealtad")
def fijar_regla(negocio_id: int, cuerpo: Regla, session: Db, staff=Depends(current_staff)) -> dict:  # noqa: B008
    _autorizar(staff, negocio_id, gerente=True)
    if session.get(db.NegocioT, negocio_id) is None:
        raise HTTPException(status_code=404, detail="negocio no encontrado")
    return historial.guardar_regla(session, negocio_id, cuerpo.cada, cuerpo.recompensa)


@router.get("/negocio/lealtad/mesa/{sesion_id}")
def recompensas_de_la_mesa(sesion_id: int, negocio_id: int, session: Db, staff=Depends(current_staff)) -> list[dict]:  # noqa: B008
    """Who at this table earns a reward with the visit they are about to pay."""
    _autorizar(staff, negocio_id)
    sesion = session.get(db.SesionT, sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id) if sesion else None
    if lugar is None or lugar.negocio_id != negocio_id:
        raise HTTPException(status_code=404, detail="mesa no encontrada")
    return historial.proximas_recompensas(session, sesion_id)
