"""APY-109: owner questions over WhatsApp ("consulta ventas de hoy vs el viernes"). Staff numbers only."""

from app.config import get_settings
from app.services import consultas
from app.services.ai import AIError, get_ai
from app.services.whatsapp.commands import Command, Context


def handler(ctx: Context) -> str:
    try:
        ai = get_ai(get_settings())
    except AIError:
        return consultas.SOPORTADAS
    return consultas.responder(ctx.session, ai, ctx.telefono, ctx.texto) or "Esa consulta es solo para el personal del negocio."


COMMAND = Command(words=("consulta", "propinas", "preparar"), priority=3, handler=handler)
