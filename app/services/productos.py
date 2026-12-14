"""Catalog management (APY-061): sections, products, variants, modifiers and the live menu."""

from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

from sqlmodel import Session, select

from app import db
from app.services import auditoria, realtime

MX = ZoneInfo("America/Mexico_City")
EDITORS = ("dueño", "encargado")
# Fields PATCH /productos/{id} may change (price is handled apart: it writes history).
EDITABLE = (
    "nombre", "descripcion", "seccion_id", "destacado_casa", "etiquetas_confirmadas",
    "alergenos_declarados", "horario_desde", "horario_hasta", "requiere_confirmacion",
    "foto_url", "precio_a_confirmar", "vigente_hasta", "activo", "alias", "nuevo_hasta",
)


class ProductoRefused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def ahora() -> datetime:
    return datetime.now(MX)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def require_editor(session: Session, personal_id: int | None, negocio_id: int) -> db.PersonalT:
    personal = session.get(db.PersonalT, personal_id) if personal_id else None
    if personal is None or not personal.activo or personal.negocio_id != negocio_id:
        raise ProductoRefused(401, "Personal no identificado")
    if personal.rol not in EDITORS:
        raise ProductoRefused(403, "Solo dueño o encargado pueden editar el catálogo")
    return personal


def get_producto(session: Session, producto_id: int) -> db.ProductoT:
    producto = session.get(db.ProductoT, producto_id)
    if producto is None:
        raise ProductoRefused(404, "Producto no encontrado")
    return producto


# Columns that cannot be null: an explicit null in a PATCH is refused, not stored.
NOT_NULL = (
    "nombre", "precio_base", "destacado_casa", "etiquetas_confirmadas", "alergenos_declarados",
    "requiere_confirmacion", "precio_a_confirmar", "activo", "alias",
)


def _audit_value(value):
    return value.isoformat() if isinstance(value, datetime) else value


def check_seccion(session: Session, negocio_id: int, seccion_id: int | None) -> None:
    """A product may only sit in a section of its own business."""
    if seccion_id is None:
        return
    seccion = session.get(db.SeccionMenuT, seccion_id)
    if seccion is None or seccion.negocio_id != negocio_id:
        raise ProductoRefused(422, "La sección no pertenece a este negocio")


def create_producto(session: Session, negocio_id: int, personal: db.PersonalT, data: dict) -> db.ProductoT:
    check_seccion(session, negocio_id, data.get("seccion_id"))
    producto = db.ProductoT(negocio_id=negocio_id, **data)
    session.add(producto)
    session.flush()
    auditoria.registrar(
        session, negocio_id, f"personal:{personal.id}", "producto.creado",
        {"producto_id": producto.id, "precio_base": producto.precio_base},
    )
    session.commit()
    session.refresh(producto)
    return producto


def edit_producto(session: Session, producto: db.ProductoT, personal: db.PersonalT, changes: dict) -> db.ProductoT:
    cambios: dict = {}
    for name in NOT_NULL:
        if name in changes and changes[name] is None:
            raise ProductoRefused(422, f"{name} no puede ser nulo")
    if changes.get("seccion_id") != producto.seccion_id:
        check_seccion(session, producto.negocio_id, changes.get("seccion_id"))
    nuevo_precio = changes.get("precio_base")
    if nuevo_precio is not None and nuevo_precio != producto.precio_base:
        session.add(
            db.HistorialPrecioT(
                producto_id=producto.id,
                precio_anterior=producto.precio_base,
                precio_nuevo=nuevo_precio,
                cambiado_por_personal_id=personal.id,
            )
        )
        cambios["precio_base"] = [producto.precio_base, nuevo_precio]
        producto.precio_base = nuevo_precio  # open cargos keep precio_unitario_congelado
    for name in EDITABLE:
        if name in changes and getattr(producto, name) != changes[name]:
            setattr(producto, name, changes[name])
            cambios[name] = _audit_value(changes[name])
    session.add(producto)
    auditoria.registrar(
        session, producto.negocio_id, f"personal:{personal.id}", "producto.editado",
        {"producto_id": producto.id, "cambios": cambios},
    )
    session.commit()
    session.refresh(producto)
    return producto


def set_disponibilidad(session: Session, producto: db.ProductoT, personal: db.PersonalT, disponible: bool) -> db.ProductoT:
    producto.disponible = disponible
    session.add(producto)
    auditoria.registrar(
        session, producto.negocio_id, f"personal:{personal.id}",
        "producto.disponible" if disponible else "producto.agotado",
        {"producto_id": producto.id},
    )
    session.commit()
    session.refresh(producto)
    return producto


def publish_agotado(producto: db.ProductoT) -> None:
    """Call from the event loop (async route): asyncio queues are not thread-safe."""
    realtime.publish(
        f"negocio:{producto.negocio_id}",
        {
            "tipo": "producto_agotado",
            "topic": f"negocio:{producto.negocio_id}",
            "estado": "agotado",
            "detalle": {"producto_id": producto.id, "nombre": producto.nombre},
        },
    )


def _hhmm(value: str) -> time:
    hour, minute = value.split(":")
    return time(int(hour), int(minute))


def esta_en_horario(producto: db.ProductoT, ahora_: datetime) -> bool:
    desde, hasta = producto.horario_desde, producto.horario_hasta
    if not desde and not hasta:
        return True
    current = ahora_.astimezone(MX).time()
    start = _hhmm(desde) if desde else time.min
    end = _hhmm(hasta) if hasta else time.max
    if start <= end:
        return start <= current < end
    return current >= start or current < end  # overnight window


def visible_ahora(producto: db.ProductoT, ahora_: datetime) -> bool:
    if not producto.activo or not producto.disponible:
        return False
    if producto.vigente_hasta is not None and _aware(producto.vigente_hasta) <= ahora_:
        return False
    return esta_en_horario(producto, ahora_)


def _producto_out(session: Session, producto: db.ProductoT) -> dict:
    variantes = session.exec(select(db.VarianteT).where(db.VarianteT.producto_id == producto.id)).all()
    modificadores = session.exec(
        select(db.ModificadorT).where(db.ModificadorT.producto_id == producto.id)
    ).all()
    return {
        "id": producto.id,
        "nombre": producto.nombre,
        "tipo": producto.tipo,
        "descripcion": producto.descripcion,
        "precio_base": producto.precio_base,
        "precio_a_confirmar": producto.precio_a_confirmar,
        "destacado_casa": producto.destacado_casa,
        "etiquetas": producto.etiquetas_confirmadas,
        "alergenos": producto.alergenos_declarados,
        "requiere_confirmacion": producto.requiere_confirmacion,
        "foto_url": producto.foto_url,
        "vigente_hasta": producto.vigente_hasta,
        "variantes": [
            {"id": v.id, "nombre": v.nombre, "precio_cents": v.precio_cents if v.precio_cents is not None else producto.precio_base}
            for v in variantes
        ],
        "modificadores": [
            {"id": m.id, "nombre": m.nombre, "precio_extra_cents": m.precio_extra_cents}
            for m in modificadores
        ],
    }


def build_admin_list(session: Session, negocio_id: int) -> list[dict]:
    """Every product of the business, including inactive, sold-out and out-of-hours ones."""
    rows = session.exec(
        select(db.ProductoT).where(db.ProductoT.negocio_id == negocio_id).order_by(db.ProductoT.id)
    ).all()
    return [
        {
            **_producto_out(session, p),
            "seccion_id": p.seccion_id,
            "activo": p.activo,
            "disponible": p.disponible,
            "horario_desde": p.horario_desde,
            "horario_hasta": p.horario_hasta,
        }
        for p in rows
    ]


def build_menu(session: Session, negocio_id: int) -> dict:
    now = ahora()
    secciones = session.exec(
        select(db.SeccionMenuT).where(db.SeccionMenuT.negocio_id == negocio_id).order_by(db.SeccionMenuT.orden, db.SeccionMenuT.id)
    ).all()
    productos = [
        p
        for p in session.exec(
            select(db.ProductoT).where(db.ProductoT.negocio_id == negocio_id).order_by(db.ProductoT.id)
        )
        if visible_ahora(p, now)
    ]
    groups: list[tuple[int | None, str, list[dict]]] = [(s.id, s.nombre, []) for s in secciones]
    groups.append((None, "Otros", []))
    by_id = {gid: items for gid, _, items in groups}
    for producto in productos:
        target = producto.seccion_id if producto.seccion_id in by_id else None
        by_id[target].append(_producto_out(session, producto))
    return {
        "negocio_id": negocio_id,
        "secciones": [
            {"id": gid, "nombre": nombre, "productos": items}
            for gid, nombre, items in groups
            if items or gid is not None
        ],
    }
