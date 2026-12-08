import threading

from sqlalchemy import func
from sqlmodel import Session, select

from app import db
from app.schemas import SesionEstado


class CargoRefused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


# Confirmations already applied, keyed by (sesion, Idempotency-Key). Value: (lines, total).
# In-process only: a restart forgets them. The persistent column belongs to app/db.py (APY-002).
_confirmadas: dict[tuple[int, str], tuple[tuple[tuple[int, int], ...], int]] = {}
_confirmadas_lock = threading.Lock()


def confirm_order(
    session: Session,
    session_id: int,
    lines: list[tuple[int, int]],
    idempotency_key: str | None = None,
) -> int:
    if idempotency_key is None:
        return _apply_order(session, session_id, lines)
    fingerprint = tuple(sorted(lines))
    with _confirmadas_lock:
        previa = _confirmadas.get((session_id, idempotency_key))
        if previa is not None:
            previous_lines, total = previa
            if previous_lines != fingerprint:
                raise CargoRefused(
                    422, "La clave de idempotencia ya se usó con otro pedido"
                )
            return total
        total = _apply_order(session, session_id, lines)
        _confirmadas[(session_id, idempotency_key)] = (fingerprint, total)
        return total


def _apply_order(session: Session, session_id: int, lines: list[tuple[int, int]]) -> int:
    cuenta = session.exec(
        select(db.SesionT).where(db.SesionT.id == session_id).with_for_update()
    ).one_or_none()
    if cuenta is None:
        raise CargoRefused(404, "Sesión no encontrada")
    if cuenta.estado != SesionEstado.ABIERTA:
        raise CargoRefused(409, "La sesión ya no admite pedidos")

    lugar = session.get(db.LugarT, cuenta.lugar_id)
    product_ids = {product_id for product_id, _ in lines}
    products = session.exec(
        select(db.ProductoT).where(
            db.ProductoT.negocio_id == lugar.negocio_id,
            db.ProductoT.disponible.is_(True),
            db.ProductoT.id.in_(product_ids),
        )
    )
    prices = {product.id: product.precio_base for product in products}
    if prices.keys() != product_ids:
        raise CargoRefused(422, "El pedido contiene productos no disponibles")

    session.add_all(
        [
            db.CargoT(
                sesion_id=session_id,
                producto_id=product_id,
                cantidad=quantity,
                precio_unitario_congelado=prices[product_id],
            )
            for product_id, quantity in lines
        ]
    )
    total_cents = session.exec(
        select(
            func.sum(db.CargoT.cantidad * db.CargoT.precio_unitario_congelado)
        ).where(db.CargoT.sesion_id == session_id)
    ).one()
    session.commit()
    return total_cents
