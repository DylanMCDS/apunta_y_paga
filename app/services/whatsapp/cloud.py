"""WhatsApp Cloud API adapter. Needs exactly the four WHATSAPP_* settings; never logs them."""

import httpx
from sqlmodel import Session

from app.services.whatsapp import port

GRAPH = "https://graph.facebook.com/v21.0"


class CloudWhatsApp:
    def __init__(
        self,
        token: str,
        phone_number_id: str,
        verify_token: str,
        app_secret: str,
        public_number: str = "",
        client: httpx.Client | None = None,
    ):
        self._token = token
        self._phone_number_id = phone_number_id
        self.verify_token = verify_token
        self.app_secret = app_secret
        self.public_number = public_number
        self._client = client or httpx.Client(timeout=10)

    def verify_webhook(self, mode: str, token: str, challenge: str) -> str | None:
        return port.check_handshake(self.verify_token, mode, token, challenge)

    def verify_signature(self, body: bytes, header: str) -> bool:
        return port.check_signature(self.app_secret, body, header)

    def handle_inbound(self, session: Session, payload: dict) -> list[tuple[str, str]]:
        return port.process_inbound(session, payload)

    def send_message(self, to: str, text: str) -> None:
        r = self._client.post(
            f"{GRAPH}/{self._phone_number_id}/messages",
            headers={"Authorization": f"Bearer {self._token}"},
            json={
                "messaging_product": "whatsapp",
                "to": to.lstrip("+"),
                "type": "text",
                "text": {"body": text},
            },
        )
        r.raise_for_status()  # a failed send must never look like a success

    def wa_me_link(self, message: str) -> str | None:
        return port.build_wa_me(self.public_number, message)
