from typing import Annotated

from anyio import from_thread
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session, select

from app import db
from app.routers.webhooks import get_session
from app.schemas import SesionEstado, WsEvent
from app.services import realtime
from app.services.cargos import CargoRefused, confirm_order

router = APIRouter()


class LineaPedido(BaseModel):
    producto_id: Annotated[int, Field(gt=0, strict=True)]
    cantidad: Annotated[int, Field(gt=0, strict=True)]


class Pedido(BaseModel):
    lineas: Annotated[list[LineaPedido], Field(min_length=1)]


class ProductoCatalogo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    tipo: str
    precio_base: int


class Catalogo(BaseModel):
    mesa: str
    negocio: str
    demo_data: bool
    productos: list[ProductoCatalogo]


@router.get("/api/sesiones/{sesion_id}/catalogo")
def ver_catalogo(
    sesion_id: int, session: Annotated[Session, Depends(get_session)]
) -> Catalogo:
    mesa_y_negocio = session.exec(
        select(db.LugarT, db.NegocioT)
        .join(db.SesionT, db.SesionT.lugar_id == db.LugarT.id)
        .join(db.NegocioT, db.NegocioT.id == db.LugarT.negocio_id)
        .where(db.SesionT.id == sesion_id)
    ).one_or_none()
    if mesa_y_negocio is None:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    mesa, negocio = mesa_y_negocio
    productos = session.exec(
        select(db.ProductoT)
        .where(
            db.ProductoT.negocio_id == negocio.id,
            db.ProductoT.disponible.is_(True),
        )
        .order_by(db.ProductoT.id)
    )
    return Catalogo(
        mesa=mesa.nombre,
        negocio=negocio.nombre,
        demo_data=negocio.config_json.get("demo_data") is True,
        productos=[ProductoCatalogo.model_validate(producto) for producto in productos],
    )


@router.post("/api/sesiones/{sesion_id}/cargos", status_code=201)
@router.post("/sesiones/{sesion_id}/cargos", status_code=201)
def confirmar_cargos(
    sesion_id: int,
    pedido: Pedido,
    session: Annotated[Session, Depends(get_session)],
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", min_length=1, max_length=128)
    ] = None,
) -> dict[str, int]:
    try:
        total = confirm_order(
            session,
            sesion_id,
            [(linea.producto_id, linea.cantidad) for linea in pedido.lineas],
            idempotency_key,
        )
    except CargoRefused as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from error
    event = WsEvent(
        tipo="cuenta.actualizada",
        topic=f"sesion:{sesion_id}",
        sesion_id=sesion_id,
        estado=SesionEstado.ABIERTA,
        detalle={"total_cents": total},
    )
    from_thread.run_sync(realtime.publish, event.topic, event.model_dump(mode="json"))
    return {"total_cents": total}
