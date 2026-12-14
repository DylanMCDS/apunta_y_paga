"""Step 3: the customer asks for the bill: split + tip, ABIERTA -> CUENTA_PEDIDA."""

from sqlmodel import Session, select

from app import db
from app.services import ledger
from app.services.money import split, split_libre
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


def parse_modo(modo: str) -> tuple[str, int | None, dict[str, int]]:
    """modo_division is stored as text: "uno_paga:7" or "monto_libre:2=5000,3=3000"."""
    nombre, _, resto = modo.partition(":")
    if nombre == "uno_paga":
        return nombre, int(resto) if resto.isdigit() else None, {}
    if nombre == "monto_libre":
        montos = {k: int(v) for k, v in (p.split("=") for p in resto.split(",") if p)}
        return nombre, None, montos
    return nombre, None, {}


def shares(
    cargos: list, propina_pct: int, keys: list[str], *, por_consumo: bool = False, modo: str | None = None
) -> dict[str, int]:
    """Per-person amounts; cobros uses the same function so the bill and the charge match.

    `modo` is the stored modo_division: partes_iguales, por_consumo, "uno_paga:ID" or "monto_libre:ID=CENTS,...".
    Raises ValueError for an impossible uno_paga / monto_libre.
    """
    nombre, pagador, montos = parse_modo(modo or ("por_consumo" if por_consumo else "partes_iguales"))
    if nombre == "por_consumo":
        return _por_consumo(cargos, propina_pct, keys)
    total = sum(c.cantidad * c.precio_unitario_congelado for c in cargos)
    if nombre == "uno_paga":
        if pagador is None or str(pagador) not in keys:
            raise ValueError("quien paga debe estar en la mesa")
        return split_libre(total, propina_pct, keys, keys[0], {str(pagador): total + (total * propina_pct + 50) // 100})
    if nombre == "monto_libre":
        # someone who left the table after the bill was asked no longer holds a fixed amount: the host covers it
        return split_libre(total, propina_pct, keys, keys[0], {k: v for k, v in montos.items() if k in keys})
    return split(total, propina_pct, keys, keys[0])


def modo_texto(modo: str, pagador_id: int | None, montos: dict[str, int] | None) -> str:
    """The text we store in modo_division for the chosen mode (and what shares() reads back)."""
    if modo == "uno_paga":
        return f"uno_paga:{pagador_id}" if pagador_id is not None else "uno_paga"
    if modo == "monto_libre":
        return "monto_libre:" + ",".join(f"{k}={v}" for k, v in sorted((montos or {}).items()))
    return "por_consumo" if modo == "por_consumo" else "partes_iguales"


def _partes(cargos: list, propina_pct: int, keys: list[str], texto: str) -> dict[str, int]:
    nombre, _, montos = parse_modo(texto)
    if nombre == "monto_libre" and (fuera := sorted(set(montos) - set(keys))):
        # request time only: a typed amount for someone not at the table must not shift to the host
        raise CuentaRefused(422, f"participante no activo en la mesa: {', '.join(fuera)}")
    try:
        return shares(cargos, propina_pct, keys, modo=texto)
    except ValueError as e:
        raise CuentaRefused(422, str(e))


def previa(
    session: Session,
    sesion_id: int,
    propina_pct: int,
    modo: str = "partes_iguales",
    pagador_id: int | None = None,
    montos: dict[str, int] | None = None,
) -> dict:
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
    cargos = list(session.exec(select(db.CargoT).where(db.CargoT.sesion_id == sesion_id, db.CargoT.cancelado_en == None)))  # noqa: E711
    total = sum(c.cantidad * c.precio_unitario_congelado for c in cargos)
    keys = [str(i) for i in ids]
    partes = _partes(cargos, propina_pct, keys, modo_texto(modo, pagador_id, montos)) if keys else {}
    return {"total": total, "propina": sum(partes.values()) - total if partes else 0, "partes": partes}


def pedir_cuenta(
    session: Session,
    sesion_id: int,
    propina_pct: int,
    modo: str = "partes_iguales",
    pagador_id: int | None = None,
    montos: dict[str, int] | None = None,
) -> dict:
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
    cargos = list(session.exec(select(db.CargoT).where(db.CargoT.sesion_id == sesion_id, db.CargoT.cancelado_en == None)))  # noqa: E711
    total = sum(c.cantidad * c.precio_unitario_congelado for c in cargos)
    keys = [str(i) for i in ids]
    texto = modo_texto(modo, pagador_id, montos)
    partes = _partes(cargos, propina_pct, keys, texto)
    sesion.estado = transition_sesion(sesion.estado, "CUENTA_PEDIDA")
    sesion.propina_pct = propina_pct
    sesion.modo_division = texto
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
