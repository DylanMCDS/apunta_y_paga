"""APY-092: "mis tickets" / "¿cuánto gasté este mes?" over WhatsApp. Own data only, and only
after the client accepted the history for this business; anything about someone else is refused."""

import re
from datetime import UTC, datetime

from sqlmodel import select

from app import db
from app.services import historial
from app.services.whatsapp.commands import Command, Context

# a question about somebody else, or about the whole table, is never answered
OTROS = {
    "gastó", "gastaron", "gasta", "gastan", "ella", "él", "ellos", "ellas", "esposa", "esposo", "amigo", "amiga",
    "novio", "novia", "mamá", "papá", "jefe", "jefa", "hermano", "hermana", "mesa", "todos", "otros", "otra", "otro",
}  # fmt: skip
REHUSO = "Solo puedo darte tu propia información. Si es de otra persona, que lo pida desde su número."


def _palabras(texto: str) -> set[str]:
    return set(re.findall(r"\w+", texto.lower()))


def _pregunta_por_otra_persona(ctx: Context, palabras: set[str]) -> bool:
    if palabras & OTROS:
        return True
    propio = re.sub(r"\D", "", ctx.cliente.telefono_e164)[-10:]
    if any(num[-10:] != propio for num in re.findall(r"\d{7,}", re.sub(r"[\s-]", "", ctx.texto))):
        return True
    nombres = ctx.session.exec(
        select(db.ClienteT.nombre_opcional)
        .join(db.ParticipanteT, db.ParticipanteT.cliente_id == db.ClienteT.id)
        .where(db.ParticipanteT.sesion_id == ctx.sesion.id, db.ClienteT.id != ctx.cliente.id)
    ).all()
    return any(n and n.lower() in palabras for n in nombres)


def handler(ctx: Context) -> str:
    palabras = _palabras(ctx.texto)
    negocio = ctx.session.get(db.NegocioT, ctx.lugar.negocio_id)
    if "borrar" in palabras and "historial" in palabras:
        historial.consentir(ctx.session, ctx.cliente.id, negocio.id, acepta=False)
        return f"Listo: borramos tu historial en {negocio.nombre} y ya no lo guardamos."
    if "acepto" in palabras and "historial" in palabras:
        historial.consentir(ctx.session, ctx.cliente.id, negocio.id)
        return (
            f"Listo: guardaremos tus visitas en {negocio.nombre}. "
            "Escribe «mis tickets» o «cuánto gasté este mes» cuando quieras."
        )
    if _pregunta_por_otra_persona(ctx, palabras):
        return REHUSO
    if not historial.acepta(ctx.session, ctx.cliente.id, negocio.id):
        return (
            f"Para consultar tu historial en {negocio.nombre} primero necesito tu permiso para guardarlo. "
            "Escribe «acepto historial» y empezamos a contar tus visitas."
        )
    partes = []
    quiere_tickets = bool(palabras & {"ticket", "tickets"})
    quiere_gasto = bool(palabras & {"gasté", "gaste", "gastado", "gasto"})
    if quiere_gasto or not quiere_tickets:
        total = historial.gastado_mes(ctx.session, ctx.cliente.id, negocio.id, datetime.now(UTC))
        partes.append(f"Este mes llevas gastado {historial.money(total)} en {negocio.nombre}.")
    if quiere_tickets or not quiere_gasto:
        tickets = historial.mis_tickets(ctx.session, ctx.cliente.id, negocio.id)
        if tickets:
            filas = [f"• {t['fecha']:%d/%m/%Y} {historial.money(t['total_cents'])}" for t in tickets]
            partes.append("Tus últimos tickets:\n" + "\n".join(filas))
        else:
            partes.append("Aún no tienes tickets pagados aquí.")
    return "\n".join(partes)


COMMAND = Command(
    words=("tickets", "ticket", "historial", "gasté", "gaste", "gastado", "gasto", "gastó", "gastaron"),
    priority=3,
    handler=handler,
)
