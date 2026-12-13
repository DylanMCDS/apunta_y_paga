"""Pedido flow (idea §8.3): create, accept rules, cargos on acceptance, duplicates, rate limit.

Origin and the item fingerprint live in the append-only audit trail (`pedido.creado`), so no
new column is needed. Negocio config keys (all optional): `auto_aceptar_bajo` (cents, default 0 =
never auto-accept), `pedidos_max_por_minuto` (default 5), `duplicado_ventana_min` (default 10).
"""

from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from app import db
from app.schemas import SesionEstado
from app.schemas.v2 import transition_pedido
from app.services import auditoria
from app.services.states import InvalidTransition

ORIGENES = ("chat", "personal", "voz")
_ACEPTADOS = ("ACEPTADO", "EN_PREPARACION", "ENTREGADO")


class PedidoRefused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _now() -> datetime:
    return datetime.now(UTC)


def _context(session: Session, sesion_id: int):
    cuenta = session.get(db.SesionT, sesion_id)
    if cuenta is None:
        raise PedidoRefused(404, "Sesión no encontrada")
    lugar = session.get(db.LugarT, cuenta.lugar_id)
    negocio = session.get(db.NegocioT, lugar.negocio_id)
    return cuenta, negocio


def staff_negocio(session: Session, personal_id: int | None) -> db.PersonalT:
    personal = session.get(db.PersonalT, personal_id) if personal_id else None
    if personal is None or not personal.activo:
        raise PedidoRefused(403, "Solo el personal puede hacer esto")
    return personal


def _products(session: Session, negocio_id: int, items: list[dict]) -> dict[int, db.ProductoT]:
    ids = {item["producto_id"] for item in items}
    found = session.exec(
        select(db.ProductoT).where(
            db.ProductoT.negocio_id == negocio_id,
            db.ProductoT.disponible.is_(True),
            db.ProductoT.id.in_(ids),
        )
    ).all()
    productos = {p.id: p for p in found}
    if productos.keys() != ids:
        raise PedidoRefused(422, "El pedido contiene productos no disponibles")
    return productos


def total_cents(session: Session, pedido: db.PedidoT) -> int:
    """Backend-computed: current prices for open orders, frozen cargos once accepted."""
    if pedido.estado in _ACEPTADOS:
        cargos = session.exec(select(db.CargoT).where(db.CargoT.pedido_id == pedido.id)).all()
        return sum(c.cantidad * c.precio_unitario_congelado for c in cargos)
    items = session.exec(select(db.PedidoItemT).where(db.PedidoItemT.pedido_id == pedido.id)).all()
    precios = {
        p.id: p.precio_base
        for p in session.exec(
            select(db.ProductoT).where(db.ProductoT.id.in_({i.producto_id for i in items}))
        )
    }
    return sum(i.cantidad * precios.get(i.producto_id, 0) for i in items)


def _fingerprint(items: list[dict]) -> list[list[int]]:
    return sorted([i["producto_id"], i["cantidad"]] for i in items)


def _requires_manual(session: Session, negocio: db.NegocioT, cuenta, total: int, productos) -> bool:
    previo = session.exec(
        select(db.PedidoT.id).where(
            db.PedidoT.sesion_id == cuenta.id, db.PedidoT.estado.in_(_ACEPTADOS)
        )
    ).first()
    if previo is None:
        return True
    if any(p.requiere_confirmacion for p in productos.values()):
        return True
    return total > int((negocio.config_json or {}).get("auto_aceptar_bajo", 0))


def crear(
    session: Session,
    sesion_id: int,
    items: list[dict],
    origen: str,
    participante_id: int | None,
    personal_id: int | None,
    nota: str | None = None,
) -> tuple[db.PedidoT, bool]:
    if origen not in ORIGENES:
        raise PedidoRefused(422, "Origen de pedido no válido")
    cuenta, negocio = _context(session, sesion_id)
    if cuenta.estado != SesionEstado.ABIERTA:
        raise PedidoRefused(409, "La sesión ya no admite pedidos")
    config = negocio.config_json or {}
    es_staff = personal_id is not None
    if es_staff:
        staff_negocio(session, personal_id)
    participante = None
    if participante_id is not None:
        participante = session.get(db.ParticipanteT, participante_id)
        if participante is None or participante.sesion_id != sesion_id:
            raise PedidoRefused(404, "Participante no encontrado")
        if participante.estado != "activo":
            raise PedidoRefused(403, "El participante no está activo en la sesión")
    elif not es_staff:
        raise PedidoRefused(403, "Se requiere un participante activo o personal")

    ahora = _now()
    if participante is not None and not es_staff:
        limite = int(config.get("pedidos_max_por_minuto", 5))
        recientes = session.exec(
            select(db.PedidoT.id).where(
                db.PedidoT.participante_id == participante.id,
                db.PedidoT.creado_en >= ahora - timedelta(minutes=1),
            )
        ).all()
        if len(recientes) >= limite:
            raise PedidoRefused(429, "Demasiados pedidos seguidos; espera un momento")

    productos = _products(session, negocio.id, items)
    huella = _fingerprint(items)
    duplicado = False
    if es_staff:
        ventana = ahora - timedelta(minutes=int(config.get("duplicado_ventana_min", 10)))
        previos = session.exec(
            select(db.AuditoriaT).where(
                db.AuditoriaT.negocio_id == negocio.id,
                db.AuditoriaT.accion == "pedido.creado",
                db.AuditoriaT.creado_en >= ventana,
            )
        ).all()
        duplicado = any(
            a.detalle.get("sesion_id") == sesion_id
            and a.detalle.get("origen") == "chat"
            and a.detalle.get("items") == huella
            for a in previos
        )

    pedido = db.PedidoT(
        sesion_id=sesion_id,
        participante_id=participante.id if participante else None,
        estado="PENDIENTE",
        nota=nota,
        creado_en=ahora,
    )
    session.add(pedido)
    session.flush()
    session.add_all(
        [
            db.PedidoItemT(
                pedido_id=pedido.id,
                producto_id=i["producto_id"],
                variante_id=i.get("variante_id"),
                cantidad=i["cantidad"],
                modificadores=i.get("modificadores", []),
                nota=i.get("nota"),
            )
            for i in items
        ]
    )
    auditoria.registrar(
        session,
        negocio.id,
        f"personal:{personal_id}" if es_staff else f"cliente:participante:{participante_id}",
        "pedido.creado",
        {
            "pedido_id": pedido.id,
            "sesion_id": sesion_id,
            "origen": origen,
            "items": huella,
            "posible_duplicado": duplicado,
        },
    )
    total = sum(i["cantidad"] * productos[i["producto_id"]].precio_base for i in items)
    # Staff who typed the order accept it themselves, unless it looks like a repeated chat order.
    if es_staff:
        auto = not duplicado
    else:
        auto = not _requires_manual(session, negocio, cuenta, total, productos)
    session.flush()
    if auto:
        _aceptar(session, pedido, negocio.id, "sistema" if not es_staff else f"personal:{personal_id}")
    session.commit()
    session.refresh(pedido)
    return pedido, duplicado


def _aceptar(session: Session, pedido: db.PedidoT, negocio_id: int, actor: str) -> None:
    pedido.estado = transition_pedido(pedido.estado, "ACEPTADO")
    items = session.exec(select(db.PedidoItemT).where(db.PedidoItemT.pedido_id == pedido.id)).all()
    precios = {
        p.id: p.precio_base
        for p in session.exec(
            select(db.ProductoT).where(db.ProductoT.id.in_({i.producto_id for i in items}))
        )
    }
    for item in items:
        session.add(
            db.CargoT(
                sesion_id=pedido.sesion_id,
                producto_id=item.producto_id,
                cantidad=item.cantidad,
                precio_unitario_congelado=precios[item.producto_id],
                asignado_a=[pedido.participante_id] if pedido.participante_id else [],
                pedido_id=pedido.id,
                variante_id=item.variante_id,
                modificadores=item.modificadores,
            )
        )
    session.add(pedido)
    auditoria.registrar(session, negocio_id, actor, "pedido.aceptado", {"pedido_id": pedido.id})


def _load(session: Session, pedido_id: int, personal_id: int | None):
    pedido = session.get(db.PedidoT, pedido_id)
    if pedido is None:
        raise PedidoRefused(404, "Pedido no encontrado")
    _, negocio = _context(session, pedido.sesion_id)
    personal = staff_negocio(session, personal_id)
    if personal.negocio_id != negocio.id:
        raise PedidoRefused(403, "Solo el personal puede hacer esto")
    return pedido, negocio, f"personal:{personal.id}"


def cambiar_estado(session: Session, pedido_id: int, personal_id: int | None, accion: str) -> db.PedidoT:
    pedido, negocio, actor = _load(session, pedido_id, personal_id)
    destino = {
        "aceptar": "ACEPTADO",
        "rechazar": "RECHAZADO",
        "preparar": "EN_PREPARACION",
        "entregar": "ENTREGADO",
    }[accion]
    try:
        if destino == "ACEPTADO":
            cuenta, _ = _context(session, pedido.sesion_id)
            if cuenta.estado != SesionEstado.ABIERTA:
                raise PedidoRefused(409, "La sesión ya no admite pedidos")
            _aceptar(session, pedido, negocio.id, actor)
        else:
            pedido.estado = transition_pedido(pedido.estado, destino)
            session.add(pedido)
            auditoria.registrar(session, negocio.id, actor, f"pedido.{accion}", {"pedido_id": pedido.id})
    except InvalidTransition as error:
        raise PedidoRefused(409, f"Transición no permitida: {pedido.estado} → {destino}") from error
    session.commit()
    session.refresh(pedido)
    return pedido


def modificar(session: Session, pedido_id: int, personal_id: int | None, items: list[dict]) -> db.PedidoT:
    pedido, negocio, actor = _load(session, pedido_id, personal_id)
    _products(session, negocio.id, items)
    try:
        pedido.estado = transition_pedido(pedido.estado, "MODIFICADO")
    except InvalidTransition as error:
        raise PedidoRefused(409, f"Transición no permitida: {pedido.estado} → MODIFICADO") from error
    for viejo in session.exec(select(db.PedidoItemT).where(db.PedidoItemT.pedido_id == pedido.id)):
        session.delete(viejo)
    session.add_all(
        [
            db.PedidoItemT(
                pedido_id=pedido.id,
                producto_id=i["producto_id"],
                variante_id=i.get("variante_id"),
                cantidad=i["cantidad"],
                modificadores=i.get("modificadores", []),
                nota=i.get("nota"),
            )
            for i in items
        ]
    )
    session.add(pedido)
    auditoria.registrar(session, negocio.id, actor, "pedido.modificado", {"pedido_id": pedido.id})
    session.commit()
    session.refresh(pedido)
    return pedido


def listar(session: Session, negocio_id: int | None, estado: str | None) -> list[db.PedidoT]:
    query = select(db.PedidoT).order_by(db.PedidoT.id)
    if estado:
        query = query.where(db.PedidoT.estado == estado)
    if negocio_id is not None:
        query = (
            query.join(db.SesionT, db.SesionT.id == db.PedidoT.sesion_id)
            .join(db.LugarT, db.LugarT.id == db.SesionT.lugar_id)
            .where(db.LugarT.negocio_id == negocio_id)
        )
    return list(session.exec(query))


def recalcular_pendientes(session: Session, negocio_id: int) -> list[tuple[int, int, int]]:
    """After a price change: (sesion_id, pedido_id, new_total) for each open order, to notify customers.

    Totals of open orders are computed from current prices on read, so nothing is stored here.
    """
    return [
        (p.sesion_id, p.id, total_cents(session, p))
        for p in listar(session, negocio_id, None)
        if p.estado in ("PENDIENTE", "MODIFICADO")
    ]
