from typing import Annotated, Literal

from anyio import from_thread
from fastapi import APIRouter, Cookie, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from app import db
from app.schemas import WsEvent
from app.services import mesa, realtime
from app.services import pedidos as service
from app.services.pedidos import PedidoRefused

router = APIRouter()

PersonalHeader = Annotated[int | None, Header(alias="X-Personal-Id")]


def get_session():
    with Session(db.get_engine()) as session:
        yield session


class ItemIn(BaseModel):
    producto_id: Annotated[int, Field(gt=0, strict=True)]
    cantidad: Annotated[int, Field(gt=0, le=99, strict=True)]
    variante_id: int | None = None
    modificadores: list[int] = []
    nota: str | None = None


class PedidoIn(BaseModel):
    origen: Literal["chat", "personal", "voz"]
    items: Annotated[list[ItemIn], Field(min_length=1)]
    participante_id: int | None = None
    nota: str | None = None


class ModificarIn(BaseModel):
    items: Annotated[list[ItemIn], Field(min_length=1)]


def _out(session: Session, pedido: db.PedidoT, posible_duplicado: bool | None = None) -> dict:
    out = {
        "id": pedido.id,
        "sesion_id": pedido.sesion_id,
        "participante_id": pedido.participante_id,
        "estado": pedido.estado,
        "nota": pedido.nota,
        "total_cents": service.total_cents(session, pedido),
    }
    if posible_duplicado is not None:
        out["posible_duplicado"] = posible_duplicado
    return out


def _notify(pedido: db.PedidoT) -> None:
    event = WsEvent(
        tipo="cuenta.actualizada",
        topic=f"sesion:{pedido.sesion_id}",
        sesion_id=pedido.sesion_id,
        estado="ABIERTA",
        detalle={"pedido_id": pedido.id, "pedido_estado": pedido.estado},
    )
    from_thread.run_sync(realtime.publish, event.topic, event.model_dump(mode="json"))


def _guard(call):
    try:
        return call()
    except PedidoRefused as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from error


@router.post("/sesiones/{sesion_id}/pedidos", status_code=201)
def crear_pedido(
    sesion_id: int,
    body: PedidoIn,
    session: Annotated[Session, Depends(get_session)],
    personal_id: PersonalHeader = None,
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    pedido, duplicado = _guard(
        lambda: service.crear(
            session,
            sesion_id,
            [i.model_dump() for i in body.items],
            body.origen,
            body.participante_id,
            personal_id,
            body.nota,
            mesa.read_cookie(apy_cliente),
        )
    )
    _notify(pedido)
    return _out(session, pedido, duplicado)


@router.get("/pedidos")
def listar_pedidos(
    session: Annotated[Session, Depends(get_session)],
    personal_id: PersonalHeader = None,
    estado: str | None = None,
) -> list[dict]:
    personal = _guard(lambda: service.staff_negocio(session, personal_id))
    return [_out(session, p) for p in service.listar(session, personal.negocio_id, estado)]


def _accion(accion: str):
    def endpoint(
        pedido_id: int,
        session: Annotated[Session, Depends(get_session)],
        personal_id: PersonalHeader = None,
    ) -> dict:
        pedido = _guard(lambda: service.cambiar_estado(session, pedido_id, personal_id, accion))
        _notify(pedido)
        return _out(session, pedido)

    return endpoint


for _nombre in ("aceptar", "rechazar", "preparar", "entregar"):
    router.add_api_route(f"/pedidos/{{pedido_id}}/{_nombre}", _accion(_nombre), methods=["POST"])


@router.post("/pedidos/{pedido_id}/modificar")
def modificar_pedido(
    pedido_id: int,
    body: ModificarIn,
    session: Annotated[Session, Depends(get_session)],
    personal_id: PersonalHeader = None,
) -> dict:
    pedido = _guard(
        lambda: service.modificar(
            session, pedido_id, personal_id, [i.model_dump() for i in body.items]
        )
    )
    _notify(pedido)
    return _out(session, pedido)


@router.post("/pedidos/recalcular")
def recalcular_pedidos(
    session: Annotated[Session, Depends(get_session)],
    personal_id: PersonalHeader = None,
) -> list[dict]:
    """Call after a catalog price change: open orders are re-priced and each customer is told."""
    personal = _guard(lambda: service.staff_negocio(session, personal_id))
    avisados = []
    for sesion_id, pedido_id, total in service.recalcular_pendientes(session, personal.negocio_id):
        event = WsEvent(
            tipo="cuenta.actualizada",
            topic=f"sesion:{sesion_id}",
            sesion_id=sesion_id,
            estado="ABIERTA",
            detalle={"pedido_id": pedido_id, "total_cents": total, "motivo": "precio_cambiado"},
        )
        from_thread.run_sync(realtime.publish, event.topic, event.model_dump(mode="json"))
        avisados.append({"pedido_id": pedido_id, "sesion_id": sesion_id, "total_cents": total})
    return avisados
