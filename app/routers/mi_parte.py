from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app.routers.cobros import get_pey, get_session
from app.schemas import Cobro
from app.services import mesa
from app.services import mi_parte as service
from app.services.cobros import CobroRefused
from app.services.pey.fake import FakePey

router = APIRouter()


class MiParteBody(BaseModel):
    por_participante_id: int | None = None


class MiParteResponse(BaseModel):
    cobro: Cobro
    demo_data: bool = False


@router.post("/cobros/mi-parte")
def mi_parte(
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object, Depends(get_pey)],
    body: MiParteBody | None = None,
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> MiParteResponse:
    cliente_id = mesa.read_cookie(apy_cliente)
    if cliente_id is None:
        raise HTTPException(status_code=401, detail="entra a la mesa primero")
    try:
        cobro = service.mi_parte(
            session, cliente_id, pey, body.por_participante_id if body else None
        )
    except CobroRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    return MiParteResponse(
        cobro=Cobro.model_validate(cobro.model_dump()), demo_data=isinstance(pey, FakePey)
    )
