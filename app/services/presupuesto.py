"""APY-090: the live budget of a participant (idea §4, §8.3, §16.4). Private to the participant,
kept only while the session lives: it is deleted the moment the session is closed.

Money is integer cents; the tip is rounded like the bill's (`(total * pct + 50) // 100`)."""

from datetime import UTC, datetime

from sqlalchemy import UniqueConstraint, event
from sqlalchemy import select as sa_select
from sqlalchemy.orm import Session as SASession
from sqlmodel import Field, Session, SQLModel, select

from app import db
from app.services import optimizador, pedidos

# orders that will (or did) become charges; drafts, rejected and cancelled ones never count
CONTADOS = ("PENDIENTE", "ACEPTADO", "MODIFICADO", "EN_PREPARACION", "ENTREGADO")
MAX_PROPINA_PCT = 30


class PresupuestoT(SQLModel, table=True):
    __tablename__ = "presupuesto"
    __table_args__ = (UniqueConstraint("sesion_id", "participante_id"),)
    id: int | None = Field(default=None, primary_key=True)
    sesion_id: int = Field(foreign_key="sesion.id", index=True)
    participante_id: int = Field(foreign_key="participante.id", index=True)
    monto: int
    incluye_propina: bool = True
    propina_pct: int = 0
    personas: int = 1
    creado_en: datetime = Field(default_factory=lambda: datetime.now(UTC))


class PresupuestoRefused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _fila(session: Session, sesion_id: int, participante_id: int) -> PresupuestoT | None:
    return session.exec(
        select(PresupuestoT).where(
            PresupuestoT.sesion_id == sesion_id, PresupuestoT.participante_id == participante_id
        )
    ).first()


def _propina(base: int, pct: int) -> int:
    return (base * pct + 50) // 100


def fijar(
    session: Session,
    sesion_id: int,
    participante_id: int,
    *,
    monto: int,
    incluye_propina: bool = True,
    propina_pct: int = 0,
    personas: int = 1,
) -> PresupuestoT:
    """Declare (or replace) the participant's budget for this session."""
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        raise PresupuestoRefused(404, "Sesión no encontrada")
    if sesion.estado != "ABIERTA":
        raise PresupuestoRefused(409, "La sesión ya no admite presupuesto")
    if monto <= 0 or not 0 <= propina_pct <= MAX_PROPINA_PCT or not 1 <= personas <= optimizador.MAX_PERSONAS:
        raise PresupuestoRefused(422, "Presupuesto no válido")
    fila = _fila(session, sesion_id, participante_id) or PresupuestoT(
        sesion_id=sesion_id, participante_id=participante_id, monto=monto
    )
    fila.monto, fila.incluye_propina, fila.propina_pct, fila.personas = monto, incluye_propina, propina_pct, personas
    session.add(fila)
    session.commit()
    session.refresh(fila)
    return fila


def borrar(session: Session, sesion_id: int, participante_id: int) -> None:
    fila = _fila(session, sesion_id, participante_id)
    if fila is not None:
        session.delete(fila)
        session.commit()


def _gastado(session: Session, sesion_id: int, participante_id: int) -> int:
    mios = session.exec(
        select(db.PedidoT).where(
            db.PedidoT.sesion_id == sesion_id,
            db.PedidoT.participante_id == participante_id,
            db.PedidoT.estado.in_(CONTADOS),  # type: ignore[attr-defined]
        )
    ).all()
    return sum(pedidos.total_cents(session, p) for p in mios)


def estado(session: Session, sesion_id: int, participante_id: int) -> dict | None:
    """Declared, spent, reserved tip and what is left; None when no budget was declared."""
    fila = _fila(session, sesion_id, participante_id)
    if fila is None:
        return None
    gastado = _gastado(session, sesion_id, participante_id)
    reservada = _propina(gastado, fila.propina_pct) if fila.incluye_propina else 0
    return {
        "declarado_cents": fila.monto,
        "gastado_cents": gastado,
        "propina_reservada_cents": reservada,
        "restante_cents": fila.monto - gastado - reservada,
        "incluye_propina": fila.incluye_propina,
        "propina_pct": fila.propina_pct,
        "personas": fila.personas,
    }


def revisar(session: Session, sesion_id: int, participante_id: int, items: list[dict]) -> dict:
    """Before an order is sent: would it go over the budget? If so, say by how much and offer
    what the optimizer would order instead with what is left."""
    fila = _fila(session, sesion_id, participante_id)
    if fila is None:
        return {"excede_presupuesto": False}
    sesion = session.get(db.SesionT, sesion_id)
    negocio_id = session.get(db.LugarT, sesion.lugar_id).negocio_id
    nuevo = 0
    for item in items:
        producto = session.get(db.ProductoT, item["producto_id"])
        if producto is None or producto.negocio_id != negocio_id:
            raise PresupuestoRefused(404, "Producto no encontrado")
        precio = pedidos._unit_price(session, producto, item.get("variante_id"), item.get("modificadores") or [])
        nuevo += item["cantidad"] * precio
    gastado = _gastado(session, sesion_id, participante_id)
    total = gastado + nuevo
    necesario = total + _propina(total, fila.propina_pct) if fila.incluye_propina else total
    if necesario <= fila.monto:
        return {"excede_presupuesto": False, "restante_despues_cents": fila.monto - necesario}
    alternativa = None
    try:
        sugerencia = optimizador.optimizar(
            session,
            negocio_id,
            presupuesto=fila.monto,
            personas=fila.personas,
            propina_pct=fila.propina_pct if fila.incluye_propina else 0,
            ya_pedido=gastado,
            sesion_id=sesion_id,
        )
        if not sugerencia["insuficiente"] and sugerencia["opciones"]:
            alternativa = sugerencia["opciones"][0]
    except optimizador.OptimizadorError:
        alternativa = None
    return {"excede_presupuesto": True, "excedente_cents": necesario - fila.monto, "alternativa": alternativa}


@event.listens_for(SASession, "before_flush")
def _borrar_al_cerrar(sess, _contexto, _instancias) -> None:
    """§16.4: the budget is not kept. Whatever closes a session, its budgets go in the same flush."""
    cerradas = {
        o.id
        for o in [*sess.dirty, *sess.new]
        if isinstance(o, db.SesionT) and o.estado == "CERRADA" and o.id is not None
    }
    for sesion_id in cerradas:
        for fila in sess.execute(sa_select(PresupuestoT).where(PresupuestoT.sesion_id == sesion_id)).scalars():
            sess.delete(fila)
