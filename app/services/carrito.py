"""Customer cart for the digital menu (APY-088).

The cart lives in process memory (per session + participant): it is a draft, not
money. Prices and totals are always computed here from the catalog; nothing the
client sends about prices is read. Only `enviar` creates a pedido.
"""

from threading import Lock

from sqlmodel import Session, select

from app import db
from app.services import pedidos
from app.services.pedidos import PedidoRefused

_CARTS: dict[tuple[int, int], dict[int, int]] = {}
_LOCK = Lock()
MAX_LINES = 40


def reset() -> None:
    with _LOCK:
        _CARTS.clear()


def _participante(session: Session, sesion_id: int, participante_id: int, cliente_id: int | None):
    cuenta = session.get(db.SesionT, sesion_id)
    if cuenta is None:
        raise PedidoRefused(404, "Sesión no encontrada")
    participante = session.get(db.ParticipanteT, participante_id)
    if participante is None or participante.sesion_id != sesion_id:
        raise PedidoRefused(404, "Participante no encontrado")
    if cliente_id is None or cliente_id != participante.cliente_id:
        raise PedidoRefused(403, "No puedes ver ni editar el carrito de otra persona")
    if participante.estado != "activo":
        raise PedidoRefused(403, "El participante no está activo en la sesión")
    return cuenta, participante


def _view(session: Session, sesion_id: int, participante_id: int) -> dict:
    lineas = _CARTS.get((sesion_id, participante_id), {})
    items = []
    total = 0
    for producto_id, cantidad in lineas.items():
        producto = session.get(db.ProductoT, producto_id)
        if producto is None:
            continue
        unitario = producto.precio_base
        items.append(
            {
                "producto_id": producto_id,
                "nombre": producto.nombre,
                "cantidad": cantidad,
                "precio_unitario_cents": unitario,
                "subtotal_cents": unitario * cantidad,
                "disponible": producto.disponible and not producto.precio_a_confirmar,
            }
        )
        total += unitario * cantidad
    pendientes = session.exec(
        select(db.PedidoT)
        .where(db.PedidoT.sesion_id == sesion_id, db.PedidoT.participante_id == participante_id)
        .order_by(db.PedidoT.id)
    ).all()
    cuenta = session.get(db.SesionT, sesion_id)
    lugar = session.get(db.LugarT, cuenta.lugar_id)
    return {
        "negocio_id": lugar.negocio_id,
        "items": items,
        "total_cents": total,
        "pedidos": [
            {
                "id": p.id,
                "estado": p.estado,
                "total_cents": pedidos.total_cents(session, p),
                "motivo": p.nota if p.estado == "RECHAZADO" else None,
            }
            for p in pendientes
        ],
    }


def ver(session: Session, sesion_id: int, participante_id: int, cliente_id: int | None) -> dict:
    _participante(session, sesion_id, participante_id, cliente_id)
    return _view(session, sesion_id, participante_id)


def poner(
    session: Session, sesion_id: int, participante_id: int, cliente_id: int | None, producto_id: int, cantidad: int
) -> dict:
    cuenta, _ = _participante(session, sesion_id, participante_id, cliente_id)
    lugar = session.get(db.LugarT, cuenta.lugar_id)
    if cantidad > 0:
        producto = session.get(db.ProductoT, producto_id)
        if producto is None or producto.negocio_id != lugar.negocio_id or not producto.disponible:
            raise PedidoRefused(422, "Ese producto no está disponible")
        if producto.precio_a_confirmar:
            raise PedidoRefused(422, "Precio a confirmar: pídelo con el mesero")
    with _LOCK:
        lineas = _CARTS.setdefault((sesion_id, participante_id), {})
        if cantidad <= 0:
            lineas.pop(producto_id, None)
        else:
            if producto_id not in lineas and len(lineas) >= MAX_LINES:
                raise PedidoRefused(422, "El carrito tiene demasiados productos")
            lineas[producto_id] = cantidad
    return _view(session, sesion_id, participante_id)


def enviar(session: Session, sesion_id: int, participante_id: int, cliente_id: int | None):
    _participante(session, sesion_id, participante_id, cliente_id)
    with _LOCK:
        lineas = dict(_CARTS.get((sesion_id, participante_id), {}))
    if not lineas:
        raise PedidoRefused(422, "Tu carrito está vacío")
    items = [{"producto_id": producto_id, "cantidad": cantidad} for producto_id, cantidad in lineas.items()]
    pedido, _ = pedidos.crear(session, sesion_id, items, "chat", participante_id, None, None, cliente_id)
    with _LOCK:
        _CARTS.pop((sesion_id, participante_id), None)
    return pedido
