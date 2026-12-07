"""Fake WhatsApp: records sends, never calls Meta. Used by tests and demos without credentials."""

from sqlmodel import Session

from app.services.whatsapp import port


class FakeWhatsApp:
    def __init__(
        self, app_secret: str = "", verify_token: str = "", public_number: str = ""
    ):
        self.app_secret = app_secret
        self.verify_token = verify_token
        self.public_number = public_number
        self.sent: list[tuple[str, str]] = []

    def verify_webhook(self, mode: str, token: str, challenge: str) -> str | None:
        return port.check_handshake(self.verify_token, mode, token, challenge)

    def verify_signature(self, body: bytes, header: str) -> bool:
        return port.check_signature(self.app_secret, body, header)

    def handle_inbound(self, session: Session, payload: dict) -> list[tuple[str, str]]:
        return port.process_inbound(session, payload)

    def send_message(self, to: str, text: str) -> None:
        self.sent.append((to, text))

    def wa_me_link(self, message: str) -> str | None:
        return port.build_wa_me(self.public_number, message)
