import unicodedata

from sqlmodel import select

from app import db
from app.services.mesa import bill
from app.services.whatsapp.commands import Command, Context
from app.services.whatsapp.port import public_link


def plain(text: str) -> str:
    """Lowercase without accents, so "Cuánto" and "cuanto" are the same word."""
    nfd = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn")


def pesos(cents: int) -> str:
    return f"${cents // 100:,}.{cents % 100:02d}"


def handler(ctx: Context) -> str:
    if "la cuenta" in plain(ctx.texto):  # "la cuenta, por favor" asks for the bill
        from app.services.whatsapp.commands.pagar import handler as pagar

        return pagar(ctx)
    data = bill(ctx.session, ctx.sesion.id)
    if not data["lineas"]:
        lines = ["Aún no hay consumos en la mesa."]
    else:
        lines = [
            f"{x['cantidad']} × {x['nombre']} · {pesos(x['subtotal_cents'])}"
            for x in data["lineas"]
        ]
        lines.append(f"Subtotal: {pesos(data['subtotal_cents'])}")
    letrero = ctx.session.exec(
        select(db.LetreroT).where(db.LetreroT.lugar_id == ctx.lugar.id)
    ).first()
    link = public_link(f"/l/{letrero.qr_token}") if letrero else None
    if link:
        lines.append(f"Tu mesa: {link}")
    return "\n".join(lines)


COMMAND = Command(
    words=("cuenta", "llevamos"),
    priority=1,
    handler=handler,
)
