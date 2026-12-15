from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from app import db
from app.routers import pedidos as pedidos_router
from app.services import carrito as service
from app.services import mesa
from app.services.pedidos import PedidoRefused

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


class PonerIn(BaseModel):
    participante_id: Annotated[int, Field(gt=0, strict=True)]
    producto_id: Annotated[int, Field(gt=0, strict=True)]
    cantidad: Annotated[int, Field(ge=0, le=99, strict=True)]


class EnviarIn(BaseModel):
    participante_id: Annotated[int, Field(gt=0, strict=True)]


def _guard(call):
    try:
        return call()
    except PedidoRefused as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from error


@router.get("/api/sesiones/{sesion_id}/carrito", include_in_schema=False)
@router.get("/sesiones/{sesion_id}/carrito")
def ver_carrito(
    sesion_id: int,
    participante_id: int,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    cliente = mesa.read_cookie(apy_cliente)
    return _guard(lambda: service.ver(session, sesion_id, participante_id, cliente))


@router.patch("/api/sesiones/{sesion_id}/carrito", include_in_schema=False)
@router.patch("/sesiones/{sesion_id}/carrito")
def poner_en_carrito(
    sesion_id: int,
    body: PonerIn,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    cliente = mesa.read_cookie(apy_cliente)
    return _guard(
        lambda: service.poner(session, sesion_id, body.participante_id, cliente, body.producto_id, body.cantidad)
    )


@router.post("/api/sesiones/{sesion_id}/carrito/enviar", status_code=201, include_in_schema=False)
@router.post("/sesiones/{sesion_id}/carrito/enviar", status_code=201)
def enviar_carrito(
    sesion_id: int,
    body: EnviarIn,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    cliente = mesa.read_cookie(apy_cliente)
    pedido = _guard(lambda: service.enviar(session, sesion_id, body.participante_id, cliente))
    pedidos_router._notify(pedido)
    return pedidos_router._out(session, pedido)
