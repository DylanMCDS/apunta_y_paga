from app.config import get_settings
from app.services.whatsapp.cloud import CloudWhatsApp
from app.services.whatsapp.fake import FakeWhatsApp
from app.services.whatsapp.port import WhatsAppPort


def get_whatsapp() -> WhatsAppPort:
    """Cloud adapter only when all four credentials are set; otherwise the Fake (never sends)."""
    s = get_settings()
    if (
        s.whatsapp_token
        and s.whatsapp_phone_number_id
        and s.whatsapp_verify_token
        and s.whatsapp_app_secret
    ):
        return CloudWhatsApp(
            s.whatsapp_token,
            s.whatsapp_phone_number_id,
            s.whatsapp_verify_token,
            s.whatsapp_app_secret,
            s.whatsapp_public_number,
        )
    return FakeWhatsApp(
        s.whatsapp_app_secret, s.whatsapp_verify_token, s.whatsapp_public_number
    )
