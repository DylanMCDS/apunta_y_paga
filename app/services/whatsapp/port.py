"""WhatsApp port (IDEA.md §7). Real code talks to Meta only through `CloudWhatsApp`."""

import hashlib
import hmac
import logging
import re
from datetime import UTC, datetime
from typing import Protocol
from urllib.parse import quote

from sqlmodel import Session, select

from app import db
from app.config import get_settings
from app.services.whatsapp import commands

log = logging.getLogger(__name__)

HELP = (
    "¡Hola! Escanea el QR de tu mesa o mándanos el código de su letrero "
    "para unirte a la cuenta."
)


class WhatsAppPort(Protocol):
    def verify_webhook(self, mode: str, token: str, challenge: str) -> str | None: ...

    def verify_signature(self, body: bytes, header: str) -> bool: ...

    def handle_inbound(self, session: Session, payload: dict) -> list[tuple[str, str]]:
        """Links senders to sessions; returns the (to, text) replies to send."""

    def send_message(self, to: str, text: str) -> None: ...

    def send_template(self, to: str, name: str, params: list[str]) -> None: ...

    def send_buttons(self, to: str, text: str, buttons: list[str]) -> None: ...

    def wa_me_link(self, message: str) -> str | None: ...


def check_handshake(
    verify_token: str, mode: str, token: str, challenge: str
) -> str | None:
    # An empty configured token never matches, so an unconfigured app answers 403.
    if (
        mode == "subscribe"
        and verify_token
        and hmac.compare_digest(token, verify_token)
    ):
        return challenge
    return None


def check_signature(app_secret: str, body: bytes, header: str) -> bool:
    """X-Hub-Signature-256 = "sha256=" + HMAC-SHA256(raw body, app secret). Fails closed."""
    if not app_secret or not header.startswith("sha256="):
        return False
    mac = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(mac, header[len("sha256=") :])


def build_wa_me(public_number: str, message: str) -> str | None:
    digits = re.sub(r"\D", "", public_number)
    return f"https://wa.me/{digits}?text={quote(message)}" if digits else None


def public_link(path: str) -> str | None:
    """PUBLIC_BASE_URL + path; None (and a log line) when unset: never a relative link."""
    base = get_settings().public_base_url.rstrip("/")
    if not base:
        log.warning("PUBLIC_BASE_URL is empty; link not sent")  # the path holds a token
        return None
    return base + path


def _messages(payload: dict):
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            for msg in (change.get("value") or {}).get("messages") or []:
                if isinstance(msg, dict):
                    yield msg


def process_inbound(session: Session, payload: dict) -> list[tuple[str, str]]:
    """A text carrying a live qr_token joins the sender to that table's open session.

    Any other text gets help (unknown sender) or the command menu (sender in an open session).
    """
    replies: list[tuple[str, str]] = []
    for msg in _messages(payload):
        sender = re.sub(r"\D", "", str(msg.get("from", "")))
        body = str((msg.get("text") or {}).get("body", ""))
        if msg.get("type") != "text" or not sender:
            continue
        letrero = None
        for word in re.findall(r"[\w-]+", body):
            letrero = session.get(db.LetreroT, word)
            if letrero is not None and letrero.revocado_en is None:
                break
            letrero = None
        phone = "+" + sender
        if letrero is None:
            replies.append((phone, _reply_without_code(session, phone, body)))
            continue
        cliente = session.exec(
            select(db.ClienteT).where(db.ClienteT.telefono_e164 == phone)
        ).first()
        if cliente is None:
            cliente = db.ClienteT(telefono_e164=phone)
            session.add(cliente)
        if cliente.verificado_en is None:
            cliente.verificado_en = _now()  # Meta authenticated the sender's number
        sesion = session.exec(
            select(db.SesionT)
            .where(
                db.SesionT.lugar_id == letrero.lugar_id, db.SesionT.estado == "ABIERTA"
            )
            .order_by(db.SesionT.id)
        ).first()
        if sesion is None:
            sesion = db.SesionT(lugar_id=letrero.lugar_id, abierta_en=_now())
            session.add(sesion)
        session.flush()
        linked = session.exec(
            select(db.ParticipanteT).where(
                db.ParticipanteT.sesion_id == sesion.id,
                db.ParticipanteT.cliente_id == cliente.id,
            )
        ).first()
        if linked is None:
            session.add(db.ParticipanteT(sesion_id=sesion.id, cliente_id=cliente.id))
        session.commit()
        link = public_link(f"/l/{letrero.qr_token}")
        text = "¡Bienvenido! Ya estás en la mesa."
        replies.append((phone, f"{text} Abre tu cuenta aquí: {link}" if link else text))
    return replies


def _reply_without_code(session: Session, phone: str, body: str) -> str:
    row = session.exec(
        select(db.ClienteT, db.ParticipanteT, db.SesionT)
        .where(
            db.ClienteT.telefono_e164 == phone,
            db.ParticipanteT.cliente_id == db.ClienteT.id,
            db.ParticipanteT.estado == "activo",
            db.SesionT.id == db.ParticipanteT.sesion_id,
            db.SesionT.estado == "ABIERTA",
        )
        .order_by(db.SesionT.id.desc())
    ).first()
    if row is None:
        return HELP
    cliente, participante, sesion = row
    lugar = session.get(db.LugarT, sesion.lugar_id)
    return commands.dispatch(
        commands.Context(session, phone, body, cliente, participante, sesion, lugar)
    )


def _now() -> datetime:
    return datetime.now(UTC)  # SQLModel rejects naive datetimes
