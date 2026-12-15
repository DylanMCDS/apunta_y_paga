"""Catch-all: free text from a linked sender goes to the virtual waiter (APY-086)."""

from app.config import get_settings
from app.services import mesero_virtual
from app.services.whatsapp.commands import Command, Context


def get_ai():
    from app.services.ai import get_ai as build

    return build(get_settings())


def handler(ctx: Context) -> str:
    return mesero_virtual.responder_en_sesion(ctx, get_ai())


COMMAND = Command(words=(), priority=-100, handler=handler, catch_all=True)
