from datetime import UTC, datetime

from app.services import alertas
from app.services.whatsapp.commands import Command, Context


def handler(ctx: Context) -> str:
    try:
        alertas.llamar(ctx.session, ctx.sesion.id, "Llamado por WhatsApp", datetime.now(UTC))
    except alertas.AlertaRefused as e:
        return e.detail
    return "Avisamos al mesero, ya viene a tu mesa."


COMMAND = Command(words=("mesero", "mesera"), priority=3, handler=handler)
