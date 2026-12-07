from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services.cargos import CargoRefused, confirm_order

router = APIRouter()


class LineaPedido(BaseModel):
    producto_id: Annotated[int, Field(gt=0, strict=True)]
    cantidad: Annotated[int, Field(gt=0, strict=True)]


class Pedido(BaseModel):
    lineas: Annotated[list[LineaPedido], Field(min_length=1)]


@router.post("/sesiones/{sesion_id}/cargos", status_code=201)
def confirmar_cargos(
    sesion_id: int,
    pedido: Pedido,
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, int]:
    try:
        total = confirm_order(
            session,
            sesion_id,
            [(linea.producto_id, linea.cantidad) for linea in pedido.lineas],
        )
    except CargoRefused as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from error
    return {"total_cents": total}
