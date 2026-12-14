from app.services import cuenta as cuenta_svc
from app.services.whatsapp.commands import Command, Context
from app.services.whatsapp.commands.cuenta import pesos
from app.services.whatsapp.port import public_link


def handler(ctx: Context) -> str:
    sesion = ctx.sesion
    try:
        data = cuenta_svc.pedir_cuenta(ctx.session, sesion.id, sesion.propina_pct)
    except cuenta_svc.CuentaRefused as e:
        return e.detail
    mine = data["partes"].get(str(ctx.participante.id))
    lines = [f"Tu parte: {pesos(mine)}" if mine is not None else "Cuenta pedida."]
    link = public_link(f"/pago/{sesion.id}")
    if link:
        lines.append(f"Paga aquí: {link}")
    return "\n".join(lines)


COMMAND = Command(words=("pagar", "pago", "pagame"), priority=2, handler=handler)
