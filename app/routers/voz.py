from typing import Annotated

from anyio import from_thread
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, model_validator
from sqlmodel import Session

from app import db
from app.routers.pedidos import get_session
from app.services import productos
from app.services import voz as service
from app.services.pedidos import PedidoRefused

router = APIRouter(tags=["voz"])
PersonalHeader = Annotated[int | None, Header(alias="X-Personal-Id")]


def get_ai_port():
    from app.config import get_settings
    from app.services.ai import get_ai

    return get_ai(get_settings())


class VozIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    transcripcion: str | None = None
    audio_b64: str | None = None

    @model_validator(mode="after")
    def _one_input(self):
        if (self.transcripcion is None) == (self.audio_b64 is None):
            raise ValueError("Envía la transcripción o el audio, no ambos")
        return self


@router.post("/comandas/voz")
def comanda_voz(
    body: VozIn,
    session: Annotated[Session, Depends(get_session)],
    ai: Annotated[object, Depends(get_ai_port)],
    personal_id: PersonalHeader = None,
) -> dict:
    try:
        out = service.procesar(session, ai, personal_id, body.transcripcion, body.audio_b64)
    except PedidoRefused as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from error
    for entry in out["agotado"]:
        producto = session.get(db.ProductoT, entry["producto_id"])
        from_thread.run_sync(productos.publish_agotado, producto)
    return out
