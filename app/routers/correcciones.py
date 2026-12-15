from typing import Annotated

from anyio import from_thread
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from app import db
from app.routers.staff_auth import require_staff
from app.schemas import SesionEstado, WsEvent
from app.services import realtime
from app.services.correcciones import CorreccionRefused, cancelar_cargo
from app.services.staff_auth import Principal

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


class CancelacionIn(BaseModel):
    cantidad: Annotated[int, Field(gt=0, strict=True)]
    motivo: Annotated[str, Field(min_length=1, max_length=200)]


@router.post("/cargos/{cargo_id}/cancelar")
@router.post("/api/cargos/{cargo_id}/cancelar")
def cancelar(
    cargo_id: int,
    body: CancelacionIn,
    session: Annotated[Session, Depends(get_session)],
    principal: Annotated[Principal, Depends(require_staff())],
) -> dict[str, int]:
    try:
        sesion_id, total, restante = cancelar_cargo(
            session, cargo_id, principal.personal_id, body.cantidad, body.motivo
        )
    except CorreccionRefused as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from error
    event = WsEvent(
        tipo="cuenta.actualizada",
        topic=f"sesion:{sesion_id}",
        sesion_id=sesion_id,
        estado=SesionEstado.ABIERTA,
        detalle={"total_cents": total},
    )
    from_thread.run_sync(realtime.publish, event.topic, event.model_dump(mode="json"))
    return {"total_cents": total, "cantidad_restante": restante}
