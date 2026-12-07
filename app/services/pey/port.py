"""Port to the pey API. Real adapter comes later; field names [To validate] vs docs.pey.mx."""

from typing import Protocol

from pydantic import BaseModel, Field

from app.schemas import CobroEstado, Metodo


class ChargeRequest(BaseModel):
    idempotency_key: str
    amount_cents: int = Field(strict=True)
    metodo: Metodo
    phone_e164: str | None = None


class Charge(BaseModel):
    reference: str
    idempotency_key: str
    amount_cents: int
    metodo: Metodo
    estado: CobroEstado = CobroEstado.ENVIADO
    qr_url: str | None = None
    link_url: str | None = None


class PeyPort(Protocol):
    def create_charge(self, req: ChargeRequest) -> Charge: ...

    def get_charge(self, reference: str) -> Charge: ...

    def verify_signature(self, body: bytes, signature: str) -> bool: ...
