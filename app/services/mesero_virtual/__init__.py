"""Virtual waiter (APY-086): an LLM picks a read-only catalog tool, code writes the reply.

The model only chooses `buscar_productos` / `ver_producto` and their inputs. Every name, price,
allergen and schedule in the answer is read from the catalog rows the tools return, never from
model text. Filters use confirmed tags only; allergens are only the declared ones.
"""

import difflib
import re
import unicodedata
from datetime import datetime

from sqlmodel import Session, select

from app import db
from app.services import productos
from app.services.ai.port import AIError, Tool

TOOLS = [
    Tool(
        "buscar_productos",
        "Busca productos del menú por texto y filtros de etiquetas confirmadas.",
        {
            "type": "object",
            "properties": {
                "texto": {"type": "string"},
                "filtros": {"type": "object", "properties": {"etiquetas": {"type": "array", "items": {"type": "string"}}}},
            },
            "required": ["texto"],
        },
    ),
    Tool(
        "ver_producto",
        "Detalle de un producto por id. campo: precio | alergenos | descripcion.",
        {
            "type": "object",
            "properties": {"id": {"type": "integer"}, "campo": {"type": "string"}},
            "required": ["id"],
        },
    ),
]
NO_INFO = "No tengo esa información sobre alérgenos; confirma con el personal."
CLOSING = {"formal": "Quedo a sus órdenes.", "casual": "¡Con gusto!"}


def build_prompt(texto: str, negocio: str) -> str:
    return (
        f"Eres el mesero virtual de {negocio}. Elige una herramienta de solo lectura para "
        f"responder; no inventes nombres ni precios.\nCliente: {texto}"
    )


def _norm(value: str) -> str:
    plain = unicodedata.normalize("NFKD", value.lower())
    return "".join(c for c in plain if not unicodedata.combining(c))


def _tokens(value: str) -> list[str]:
    return [t[:-1] if len(t) > 3 and t.endswith("s") else t for t in re.findall(r"\w+", _norm(value))]


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def _price(p: db.ProductoT) -> str:
    return "precio por confirmar" if p.precio_a_confirmar else money(p.precio_base)


def _catalog(session: Session, negocio_id: int) -> list[db.ProductoT]:
    rows = session.exec(
        select(db.ProductoT).where(db.ProductoT.negocio_id == negocio_id, db.ProductoT.activo == True)
    ).all()
    return [p for p in rows if p.disponible]


def _matches(p: db.ProductoT, query: list[str]) -> bool:
    words = _tokens(p.nombre) + [t for a in (p.alias or []) for t in _tokens(str(a))]
    return any(q in words or (len(q) >= 3 and any(w.startswith(q) for w in words)) for q in query)


def _schedule(p: db.ProductoT) -> str:
    if p.horario_desde and p.horario_hasta:
        return f"de {p.horario_desde} a {p.horario_hasta}"
    if p.horario_desde:
        return f"desde las {p.horario_desde}"
    return f"hasta las {p.horario_hasta}"


def buscar_productos(session: Session, negocio_id: int, texto: str, filtros: dict | None, now: datetime) -> dict:
    """Catalog rows for this business only: servibles ahora, fuera de horario, and similares."""
    wanted = {_norm(t) for t in ((filtros or {}).get("etiquetas") or [])}
    query = _tokens(texto or "")
    found, fuera = [], []
    for p in _catalog(session, negocio_id):
        confirmed = {_norm(t) for t in (p.etiquetas_confirmadas or [])}  # suggested tags never count
        if wanted and not wanted <= confirmed:
            continue
        if query and not _matches(p, query):
            continue
        if not query and not wanted:
            continue
        (found if productos.visible_ahora(p, now) else fuera).append(p)
    similares: list[db.ProductoT] = []
    if not found and not fuera and query:
        scored = []
        for p in _catalog(session, negocio_id):
            if not productos.visible_ahora(p, now):
                continue
            words = _tokens(p.nombre)
            best = max((difflib.SequenceMatcher(None, q, w).ratio() for q in query for w in words), default=0)
            scored.append((best, p))
        similares = [p for score, p in sorted(scored, key=lambda x: -x[0])[:1] if score >= 0.75]
    return {"productos": found, "fuera_de_horario": fuera, "similares": similares}


def ver_producto(session: Session, negocio_id: int, producto_id: int) -> db.ProductoT | None:
    p = session.get(db.ProductoT, producto_id)
    return p if p is not None and p.negocio_id == negocio_id and p.activo else None


def _line(p: db.ProductoT) -> str:
    return f"• {p.nombre} — {_price(p)}"


def _reply_search(result: dict) -> str:
    lines = []
    if result["productos"]:
        lines += [_line(p) for p in result["productos"]]
    for p in result["fuera_de_horario"]:
        lines.append(f"{p.nombre} solo se sirve {_schedule(p)}; ahora no está disponible.")
    if lines:
        return "\n".join(lines)
    if result["similares"]:
        return f"No está en el menú; lo más parecido es {result['similares'][0].nombre} ({_price(result['similares'][0])})."
    return "No está en el menú. Escribe «mesero» si quieres que te atienda una persona."


def _reply_product(p: db.ProductoT, campo: str, now: datetime) -> str:
    if not productos.visible_ahora(p, now):
        if productos.esta_en_horario(p, now):
            return f"{p.nombre} no está disponible por ahora."
        return f"{p.nombre} solo se sirve {_schedule(p)}; ahora no está disponible."
    if campo == "alergenos":
        declared = [str(a) for a in (p.alergenos_declarados or [])]
        if not declared:
            return NO_INFO
        return f"{p.nombre}: alérgenos declarados: {', '.join(declared)}. Confirma con el personal."
    if campo == "descripcion" and p.descripcion:
        return f"{p.nombre}: {p.descripcion}"
    return _line(p)


def responder(
    session: Session, negocio_id: int, texto: str, *, ai, session_id: str, now: datetime | None = None
) -> str:
    now = now or productos.ahora()
    negocio = session.get(db.NegocioT, negocio_id)
    nombre = negocio.nombre if negocio else ""
    calls = ai.tool_call(build_prompt(texto, nombre), TOOLS, session_id=session_id).value
    if not calls:
        return "No te entendí bien. Escribe «mesero» si quieres que te atienda una persona."
    call = calls[0]
    data = call.input if isinstance(call.input, dict) else {}
    if call.name == "buscar_productos":
        filtros = data.get("filtros") if isinstance(data.get("filtros"), dict) else None
        text = _reply_search(buscar_productos(session, negocio_id, str(data.get("texto") or ""), filtros, now))
    elif call.name == "ver_producto":
        pid = data.get("id")
        p = ver_producto(session, negocio_id, pid) if isinstance(pid, int) else None
        text = _reply_product(p, str(data.get("campo") or ""), now) if p else "No está en el menú."
    else:
        return "No te entendí bien. Escribe «mesero» si quieres que te atienda una persona."
    tono = ((negocio.config_json or {}).get("mesero_tono") if negocio else None) or ""
    closing = CLOSING.get(tono)
    return f"{text}\n{closing}" if closing else text


def responder_en_sesion(ctx, ai) -> str:
    """WhatsApp entry: the sender's open table decides the business; AI trouble degrades to the menu."""
    from app.services.whatsapp import commands

    try:
        return responder(ctx.session, ctx.lugar.negocio_id, ctx.texto, ai=ai, session_id=f"wa-{ctx.sesion.id}")
    except AIError:
        return commands.menu(ctx)
