"""APY-109: the owner asks the business bot a question in plain Spanish. The LLM only picks one query
of a fixed whitelist and its parameters (validated by a schema); the backend runs it filtered by the
asker's own negocio_id over the same ledger-backed numbers as the corte, and phrases the result from
those numbers. No free SQL, no data from the LLM. Only active staff numbers of a business can ask."""

from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app import db
from app.services import reportes
from app.services.ai.port import AIError
from app.services.staff_auth import normalize_phone

MAX_DIAS = 31
SEMANAS_PREP = 4
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


class Consulta(BaseModel):
    """What the LLM extracts. Anything else fails validation and is never executed."""

    consulta: Literal[
        "ventas_rango", "comparar_dias", "propinas_por_persona", "top_productos", "preparar_dia", "no_soportada"
    ]
    fecha: date | None = None  # start of a range / first day / the day asked
    fecha_b: date | None = None  # end of a range / second day
    dia_semana: int | None = Field(default=None, ge=0, le=6)  # 0 = lunes, for preparar_dia


def _rango(session: Session, negocio_id: int, c: Consulta, hoy: date) -> str:
    desde, hasta = c.fecha or hoy, c.fecha_b or c.fecha or hoy
    if hasta < desde:
        desde, hasta = hasta, desde
    hasta = min(hasta, desde + timedelta(days=MAX_DIAS - 1))
    dias = [reportes.corte(session, negocio_id, desde + timedelta(days=i)) for i in range((hasta - desde).days + 1)]
    ventas = sum(d["ventas_cents"] for d in dias)
    sesiones = sum(d["sesiones"] for d in dias)
    return f"Ventas del {desde:%d/%m} al {hasta:%d/%m}: {reportes.money(ventas)} en {sesiones} cuentas."


def _comparar(session: Session, negocio_id: int, c: Consulta, hoy: date) -> str:
    a, b = c.fecha or hoy, c.fecha_b or (c.fecha or hoy) - timedelta(days=7)
    ca, cb = reportes.corte(session, negocio_id, a), reportes.corte(session, negocio_id, b)
    dif = ca["ventas_cents"] - cb["ventas_cents"]
    signo = "+" if dif >= 0 else "-"
    return (
        f"{DIAS[a.weekday()].capitalize()} {a:%d/%m}: {reportes.money(ca['ventas_cents'])} · "
        f"{DIAS[b.weekday()]} {b:%d/%m}: {reportes.money(cb['ventas_cents'])}. "
        f"Diferencia: {signo}{reportes.money(abs(dif))}."
    )


def _propinas(session: Session, negocio_id: int, c: Consulta, hoy: date) -> str:
    dia = c.fecha or hoy
    corte = reportes.corte(session, negocio_id, dia)
    lineas = [f"• {e['nombre']}: {reportes.money(e['propinas_cents'])}" for e in corte["empleados"] if e["propinas_cents"]]
    if corte["propinas_sin_asignar_cents"]:
        lineas.append(f"• Sin asignar: {reportes.money(corte['propinas_sin_asignar_cents'])}")
    if not lineas:
        return f"Sin propinas el {dia:%d/%m}."
    return f"Propinas del {dia:%d/%m} (total {reportes.money(corte['propinas_cents'])}):\n" + "\n".join(lineas)


def _top(session: Session, negocio_id: int, c: Consulta, hoy: date) -> str:
    dia = c.fecha or hoy
    top = reportes.corte(session, negocio_id, dia)["top_productos"]
    if not top:
        return f"Sin ventas el {dia:%d/%m}."
    return f"Lo más vendido el {dia:%d/%m}:\n" + "\n".join(
        f"• {t['producto']}: {t['cantidad']} ({reportes.money(t['ventas_cents'])})" for t in top
    )


def _preparar(session: Session, negocio_id: int, c: Consulta, hoy: date) -> str:
    """Average units per top product over the same weekday of the last weeks."""
    dia = c.dia_semana if c.dia_semana is not None else (hoy + timedelta(days=1)).weekday()
    fechas = [hoy - timedelta(days=d) for d in range(1, SEMANAS_PREP * 7 + 1) if (hoy - timedelta(days=d)).weekday() == dia]
    unidades: dict[str, int] = {}
    for f in fechas:
        for t in reportes.corte(session, negocio_id, f)["top_productos"]:
            unidades[t["producto"]] = unidades.get(t["producto"], 0) + t["cantidad"]
    if not unidades:
        return f"Aún no hay ventas de {DIAS[dia]}s para sugerir qué preparar."
    orden = sorted(unidades.items(), key=lambda kv: (-kv[1], kv[0]))[: reportes.TOP]
    return f"Para el {DIAS[dia]} (promedio de los últimos {len(fechas)}):\n" + "\n".join(
        f"• {n}: ~{round(u / len(fechas))}" for n, u in orden
    )


CONSULTAS = {
    "ventas_rango": _rango,
    "comparar_dias": _comparar,
    "propinas_por_persona": _propinas,
    "top_productos": _top,
    "preparar_dia": _preparar,
}

SOPORTADAS = (
    "Puedo responder:\n"
    "• ventas de un día o de un rango de fechas\n"
    "• comparar dos días (ej. hoy vs el viernes pasado)\n"
    "• propinas por persona\n"
    "• lo más vendido\n"
    "• qué preparar para mañana o para un día de la semana"
)


def _personal(session: Session, telefono: str) -> db.PersonalT | None:
    clave = normalize_phone(telefono)
    for p in session.exec(select(db.PersonalT).where(db.PersonalT.activo.is_(True))):
        if p.telefono and clave and normalize_phone(p.telefono) == clave:
            return p
    return None


def _prompt(texto: str, hoy: date) -> str:
    return (
        "Eres el asistente de un negocio. Elige UNA consulta para la pregunta del dueño y extrae sus parámetros "
        f"(fechas ISO). Hoy es {DIAS[hoy.weekday()]} {hoy.isoformat()}. Consultas: {', '.join(CONSULTAS)}; "
        "si ninguna aplica usa no_soportada. dia_semana: 0=lunes..6=domingo.\n"
        f"Pregunta: {texto}"
    )


def responder(session: Session, ai, telefono: str, texto: str, ahora: datetime | None = None) -> str | None:
    """The answer to a staff question; None when the sender is not active staff (no LLM call, no data)."""
    personal = _personal(session, telefono)
    if personal is None:
        return None
    hoy = reportes.hoy(ahora)
    try:
        consulta = ai.structured(_prompt(texto, hoy), Consulta, session_id=f"consulta-{personal.negocio_id}").value
    except AIError:  # AI off, over cap or an answer outside the schema: say what is supported
        return SOPORTADAS
    run = CONSULTAS.get(consulta.consulta)
    if run is None:
        return "No entendí esa pregunta.\n" + SOPORTADAS
    return run(session, personal.negocio_id, consulta, hoy)
