"""Budget optimizer (APY-065, idea §8.4). Pure greedy + local search, no LLM, money in integer cents.

B = presupuesto / (1 + propina) - ya_pedido. Structure: one main per person, an optional drink per
person, a dessert per person only when asked. Three options with forced diversity: mas_pedido,
rinde_mas, descubrimiento. When B cannot cover the cheapest mains it returns those, flagged.
"""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime

from sqlalchemy import func
from sqlmodel import JSON, Column, Field, Session, SQLModel, select

from app import db
from app.services import productos

KINDS = ("mas_pedido", "rinde_mas", "descubrimiento")
A, B_, C, D = 1.0, 0.5, 0.5, 0.3  # weights: popularity, trend, destacado, afinidad


class OptimizadorError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class SugerenciaLogT(SQLModel, table=True):
    __tablename__ = "sugerencia_log"
    id: int | None = Field(default=None, primary_key=True)
    negocio_id: int = Field(index=True)
    sesion_id: int | None = None
    creado_en: datetime = Field(default_factory=lambda: datetime.now(UTC))
    entrada: dict = Field(default_factory=dict, sa_column=Column(JSON))
    opciones: list = Field(default_factory=list, sa_column=Column(JSON))
    elegida: str | None = None
    token_hash: str | None = None  # sha256 of the capability returned to the caller who started the log


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _popularidad(session: Session, negocio_id: int) -> dict[int, float]:
    rows = session.exec(
        select(db.CargoT.producto_id, func.sum(db.CargoT.cantidad))
        .join(db.SesionT, db.SesionT.id == db.CargoT.sesion_id)
        .join(db.LugarT, db.LugarT.id == db.SesionT.lugar_id)
        .where(db.LugarT.negocio_id == negocio_id, db.CargoT.cancelado_en.is_(None))
        .group_by(db.CargoT.producto_id)
    ).all()
    top = max((n for _, n in rows), default=0) or 1
    return {pid: n / top for pid, n in rows}


def _presupuesto_pesos(negocio: db.NegocioT, presupuesto: int, moneda: str) -> tuple[int, str | None]:
    moneda = (moneda or "MXN").upper()
    if moneda == "MXN":
        return presupuesto, None
    rate = (negocio.config_json or {}).get("tipo_cambio", {}).get(moneda)
    if not rate:
        raise OptimizadorError(422, "Indica tu presupuesto en pesos (MXN)")
    pesos = round(presupuesto * float(rate))
    return pesos, f"Convertimos {moneda} a pesos con el tipo de cambio del negocio ({rate} MXN por {moneda})"


MAX_PERSONAS = 20
# giro rules: bars/cafeterias build the "main" from drinks, so there is no separate drink slot
_GIROS_BEBIDA = {"bar", "cantina", "cafeteria", "cafetería", "cafe", "café"}


def _bebida_es_principal(giro: str) -> bool:
    return (giro or "").strip().lower() in _GIROS_BEBIDA


def _rol(producto: db.ProductoT, giro: str = "") -> str:
    tipo = producto.tipo.lower()
    if tipo == "bebida":
        return "principal" if _bebida_es_principal(giro) else "bebida"
    return "postre" if tipo == "postre" else "principal"


def _item(producto: db.ProductoT, rol: str, persona: int) -> dict:
    return {
        "producto_id": producto.id, "nombre": producto.nombre, "cantidad": 1,
        "precio_unitario": producto.precio_base, "rol": rol, "asignado_a": [persona],
    }


def _keys(productos_: list[db.ProductoT], pop: dict, now: datetime, prefs: list[str]) -> dict:
    out = {}
    for p in productos_:
        trend = 1.0 if p.nuevo_hasta and _aware(p.nuevo_hasta) > now else 0.0
        destacado = 1.0 if p.destacado_casa else 0.0
        afinidad = 1.0 if prefs else 0.0
        base = A * pop.get(p.id, 0.0) + B_ * trend + C * destacado + D * afinidad
        out[p.id] = {
            "mas_pedido": base + 1e-6 * (p.precio_base / 1000),
            "rinde_mas": (base + 0.25) / max(p.precio_base, 1),
            "descubrimiento": B_ * trend + C * destacado + 0.5 * (1 - pop.get(p.id, 0.0)),
        }
    return out


def _build(kind: str, slots: list[tuple[int, str]], cands: dict[str, list], keys: dict,
           banned: dict[int, set[int]], budget: int) -> list | None:
    """Greedy pick per slot, shrink to fit, then swap-based local search. None if mains don't fit."""
    def score(p):
        return keys[p.id][kind]

    def allowed(i, p):
        return p.id not in banned.get(i, ())

    chosen: list[db.ProductoT | None] = []
    for i, (_, rol) in enumerate(slots):
        pool = [p for p in cands[rol] if allowed(i, p)] or cands[rol]
        chosen.append(max(pool, key=score) if pool else None)

    def total():
        return sum(p.precio_base for p in chosen if p)

    # shrink: drop optional drinks/desserts (priciest first), then downgrade mains to cheapest
    while total() > budget:
        optional = [i for i, (_, r) in enumerate(slots) if r != "principal" and chosen[i]]
        if optional:
            chosen[max(optional, key=lambda i: chosen[i].precio_base)] = None
            continue
        mains = [i for i, (_, r) in enumerate(slots) if r == "principal"]
        i = max(mains, key=lambda i: chosen[i].precio_base)
        rest = total() - chosen[i].precio_base
        fit = [p for p in cands["principal"] if p.precio_base < chosen[i].precio_base
               and rest + p.precio_base <= budget]
        pool = [p for p in fit if allowed(i, p)] or fit  # keep diversity: prefer unbanned mains
        if not pool:
            cheapest = min(cands["principal"], key=lambda p: p.precio_base)
            if chosen[i].precio_base <= cheapest.precio_base:
                return None
            pool = [cheapest]
        chosen[i] = max(pool, key=score)
    for _ in range(4):  # local search: improve any slot (or fill an empty optional) within budget
        improved = False
        for i, (_, rol) in enumerate(slots):
            cur = chosen[i]
            cur_total = total() - (cur.precio_base if cur else 0)
            best, best_s = cur, score(cur) if cur else float("-inf")
            for p in cands[rol]:
                if allowed(i, p) and cur_total + p.precio_base <= budget and score(p) > best_s:
                    best, best_s = p, score(p)
            if best is not cur:
                chosen[i], improved = best, True
        if not improved:
            break
    return [_item(p, slots[i][1], slots[i][0]) for i, p in enumerate(chosen) if p]


def _distinct(cargos: list, cands: dict, keys: dict, kind: str, budget: int, seen: set) -> list | None:
    """Best single-slot swap that fits the budget and gives an assignment not offered yet."""
    total = sum(c["precio_unitario"] for c in cargos)
    best, best_gain = None, float("-inf")
    for idx, c in enumerate(cargos):
        if c["rol"] != "principal":  # optional drink/dessert: dropping it may free room for a distinct option
            new = cargos[:idx] + cargos[idx + 1:]
            if frozenset((x["producto_id"], x["asignado_a"][0]) for x in new) not in seen:
                gain = -keys[c["producto_id"]][kind] - 1.0  # least preferred: only when no swap fits
                if gain > best_gain:
                    best, best_gain = new, gain
        for p in cands[c["rol"]]:
            if p.id == c["producto_id"] or total - c["precio_unitario"] + p.precio_base > budget:
                continue
            new = cargos[:idx] + [_item(p, c["rol"], c["asignado_a"][0])] + cargos[idx + 1:]
            if frozenset((x["producto_id"], x["asignado_a"][0]) for x in new) in seen:
                continue
            gain = keys[p.id][kind] - keys[c["producto_id"]][kind]
            if gain > best_gain:
                best, best_gain = new, gain
    return best


def _sesion_es_del_negocio(session: Session, negocio_id: int, sesion_id: int) -> bool:
    row = session.exec(
        select(db.SesionT.id).join(db.LugarT, db.LugarT.id == db.SesionT.lugar_id)
        .where(db.SesionT.id == sesion_id, db.LugarT.negocio_id == negocio_id)
    ).first()
    return row is not None


def optimizar(session: Session, negocio_id: int, *, presupuesto: int, personas: int | list[int] = 1,
              propina_pct: int = 0, ya_pedido: int = 0, preferencias: list[str] | None = None,
              bebida: bool = True, postre: bool = False, moneda: str = "MXN",
              sesion_id: int | None = None, now: datetime | None = None) -> dict:
    negocio = session.get(db.NegocioT, negocio_id)
    if negocio is None:
        raise OptimizadorError(404, "Negocio no encontrado")
    now = now or datetime.now(UTC)
    if isinstance(personas, int):
        if not 1 <= personas <= MAX_PERSONAS:  # validate before allocating the list
            raise OptimizadorError(422, f"Indica de 1 a {MAX_PERSONAS} personas distintas")
        personas = list(range(1, personas + 1))
    personas = list(personas)
    if not personas or len(personas) > MAX_PERSONAS or len(set(personas)) != len(personas):
        raise OptimizadorError(422, f"Indica de 1 a {MAX_PERSONAS} personas distintas")
    if sesion_id is not None and not _sesion_es_del_negocio(session, negocio_id, sesion_id):
        raise OptimizadorError(404, "Sesión no encontrada")
    pesos, nota = _presupuesto_pesos(negocio, presupuesto, moneda)
    budget = pesos * 100 // (100 + propina_pct) - ya_pedido
    prefs = [t.strip().lower() for t in (preferencias or [])]

    todos = session.exec(select(db.ProductoT).where(db.ProductoT.negocio_id == negocio_id)).all()
    vivos = [
        p for p in todos
        if productos.visible_ahora(p, now) and not p.requiere_confirmacion
        and not p.precio_a_confirmar and p.precio_base > 0
        and all(t in {e.lower() for e in p.etiquetas_confirmadas} for t in prefs)
    ]
    cands = {"principal": [], "bebida": [], "postre": []}
    for p in vivos:
        cands[_rol(p, negocio.giro)].append(p)
    keys = _keys(vivos, _popularidad(session, negocio_id), now, prefs)

    slots = [(pid, "principal") for pid in personas]
    if bebida and cands["bebida"]:
        slots += [(pid, "bebida") for pid in personas]
    if postre and cands["postre"]:
        slots += [(pid, "postre") for pid in personas]

    opciones, insuficiente = [], False
    if cands["principal"]:
        banned: dict[int, set[int]] = {}
        seen = set()
        for kind in KINDS:
            cargos = _build(kind, slots, cands, keys, banned, budget)
            if cargos is None:
                insuficiente = True
                break
            sig = frozenset((c["producto_id"], c["asignado_a"][0]) for c in cargos)
            if sig in seen:
                cargos = _distinct(cargos, cands, keys, kind, budget, seen) or cargos
                sig = frozenset((c["producto_id"], c["asignado_a"][0]) for c in cargos)
            if sig not in seen:
                seen.add(sig)
                total = sum(c["precio_unitario"] for c in cargos)
                opciones.append({"tipo": kind, "cargos": cargos, "total": total, "sobrante": budget - total})
            for i, (_, rol) in enumerate(slots):
                if rol == "principal":
                    for c in cargos:
                        if c["asignado_a"] == [slots[i][0]] and c["rol"] == "principal":
                            banned.setdefault(i, set()).add(c["producto_id"])
        if insuficiente:
            cheapest = min(cands["principal"], key=lambda p: p.precio_base)
            cargos = [_item(cheapest, "principal", pid) for pid in personas]
            total = sum(c["precio_unitario"] for c in cargos)
            opciones = [{"tipo": "mas_barato", "cargos": cargos, "total": total, "sobrante": budget - total}]

    token = secrets.token_urlsafe(16)
    log = SugerenciaLogT(
        negocio_id=negocio_id, sesion_id=sesion_id, opciones=opciones, token_hash=_hash(token),
        entrada={"presupuesto": presupuesto, "moneda": moneda, "personas": personas,
                 "propina_pct": propina_pct, "ya_pedido": ya_pedido, "preferencias": prefs},
    )
    session.add(log)
    session.commit()
    return {
        "log_id": log.id, "token": token, "presupuesto_util": budget, "insuficiente": insuficiente,
        "nota_moneda": nota, "opciones": opciones,
    }


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def elegir_con_token(session: Session, log_id: int, tipo: str, token: str | None) -> SugerenciaLogT:
    """Public write path: the capability returned by optimizar() proves the caller started this log."""
    log = session.get(SugerenciaLogT, log_id)
    if log is None or not token or not log.token_hash or not hmac.compare_digest(
            log.token_hash, _hash(token)):
        raise OptimizadorError(404, "Sugerencia no encontrada")
    return elegir(session, log_id, tipo, negocio_id=log.negocio_id, sesion_id=log.sesion_id)


def elegir(session: Session, log_id: int, tipo: str, *, negocio_id: int | None = None,
           sesion_id: int | None = None) -> SugerenciaLogT:
    log = session.get(SugerenciaLogT, log_id)
    if log is not None and ((negocio_id is not None and log.negocio_id != negocio_id)
                            or (log.sesion_id is not None and log.sesion_id != sesion_id)):
        log = None  # not the initiating context: look like a miss
    if log is None:
        raise OptimizadorError(404, "Sugerencia no encontrada")
    if tipo not in {o["tipo"] for o in log.opciones}:
        raise OptimizadorError(422, "Opción no ofrecida")
    log.elegida = tipo
    session.add(log)
    session.commit()
    return log
