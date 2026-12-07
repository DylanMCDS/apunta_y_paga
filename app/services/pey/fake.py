"""In-memory Fake of PeyPort. Tests only: never wired by app/config.py."""

import hashlib
import hmac

from app.services.pey.port import Charge, ChargeRequest


class FakePey:
    def __init__(self, webhook_secret: str = "fake-secret"):
        self._secret = webhook_secret.encode()
        self.charges: dict[str, Charge] = {}  # idempotency_key -> Charge

    def create_charge(self, req: ChargeRequest) -> Charge:
        if req.amount_cents <= 0:
            raise ValueError("amount_cents must be positive")
        existing = self.charges.get(req.idempotency_key)
        if existing:
            return existing
        ref = f"fake-{len(self.charges) + 1}"
        charge = Charge(
            reference=ref,
            idempotency_key=req.idempotency_key,
            amount_cents=req.amount_cents,
            metodo=req.metodo,
            qr_url=f"https://fake.invalid/qr/{ref}" if req.metodo == "codi_qr" else None,
            link_url=f"https://fake.invalid/pay/{ref}" if req.metodo == "link" else None,
        )
        self.charges[req.idempotency_key] = charge
        return charge

    def get_charge(self, reference: str) -> Charge:
        for c in self.charges.values():
            if c.reference == reference:
                return c
        raise KeyError(reference)

    def sign(self, body: bytes) -> str:
        return hmac.new(self._secret, body, hashlib.sha256).hexdigest()

    def verify_signature(self, body: bytes, signature: str) -> bool:
        return hmac.compare_digest(self.sign(body), signature)
