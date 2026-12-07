"""pey webhook helpers: Standard Webhooks verification and payload extraction.

Scheme from APY-004 (docs/spikes/pey-codi.md): `webhook-signature` = `v1,<base64 HMAC-SHA256>`
over `webhook-id.webhook-timestamp.<raw body>`. Field names [To validate] against a real capture.
"""

import base64
import binascii
import hashlib
import hmac
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

TOLERANCE_S = 300

# Only these fields are kept from a pey payload (no concept, metadata or numRef).
_TOP = (
    "type",
    "amount",
    "datePaid",
    "transactionId",
    "codiQrId",
    "paymentLinkId",
    "status",
    "clientReferenceId",
)
_TX = ("transactionId", "paymentMethod", "datePaid", "amount")


def _key(secret: str) -> bytes:
    if secret.startswith("whsec_"):
        try:
            return base64.b64decode(secret[6:], validate=True)
        except (binascii.Error, ValueError):
            pass
    return secret.encode()


def verify(
    secret: str,
    msg_id: str,
    timestamp: str,
    signature: str,
    body: bytes,
    now: float | None = None,
) -> bool:
    if not (secret and msg_id and timestamp and signature):
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if abs((time.time() if now is None else now) - ts) > TOLERANCE_S:
        return False
    mac = hmac.new(
        _key(secret), f"{msg_id}.{timestamp}.".encode() + body, hashlib.sha256
    )
    expected = base64.b64encode(mac.digest()).decode()
    for part in signature.split():
        version, _, value = part.partition(",")
        if version == "v1" and hmac.compare_digest(value.encode(), expected.encode()):
            return True
    return False


def sanitize(payload: dict) -> dict:
    clean = {k: payload[k] for k in _TOP if k in payload}
    txs = payload.get("transactions")
    if isinstance(txs, list):
        clean["transactions"] = [
            {k: t[k] for k in _TX if k in t} for t in txs if isinstance(t, dict)
        ]
    return clean


def _cents(amount) -> int | None:
    try:
        cents = Decimal(str(amount)) * 100
    except InvalidOperation:
        return None
    return int(cents) if cents == cents.to_integral_value() else None


@dataclass
class Payment:
    referencia: str
    amount_cents: int | None


def paid_payment(payload: dict) -> Payment | None:
    """The confirmed payment in an event, or None when the event does not confirm one."""
    kind = payload.get("type")
    if kind == "codi.pn.payment_received" and payload.get("transactionId"):
        return Payment(str(payload["transactionId"]), _cents(payload.get("amount")))
    if kind == "codi.qr.payment_received" and payload.get("codiQrId"):
        return Payment(str(payload["codiQrId"]), _cents(payload.get("amount")))
    if (
        kind == "payment_link.status_updated"
        and str(payload.get("status", "")).lower() == "paid"
        and payload.get("paymentLinkId")
    ):
        txs = [t for t in payload.get("transactions") or [] if isinstance(t, dict)]
        cents = [_cents(t.get("amount")) for t in txs]
        total = None if not cents or None in cents else sum(cents)
        return Payment(str(payload["paymentLinkId"]), total)
    return None
