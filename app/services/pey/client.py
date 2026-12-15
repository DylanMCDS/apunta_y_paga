"""Real pey adapter (httpx). Server-side only: the Bearer key never leaves the backend.

Endpoints and fields from docs/spikes/pey-codi.md (OpenAPI 2026-10-20). Not yet exercised
against production: the real-charge evidence is pending (APY-006).
"""

from decimal import Decimal
from typing import ClassVar

import httpx

from app.schemas import CobroEstado
from app.services.pey.port import Charge, ChargeRequest

DEFAULT_BASE_URL = "https://api.pey.mx"


class PeyError(Exception):
    """pey refused or could not create the charge; safe to try the next method."""


class PeyUncertain(PeyError):
    """Timeout: pey may have created the charge. Never retry or fall back automatically."""


def _amount(cents: int) -> float:
    return float(Decimal(cents) / 100)


class PeyClient:
    # Terminal non-paid statuses (names unverified against pey; unknown ones still raise).
    _DECLINED: ClassVar[dict] = {
        "REJECTED": CobroEstado.RECHAZADO,
        "DECLINED": CobroEstado.RECHAZADO,
        "NOT_ENROLLED": CobroEstado.RECHAZADO,
        "FAILED": CobroEstado.ERROR,
        "ERROR": CobroEstado.ERROR,
        "EXPIRED": CobroEstado.EXPIRADO,
    }

    def __init__(
        self,
        api_key: str,
        base_url: str = "",
        transport: httpx.BaseTransport | None = None,
        success_url: str = "",
    ):
        self._success_url = success_url
        self._http = httpx.Client(
            base_url=base_url or DEFAULT_BASE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=10.0,
            transport=transport,
        )

    def _post(self, path: str, body: dict) -> dict:
        try:
            r = self._http.post(path, json=body)
        except httpx.TimeoutException as e:
            raise PeyUncertain("pey no respondió a tiempo") from e
        except httpx.HTTPError as e:
            raise PeyError("pey no disponible") from e
        if r.status_code >= 400:
            raise PeyError(f"pey respondió {r.status_code}")
        try:
            return r.json()
        except ValueError as e:
            raise PeyError("respuesta de pey inválida") from e

    def _return_url(self) -> str:
        """Real HTTPS return URL: the configured one, else the deploy's PUBLIC_BASE_URL."""
        if self._success_url:
            return self._success_url
        from app.config import get_settings

        base = get_settings().public_base_url.rstrip("/")
        if not base.startswith("https://"):
            raise PeyError("falta PUBLIC_BASE_URL https para el link de pago")
        return f"{base}/pago"

    def create_charge(self, req: ChargeRequest) -> Charge:
        # pey has no idempotency header: the caller's DB key is the guard against double sends.
        amount = _amount(req.amount_cents)
        if req.metodo == "codi_push":
            if not req.phone_e164:
                raise PeyError("falta el teléfono")
            data = self._post(
                "/codi/pn",
                {"amount": amount, "phoneNumber": req.phone_e164[-10:]},
            )
            ref = data.get("transactionId")
            extra = {}
        elif req.metodo == "link":
            # Hosted checkout (CoDi + card + wallets). successUrl/backUrl must be HTTPS.
            return_url = self._return_url()
            data = self._post(
                "/payment-link/create",
                {
                    "amount": amount,
                    "successUrl": return_url,
                    "backUrl": return_url,
                    "clientReferenceId": req.idempotency_key[:255],
                },
            )
            ref = data.get("id")
            extra = {"link_url": data.get("url")}
        elif req.metodo == "codi_qr":
            data = self._post("/codi/qr", {"amount": amount})
            ref = data.get("id")
            extra = {"qr_url": data.get("qrString")}  # QR payload, rendered client-side
        else:
            raise PeyError(f"método no soportado: {req.metodo}")
        if not ref:
            raise PeyError("pey no devolvió referencia")
        return Charge(
            reference=str(ref),
            idempotency_key=req.idempotency_key,
            amount_cents=req.amount_cents,
            metodo=req.metodo,
            **extra,
        )

    def get_charge(self, reference: str) -> Charge:
        """A CoDi push by its transactionId: GET /transaction/{id} (docs/spikes/pey-codi.md).

        pey publishes only PENDING and PAID; push expiry is local (send time + expiration),
        so PENDING maps to ENVIADO and the caller decides when it expired."""
        try:
            r = self._http.get(f"/transaction/{reference}")
        except httpx.TimeoutException as e:
            raise PeyUncertain("pey no respondió a tiempo") from e
        except httpx.HTTPError as e:
            raise PeyError("pey no disponible") from e
        if r.status_code >= 400:
            raise PeyError(f"pey respondió {r.status_code}")
        try:
            data = r.json()
        except ValueError as e:
            raise PeyError("respuesta de pey inválida") from e
        status = str(data.get("status", "")).upper()
        if status in self._DECLINED:
            estado = self._DECLINED[status]  # surfaced, not raised: the ladder falls back at once
        elif status == "PAID":
            estado = CobroEstado.PAGADO
        elif status == "PENDING":
            estado = CobroEstado.ENVIADO
        else:
            raise PeyError(f"estado de pey desconocido: {status or 'vacío'}")
        return Charge(
            reference=str(data.get("id") or reference),
            idempotency_key="",
            amount_cents=int((Decimal(str(data.get("amount", 0))) * 100).to_integral_value()),
            metodo="codi_push",
            estado=estado,
        )

    def verify_signature(self, body: bytes, signature: str) -> bool:
        raise NotImplementedError("webhooks are verified in app/services/pey/webhook.py")
