"""Step 3: the customer asks for the bill: split + tip, ABIERTA -> CUENTA_PEDIDA."""

from sqlmodel import Session, select

from app import db
from app.services import ledger
from app.services.money import split
from app.services.states import transition_sesion


class CuentaRefused(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


def _por_consumo(cargos: list, propina_pct: int, keys: list[str]) -> dict[str, int]:
    """Each charge goes to its asignado_a people (all of them if nobody is assigned)."""
    base = {k: 0 for k in keys}
    for c in cargos:
        amount = c.cantidad * c.precio_unitario_congelado
        who = [k for k in (str(a) for a in (c.asignado_a or [])) if k in base] or keys
        share, left = divmod(amount, len(who))
        for k in who:
            base[k] += share
        base[who[0]] += left
    total = sum(base.values())
    tip = (total * propina_pct + 50) // 100
    # Largest remainder: floor each person's tip share, then hand the leftover cents one by one
    # to the biggest fractional parts. Never negative and the sum equals total + tip exactly.
    floors = {k: (v * propina_pct) // 100 for k, v in base.items()}
    rems = {k: (v * propina_pct) % 100 for k, v in base.items()}
    left = tip - sum(floors.values())
    for k in sorted(keys, key=lambda k: (-rems[k], keys.index(k)))[: max(left, 0)]:
        floors[k] += 1
    return {k: base[k] + floors[k] for k in keys}


def shares(cargos: list, propina_pct: int, keys: list[str], *, por_consumo: bool) -> dict[str, int]:
    """Per-person amounts; cobros uses the same function so the bill and the charge match."""
    if por_consumo:
        return _por_consumo(cargos, propina_pct, keys)
    total = sum(c.cantidad * c.precio_unitario_congelado for c in cargos)
    return split(total, propina_pct, keys, keys[0])


def previa(session: Session, sesion_id: int, propina_pct: int, modo: str = "partes_iguales") -> dict:
    """Read-only: the amounts pedir_cuenta would give, without moving the session."""
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        raise CuentaRefused(404, "sesión no encontrada")
    ids = sorted(
        session.exec(
            select(db.ParticipanteT.id).where(
                db.ParticipanteT.sesion_id == sesion_id, db.ParticipanteT.estado == "activo"
            )
        )
    )
    cargos = list(session.exec(select(db.CargoT).where(db.CargoT.sesion_id == sesion_id)))
    total = sum(c.cantidad * c.precio_unitario_congelado for c in cargos)
    keys = [str(i) for i in ids]
    partes = shares(cargos, propina_pct, keys, por_consumo=modo == "por_consumo") if keys else {}
    return {"total": total, "propina": sum(partes.values()) - total if partes else 0, "partes": partes}


def pedir_cuenta(session: Session, sesion_id: int, propina_pct: int, modo: str = "partes_iguales") -> dict:
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        raise CuentaRefused(404, "sesión no encontrada")
    if sesion.estado != "ABIERTA":
        raise CuentaRefused(409, "la cuenta ya fue pedida")
    lugar = session.get(db.LugarT, sesion.lugar_id)
    ids = sorted(
        session.exec(
            select(db.ParticipanteT.id).where(
                db.ParticipanteT.sesion_id == sesion_id,
                db.ParticipanteT.estado == "activo",
            )
        )
    )
    if not ids:
        raise CuentaRefused(422, "no hay participantes en la mesa")
    cargos = list(session.exec(select(db.CargoT).where(db.CargoT.sesion_id == sesion_id)))
    total = sum(c.cantidad * c.precio_unitario_congelado for c in cargos)
    keys = [str(i) for i in ids]
    partes = shares(cargos, propina_pct, keys, por_consumo=modo == "por_consumo")
    sesion.estado = transition_sesion(sesion.estado, "CUENTA_PEDIDA")
    sesion.propina_pct = propina_pct
    sesion.modo_division = "por_consumo" if modo == "por_consumo" else "partes_iguales"
    session.add(sesion)
    session.commit()
    ledger.publish_all(
        [
            (
                lugar.negocio_id,
                sesion_id,
                "CUENTA_PEDIDA",
                "cuenta_pedida",
                {"lugar_id": lugar.id, "total": total, "propina_pct": propina_pct},
            )
        ]
    )
    negocio = session.get(db.NegocioT, lugar.negocio_id)
    return {
        "total": total,
        "propina": sum(partes.values()) - total,
        "partes": partes,
        "negocio": negocio.nombre if negocio else "",
        "lugar": lugar.nombre,
    }
