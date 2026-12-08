"""WhatsApp port (IDEA.md §7). Real code talks to Meta only through `CloudWhatsApp`."""

import hashlib
import hmac
import re
from datetime import UTC, datetime
from typing import Protocol
from urllib.parse import quote

from sqlmodel import Session, select

from app import db


class WhatsAppPort(Protocol):
    def verify_webhook(self, mode: str, token: str, challenge: str) -> str | None: ...

    def verify_signature(self, body: bytes, header: str) -> bool: ...

    def handle_inbound(self, session: Session, payload: dict) -> list[tuple[str, str]]:
        """Links senders to sessions; returns the (to, text) replies to send."""

    def send_message(self, to: str, text: str) -> None: ...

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


def _messages(payload: dict):
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            for msg in (change.get("value") or {}).get("messages") or []:
                if isinstance(msg, dict):
                    yield msg


def process_inbound(session: Session, payload: dict) -> list[tuple[str, str]]:
    """A text carrying a live qr_token joins the sender to that table's open session."""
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
        if letrero is None:
            continue
        phone = "+" + sender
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
        replies.append(
            (
                phone,
                f"¡Bienvenido! Ya estás en la mesa. Abre tu cuenta aquí: /l/{letrero.qr_token}",
            )
        )
    return replies


def _now() -> datetime:
    return datetime.now(UTC)  # SQLModel rejects naive datetimes
