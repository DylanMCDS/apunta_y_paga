"""Cart tools of the virtual waiter (APY-104).

The model may only add/remove/see cart lines and ask to prepare the order. Totals come from the
catalog in code; the pedido is created PENDIENTE only when the customer taps [Enviar pedido].
There is no tool for discounts, prices, charges or other customers: anything else is refused.
"""

from sqlmodel import Session, select

from app import db
from app.services import pedidos
from app.services.ai.port import Tool

BTN_ENVIAR, BTN_CAMBIAR = "Enviar pedido", "Cambiar"
REFUSAL = "Eso no lo puedo hacer yo; escribe «mesero» si quieres que te atienda una persona."

_ID_QTY = {
    "type": "object",
    "properties": {"producto_id": {"type": "integer"}, "cantidad": {"type": "integer"}},
    "required": ["producto_id"],
}
TOOLS = [
    Tool("carrito_agregar", "Agrega un producto del menú al carrito.", _ID_QTY),
    Tool("carrito_quitar", "Quita unidades de un producto del carrito o de un pedido pendiente.", _ID_QTY),
    Tool("carrito_ver", "Muestra el carrito con el total.", {"type": "object", "properties": {}}),
    Tool("enviar_pedido", "Prepara el pedido y pide confirmar con botones.", {"type": "object", "properties": {}}),
]
TOOL_NAMES = tuple(t.name for t in TOOLS)

_CARTS: dict[tuple[int, int], dict[int, int]] = {}


def limpiar() -> None:
    _CARTS.clear()


def _cart(sesion_id: int, participante_id: int) -> dict[int, int]:
    return _CARTS.setdefault((sesion_id, participante_id), {})


def _negocio_id(session: Session, sesion_id: int) -> int:
    cuenta = session.get(db.SesionT, sesion_id)
    return session.get(db.LugarT, cuenta.lugar_id).negocio_id


def _producto(session: Session, sesion_id: int, producto_id: int) -> db.ProductoT | None:
    p = session.get(db.ProductoT, producto_id)
    ok = p is not None and p.activo and p.disponible and p.negocio_id == _negocio_id(session, sesion_id)
    return p if ok else None


def _vista(session: Session, sesion_id: int, participante_id: int) -> dict:
    lineas, total = [], 0
    for pid, cant in _cart(sesion_id, participante_id).items():
        p = session.get(db.ProductoT, pid)
        sub = cant * p.precio_base
        total += sub
        lineas.append({"producto_id": pid, "nombre": p.nombre, "cantidad": cant, "subtotal_cents": sub})
    return {"lineas": lineas, "total_cents": total}


def ver(session: Session, sesion_id: int, participante_id: int) -> dict:
    return _vista(session, sesion_id, participante_id)


def agregar(session: Session, sesion_id: int, participante_id: int, producto_id: int, cantidad: int = 1) -> dict:
    if _producto(session, sesion_id, producto_id) is not None and cantidad > 0:
        cart = _cart(sesion_id, participante_id)
        cart[producto_id] = cart.get(producto_id, 0) + cantidad
    return _vista(session, sesion_id, participante_id)


def _pendiente(session: Session, sesion_id: int, participante_id: int) -> db.PedidoT | None:
    return session.exec(
        select(db.PedidoT)
        .where(
            db.PedidoT.sesion_id == sesion_id,
            db.PedidoT.participante_id == participante_id,
            db.PedidoT.estado == "PENDIENTE",
        )
        .order_by(db.PedidoT.id.desc())
    ).first()


def quitar(session: Session, sesion_id: int, participante_id: int, producto_id: int, cantidad: int = 1) -> dict:
    """Edits the cart; if the product is not there, a PENDIENTE pedido. Accepted cargos are never touched."""
    cart = _cart(sesion_id, participante_id)
    if cantidad > 0 and producto_id in cart:
        cart[producto_id] -= cantidad
        if cart[producto_id] <= 0:
            del cart[producto_id]
    elif cantidad > 0:
        pedido = _pendiente(session, sesion_id, participante_id)
        item = (
            session.exec(
                select(db.PedidoItemT).where(
                    db.PedidoItemT.pedido_id == pedido.id, db.PedidoItemT.producto_id == producto_id
                )
            ).first()
            if pedido
            else None
        )
        if item is not None:
            item.cantidad -= cantidad
            if item.cantidad <= 0:
                session.delete(item)
            else:
                session.add(item)
            session.commit()
    return _vista(session, sesion_id, participante_id)


def enviar_pedido(session: Session, wa, to: str, sesion_id: int, participante_id: int) -> None:
    """Only prepares: shows the summary with [Enviar pedido] [Cambiar]. No pedido row yet."""
    vista = _vista(session, sesion_id, participante_id)
    if not vista["lineas"]:
        wa.send_message(to, "Tu carrito está vacío.")
        return
    resumen = "\n".join(f"{l['cantidad']} × {l['nombre']}" for l in vista["lineas"])
    texto = f"Tu pedido:\n{resumen}\nTotal: ${vista['total_cents'] / 100:,.2f}"
    wa.send_buttons(to, texto, [BTN_ENVIAR, BTN_CAMBIAR])


def responder_boton(session: Session, wa, to: str, sesion_id: int, participante_id: int, boton: str):
    cart = _cart(sesion_id, participante_id)
    if boton == BTN_CAMBIAR:
        wa.send_message(to, "Claro, dime qué quieres agregar o quitar.")
        return None
    if boton != BTN_ENVIAR or not cart:
        return None
    participante = session.get(db.ParticipanteT, participante_id)
    items = [{"producto_id": pid, "cantidad": cant} for pid, cant in cart.items()]
    try:
        pedido, _ = pedidos.crear(
            session, sesion_id, items, "chat", participante_id, None, cliente_id=participante.cliente_id
        )
    except pedidos.PedidoRefused as error:
        wa.send_message(to, error.detail)
        return None
    cart.clear()
    wa.send_message(to, "Pedido enviado; el personal lo confirmará en un momento.")
    return pedido


def notificar_resultado(session: Session, wa, pedido_id: int, accion: str, alternativa: str | None = None) -> None:
    """Push the staff decision (aceptar / rechazar / modificar) to the customer, with an alternative."""
    pedido = session.get(db.PedidoT, pedido_id)
    participante = session.get(db.ParticipanteT, pedido.participante_id) if pedido and pedido.participante_id else None
    cliente = session.get(db.ClienteT, participante.cliente_id) if participante else None
    if cliente is None:
        return
    texto = {
        "aceptar": "Tu pedido fue aceptado.",
        "rechazar": "Lo sentimos, tu pedido fue rechazado.",
        "modificar": "El personal modificó tu pedido.",
    }.get(accion, "Tu pedido cambió.")
    if alternativa and accion != "aceptar":
        texto += f" ¿Te late mejor {alternativa}?"
    wa.send_message(cliente.telefono_e164, texto)


def ejecutar_tool(session: Session, wa, to: str, sesion_id: int, participante_id: int, nombre: str, datos: dict) -> str:
    """Runs a cart tool. Unknown names (discounts, prices, charges, other customers) change nothing."""
    datos = datos if isinstance(datos, dict) else {}
    pid, cant = datos.get("producto_id"), datos.get("cantidad", 1)
    if nombre not in TOOL_NAMES:
        return REFUSAL
    if nombre == "enviar_pedido":
        enviar_pedido(session, wa, to, sesion_id, participante_id)
        return "Te mandé el resumen para confirmar."
    if nombre in ("carrito_agregar", "carrito_quitar"):
        if not isinstance(pid, int) or not isinstance(cant, int):
            return REFUSAL
        fn = agregar if nombre == "carrito_agregar" else quitar
        fn(session, sesion_id, participante_id, pid, cant)
    vista = _vista(session, sesion_id, participante_id)
    if not vista["lineas"]:
        return "Tu carrito está vacío."
    lineas = "\n".join(f"• {l['cantidad']} × {l['nombre']}" for l in vista["lineas"])
    return f"{lineas}\nTotal: ${vista['total_cents'] / 100:,.2f}"
