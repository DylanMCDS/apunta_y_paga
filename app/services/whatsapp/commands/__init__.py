"""WhatsApp bot commands. Each module here exports COMMAND; later tasks add files only."""

import importlib
import pkgutil
import re
from collections.abc import Callable
from dataclasses import dataclass

from sqlmodel import Session

from app import db


@dataclass(frozen=True)
class Command:
    words: tuple[str, ...]  # lowercase; the first one is what the menu shows
    priority: int  # the highest wins when several commands match one text
    handler: Callable[["Context"], str]
    catch_all: bool = False  # answers free text no other command matched (APY-086)


@dataclass
class Context:
    """What a handler gets for a text from a sender linked to an open session."""

    session: Session
    telefono: str
    texto: str
    cliente: db.ClienteT
    participante: db.ParticipanteT
    sesion: db.SesionT
    lugar: db.LugarT


def discover(package: str = __name__) -> list[Command]:
    """Every COMMAND in the package's modules, highest priority first."""
    pkg = importlib.import_module(package)
    found = []
    for info in pkgutil.iter_modules(pkg.__path__):
        cmd = getattr(
            importlib.import_module(f"{package}.{info.name}"), "COMMAND", None
        )
        if isinstance(cmd, Command):
            found.append(cmd)
    return sorted(found, key=lambda c: -c.priority)


def menu(ctx: Context) -> str:
    lines = [f"Estás en {ctx.lugar.nombre}. Escribe una de estas palabras:"]
    lines += [f"• {c.words[0]}" for c in discover() if not c.catch_all]
    return "\n".join(lines)


def dispatch(ctx: Context) -> str:
    """The highest-priority command whose word is in the text; the menu when none matches."""
    said = set(re.findall(r"\w+", ctx.texto.lower()))
    found = discover()
    for cmd in found:
        if not cmd.catch_all and said & set(cmd.words):
            return cmd.handler(ctx)
    for cmd in found:
        if cmd.catch_all:
            return cmd.handler(ctx)
    return menu(ctx)
