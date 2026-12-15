"""APY-091: the daily close (corte) of one business. Every number is a sum over `movimiento`
rows (and the cobros, sessions and audit rows they point to) of that local day, so any figure
can be reproduced with a query. Money is integer cents; the day is Mexico City's."""

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Session, select

from app import db

TZ = ZoneInfo("America/Mexico_City")
METODOS = {"codi_push": "codi", "codi_qr": "codi", "link": "tarjeta", "efectivo": "efectivo", "terminal": "terminal"}
TOP = 5


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def hoy(ahora: datetime | None = None) -> date:
    return (ahora or datetime.now(UTC)).astimezone(TZ).date()


def _bounds(fecha: date) -> tuple[datetime, datetime]:
    """The local day as UTC instants (SQLModel binds only timezone-aware datetimes)."""

    def utc(d: date) -> datetime:
        return datetime.combine(d, time.min, TZ).astimezone(UTC)

    return utc(fecha), utc(fecha + timedelta(days=1))


def _pct(parte: int, total: int) -> float:
    return round(100 * parte / total, 1) if total else 0.0


def corte(session: Session, negocio_id: int, fecha: date) -> dict:
    desde, hasta = _bounds(fecha)
    cobros = session.exec(
        select(db.CobroT)
        .join(db.SesionT, db.SesionT.id == db.CobroT.sesion_id)
        .join(db.LugarT, db.LugarT.id == db.SesionT.lugar_id)
        .where(
            db.LugarT.negocio_id == negocio_id,
            db.CobroT.estado == "PAGADO",
            db.CobroT.pagado_en >= desde,
            db.CobroT.pagado_en < hasta,
        )
        .order_by(db.CobroT.id)
    ).all()
    ids = [c.id for c in cobros]
    cobrado: dict[int, int] = defaultdict(int)  # what the ledger says each cobro received
    if ids:
        for cobro_id, monto in session.exec(
            select(db.MovimientoT.cobro_id, db.MovimientoT.monto).where(
                db.MovimientoT.cobro_id.in_(ids), db.MovimientoT.tipo == "cobro_pagado"
            )
        ):
            cobrado[cobro_id] += monto
    ventas = sum(cobrado.values())
    sesiones = sorted({c.sesion_id for c in cobros})

    montos = {m: 0 for m in dict.fromkeys(METODOS.values())}
    for c in cobros:
        grupo = METODOS.get(c.metodo, "otros")
        montos[grupo] = montos.get(grupo, 0) + cobrado[c.id]
    por_metodo = {
        m: {"monto_cents": v, "pct": _pct(v, ventas)} for m, v in montos.items() if v or m in METODOS.values()
    }

    cargos = (
        session.exec(
            select(db.CargoT).where(db.CargoT.sesion_id.in_(sesiones), db.CargoT.cancelado_en.is_(None))
        ).all()
        if sesiones
        else []
    )
    productos: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    for g in cargos:
        productos[g.producto_id][0] += g.cantidad
        productos[g.producto_id][1] += g.cantidad * g.precio_unitario_congelado
    top = []
    for producto_id, (cantidad, importe) in sorted(productos.items(), key=lambda kv: (-kv[1][1], kv[0]))[:TOP]:
        p = session.get(db.ProductoT, producto_id)
        top.append(
            {"producto": p.nombre if p else f"Producto {producto_id}", "cantidad": cantidad, "ventas_cents": importe}
        )

    personal = session.exec(select(db.PersonalT).where(db.PersonalT.negocio_id == negocio_id)).all()
    por_persona = {p.id: {"efectivo": 0, "terminal": 0, "propinas": 0, "cancelaciones": 0} for p in personal}
    for c in cobros:
        if c.creado_por_personal_id in por_persona and c.metodo in ("efectivo", "terminal"):
            por_persona[c.creado_por_personal_id][c.metodo] += cobrado[c.id]
    sin_asignar = _repartir_propinas(cobros, cargos, por_persona)
    nombres = {p.id: p.nombre for p in personal}
    cancelados: dict[str, int] = defaultdict(int)
    for actor in session.exec(
        select(db.AuditoriaT.actor).where(
            db.AuditoriaT.negocio_id == negocio_id,
            db.AuditoriaT.accion == "cargo.cancelado",
            db.AuditoriaT.creado_en >= desde,
            db.AuditoriaT.creado_en < hasta,
        )
    ):
        cancelados[actor] += 1
    for pid, nombre in nombres.items():
        por_persona[pid]["cancelaciones"] = cancelados.get(nombre, 0)
    empleados = [
        {
            "personal_id": pid,
            "nombre": nombres[pid],
            "efectivo_cents": v["efectivo"],
            "terminal_cents": v["terminal"],
            "propinas_cents": v["propinas"],
            "cancelaciones": v["cancelaciones"],
        }
        for pid, v in por_persona.items()
        if any(v.values())
    ]

    alertas = session.exec(
        select(db.AlertaT).where(
            db.AlertaT.negocio_id == negocio_id, db.AlertaT.creada_en >= desde, db.AlertaT.creada_en < hasta
        )
    ).all()
    por_tipo: dict[str, int] = defaultdict(int)
    for a in alertas:
        por_tipo[a.tipo] += 1

    return {
        "fecha": fecha.isoformat(),
        "ventas_cents": ventas,
        "sesiones": len(sesiones),
        "ticket_promedio_cents": ventas // len(sesiones) if sesiones else 0,
        "propinas_cents": sum(c.propina for c in cobros),
        "propinas_sin_asignar_cents": sin_asignar,
        "por_metodo": por_metodo,
        "top_productos": top,
        "empleados": empleados,
        "alertas": {
            "total": len(alertas),
            "atendidas": sum(a.atendida_en is not None for a in alertas),
            "por_tipo": dict(por_tipo),
        },
    }


def _repartir_propinas(cobros, cargos, por_persona) -> int:
    """Tips go to the staff who loaded the session's items, by value; whatever has nobody to
    go to is reported apart. Integer cents: the remainder goes to the first of them."""
    valor: dict[int, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    for g in cargos:
        if g.creado_por_personal_id in por_persona:
            valor[g.sesion_id][g.creado_por_personal_id] += g.cantidad * g.precio_unitario_congelado
    sin_asignar = 0
    for c in cobros:
        if not c.propina:
            continue
        partes = valor.get(c.sesion_id)
        total = sum(partes.values()) if partes else 0
        if not total:
            sin_asignar += c.propina
            continue
        dado = 0
        for pid, v in partes.items():
            parte = c.propina * v // total
            por_persona[pid]["propinas"] += parte
            dado += parte
        por_persona[next(iter(partes))]["propinas"] += c.propina - dado
    return sin_asignar


def resumen(c: dict, negocio: str) -> str:
    """The corte as a WhatsApp text."""
    metodos = " · ".join(f"{m.capitalize()} {v['pct']:g}%" for m, v in c["por_metodo"].items() if v["monto_cents"])
    lineas = [
        f"Corte {c['fecha']} · {negocio}",
        f"Ventas: {money(c['ventas_cents'])} en {c['sesiones']} mesas (ticket promedio {money(c['ticket_promedio_cents'])})",
        f"Propinas: {money(c['propinas_cents'])}",
    ]
    if metodos:
        lineas.append(metodos)
    if c["top_productos"]:
        lineas.append("Lo más vendido: " + ", ".join(f"{t['producto']} x{t['cantidad']}" for t in c["top_productos"][:3]))
    if c["alertas"]["total"]:
        lineas.append(f"Alertas del día: {c['alertas']['total']}")
    return "\n".join(lineas)
