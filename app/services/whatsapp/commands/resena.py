import re

from app.services import notificaciones
from app.services.whatsapp.commands import Command, Context


def handler(ctx: Context) -> str:
    m = re.search(r"\b([1-5])\b", ctx.texto)
    if m is None:
        return "Responde con un número del 1 al 5."
    comentario = (ctx.texto[: m.start()] + ctx.texto[m.end() :]).strip(" ,.:-") or None
    return notificaciones.calificar(ctx.session, ctx.cliente.id, int(m.group(1)), comentario)


COMMAND = Command(words=("calificar", "1", "2", "3", "4", "5"), priority=1, handler=handler)
