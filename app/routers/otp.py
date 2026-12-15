import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.config import get_settings
from app.services import mesa, otp
from app.services.whatsapp import get_whatsapp
from app.services.whatsapp.port import WhatsAppPort

log = logging.getLogger(__name__)

router = APIRouter(tags=["otp"])


class Enviar(BaseModel):
    telefono: str
    negocio_id: int | None = None  # business of the table being joined: per-business rate limit


def get_sms() -> otp.SmsPort | None:
    """None when no SMS provider is wired. Only the Fake exists until Dylan picks and configures one."""
    s = get_settings()
    if s.sms_provider == "fake":
        return otp.FakeSms()
    return None


def get_whatsapp_sender() -> WhatsAppPort:
    return get_whatsapp()


def get_captcha() -> otp.CaptchaPort | None:
    secret = get_settings().captcha_secret
    return otp.TurnstileCaptcha(secret) if secret else None


@router.post("/auth/otp/enviar", include_in_schema=False)  # path as written in the task
@router.post("/api/auth/otp/enviar")
def send_otp(
    body: Enviar,
    request: Request,
    sms: otp.SmsPort | None = Depends(get_sms),
    whatsapp: WhatsAppPort = Depends(get_whatsapp_sender),
) -> dict:
    phone = mesa.normalize_phone(body.telefono)
    if phone is None:
        raise HTTPException(status_code=400, detail="Número no válido")
    if not otp.provider_configured():  # demo: nothing is sent, the labeled simulated code applies
        return {"enviado": False, "demo_data": True}
    template = get_settings().whatsapp_otp_template
    if not template and sms is None:
        raise HTTPException(status_code=503, detail="No se pudo enviar el código")
    ip = request.client.host if request.client else "?"
    try:
        code = otp.issue(phone, ip, str(body.negocio_id) if body.negocio_id else None)
    except otp.RateLimited:
        raise HTTPException(status_code=429, detail="Demasiados códigos, intenta más tarde") from None
    try:
        if template:
            whatsapp.send_template(phone, template, [code])
        else:
            sms.send_sms(phone, f"Tu código de Apunta y Paga es {code}. Caduca en 5 minutos.")
    except Exception:  # noqa: BLE001 — a provider failure must not leak details or the code
        log.exception("otp send failed")
        raise HTTPException(status_code=503, detail="No se pudo enviar el código") from None
    return {"enviado": True, "expira_en": otp.CODE_TTL}
